-- Step S: local service metadata only. No tenant credentials, invoices or payments.
BEGIN;
SET LOCAL lock_timeout='2s';
SET LOCAL statement_timeout='10s';
DO $$ BEGIN
    IF current_setting('listen_addresses')<>'' OR inet_server_addr() IS NOT NULL THEN
        RAISE EXCEPTION 'Private socket only';
    END IF;
END $$;
SET LOCAL ROLE of_platform_guard;

-- Single revision serializes the small local catalog, including cohort changes.
CREATE TABLE platform.catalog (
    singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
    revision uuid NOT NULL DEFAULT gen_random_uuid(),
    blocked text[] NOT NULL DEFAULT '{}'
);
INSERT INTO platform.catalog DEFAULT VALUES;
CREATE TABLE platform.recipient (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    badge text UNIQUE NOT NULL CHECK(badge ~ '^BO-[0-9]{4}$'),
    verified boolean NOT NULL DEFAULT false
);
CREATE TABLE platform.plan (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text NOT NULL CHECK(length(name) BETWEEN 1 AND 48),
    version int NOT NULL CHECK(version>0),
    monthly bigint NOT NULL CHECK(monthly BETWEEN 0 AND 10000000000),
    annual bigint NOT NULL CHECK(annual BETWEEN 0 AND 10000000000),
    trial int NOT NULL CHECK(trial BETWEEN 0 AND 365),
    seats int NOT NULL CHECK(seats BETWEEN 1 AND 100000),
    contacts int NOT NULL CHECK(contacts BETWEEN 1 AND 100000000),
    features text[] NOT NULL CHECK(features <@ ARRAY['Inbox','Automation','Reports','API']),
    UNIQUE(name,version)
);
CREATE TABLE platform.partner (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text UNIQUE NOT NULL CHECK(length(name) BETWEEN 1 AND 48),
    kind text NOT NULL CHECK(kind IN ('Agency','Reseller')),
    brand text NOT NULL CHECK(length(brand) BETWEEN 1 AND 48),
    commission numeric NOT NULL CHECK(commission BETWEEN 0 AND 100 AND scale(commission)<=6)
);
CREATE TABLE platform.preset (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    version int UNIQUE NOT NULL CHECK(version>0),
    accent text NOT NULL CHECK(accent IN ('Ocean','Grove','Iris','Slate')),
    density text NOT NULL CHECK(density IN ('Compact','Comfortable'))
);
CREATE TABLE platform.notice (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    message text NOT NULL CHECK(length(message) BETWEEN 1 AND 160),
    audience uuid[] NOT NULL CHECK(cardinality(audience)>0),
    starts timestamptz NOT NULL,
    ends timestamptz NOT NULL CHECK(ends>starts),
    retracted boolean NOT NULL DEFAULT false
);
CREATE TABLE platform.account (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name text UNIQUE NOT NULL CHECK(length(name) BETWEEN 1 AND 48),
    owner_id uuid NOT NULL REFERENCES platform.recipient,
    plan_id uuid NOT NULL REFERENCES platform.plan,
    cadence text NOT NULL CHECK(cadence IN ('monthly','annual')),
    partner_id uuid REFERENCES platform.partner,
    preset_id uuid REFERENCES platform.preset,
    status text NOT NULL DEFAULT 'active' CHECK(status IN ('active','suspended','archived')),
    trial_end timestamptz,
    epoch uuid NOT NULL DEFAULT gen_random_uuid()
);
CREATE TRIGGER account_epoch BEFORE UPDATE ON platform.account
    FOR EACH ROW EXECUTE FUNCTION platform.rotate();
CREATE TABLE platform.flag (
    scope_id uuid NOT NULL,
    scope text NOT NULL CHECK(scope IN ('plan','account')),
    feature text NOT NULL CHECK(feature IN ('Inbox','Automation','Reports','API')),
    PRIMARY KEY(scope,scope_id,feature)
);
CREATE TABLE platform.coupon (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    account_id uuid NOT NULL REFERENCES platform.account,
    percent numeric NOT NULL CHECK(percent>0 AND percent<=100 AND scale(percent)<=6),
    duration text NOT NULL CHECK(duration IN ('once','recurring','ongoing')),
    cycles int,
    revoked boolean NOT NULL DEFAULT false,
    CHECK(CASE WHEN duration='recurring' THEN cycles IS NOT NULL AND cycles BETWEEN 1 AND 1200 ELSE cycles IS NULL END)
);
CREATE UNIQUE INDEX one_current_coupon ON platform.coupon(account_id) WHERE NOT revoked;
CREATE TABLE platform.review (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    view_id uuid UNIQUE NOT NULL REFERENCES platform.login(view_id),
    fingerprint bytea NOT NULL,
    expires timestamptz NOT NULL DEFAULT clock_timestamp()+interval '2 minutes'
);
DO $$
DECLARE item text;
BEGIN
    FOREACH item IN ARRAY ARRAY['catalog','recipient','plan','partner','account','flag','coupon','review','preset','notice'] LOOP
        EXECUTE format('ALTER TABLE platform.%I ENABLE ROW LEVEL SECURITY',item);
        EXECUTE format('ALTER TABLE platform.%I FORCE ROW LEVEL SECURITY',item);
        EXECUTE format('CREATE POLICY internal ON platform.%I TO of_platform_guard USING (true)',item);
    END LOOP;
END $$;

-- An enabled feature still needs plan entitlement and cannot confer CRM membership.
CREATE FUNCTION platform.effective(a platform.account) RETURNS text[]
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT ARRAY(SELECT f FROM platform.plan p CROSS JOIN platform.catalog c, unnest(p.features) f
        WHERE p.id=a.plan_id AND a.status='active' AND NOT f=ANY(c.blocked)
        AND NOT EXISTS(SELECT FROM platform.flag g WHERE g.feature=f AND
            ((g.scope='account' AND g.scope_id=a.id) OR (g.scope='plan' AND g.scope_id=p.id))) ORDER BY f)
$$;

CREATE FUNCTION platform.directory() RETURNS jsonb LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('revision',c.revision,'blocked',c.blocked,
        'plans',ARRAY(SELECT to_jsonb(p) FROM platform.plan p ORDER BY p.name,p.version DESC),
        'presets',ARRAY(SELECT to_jsonb(t) FROM platform.preset t ORDER BY version DESC),
        'notices',ARRAY(SELECT to_jsonb(n) || jsonb_build_object('phase',CASE WHEN n.retracted THEN 'Retracted'
            WHEN n.ends<=statement_timestamp() THEN 'Expired' WHEN n.starts>statement_timestamp() THEN 'Scheduled' ELSE 'Active' END)
            FROM platform.notice n ORDER BY starts DESC),
        'partners',ARRAY(SELECT to_jsonb(p) FROM platform.partner p ORDER BY p.name),
        'owners',ARRAY(SELECT jsonb_build_object('id',r.id,'badge',r.badge) FROM platform.recipient r WHERE verified ORDER BY badge),
        'accounts',ARRAY(SELECT (to_jsonb(a)-'epoch') || jsonb_build_object('effective',platform.effective(a))
            FROM platform.account a ORDER BY a.name),
        'flags',ARRAY(SELECT to_jsonb(g) FROM platform.flag g ORDER BY scope,scope_id,feature),
        'coupons',ARRAY(SELECT to_jsonb(d) FROM platform.coupon d ORDER BY d.revoked,d.id))
    FROM platform.catalog c
$$;

-- Called only by the checked definer below. The preview path executes identical
-- constraints and calculations in a rolled-back subtransaction, with no outbox.
CREATE FUNCTION platform.apply_business(b jsonb) RETURNS jsonb LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE
    op text := b->>'kind';
    target uuid := (b->>'account')::uuid;
    a platform.account;
    p platform.plan;
    d platform.coupon;
    partner platform.partner;
    config platform.preset;
    announcement platform.notice;
    audience_ids uuid[];
    begins timestamptz;
    result jsonb := '{}'::jsonb;
    amount bigint;
    discount bigint;
    module text := b->>'feature';
    layer text := b->>'scope';
    ref uuid := (b->>'ref')::uuid;
    affected text[];
BEGIN
    IF target IS NOT NULL THEN
        SELECT * INTO STRICT a FROM platform.account WHERE id=target;
        result := jsonb_build_object('workspace',a.name,'status',a.status,'before',platform.effective(a));
    END IF;
    CASE op
    WHEN 'plan' THEN
        SELECT coalesce(max(version),0)+1 INTO amount FROM platform.plan WHERE name=b->>'name';
        INSERT INTO platform.plan(name,version,monthly,annual,trial,seats,contacts,features)
        VALUES(b->>'name',amount,(b->>'monthly')::bigint,(b->>'annual')::bigint,(b->>'trial')::int,
               (b->>'seats')::int,(b->>'contacts')::int,ARRAY(SELECT jsonb_array_elements_text(b->'features')))
        RETURNING * INTO p;
        result := jsonb_build_object('version',p.version,'existing_contracts','unchanged');
    WHEN 'partner' THEN
        IF ref IS NULL THEN
            INSERT INTO platform.partner(name,kind,brand,commission)
            VALUES(b->>'name',b->>'type',b->>'brand',(b->>'commission')::numeric) RETURNING * INTO partner;
        ELSE
            UPDATE platform.partner SET name=b->>'name',kind=b->>'type',brand=b->>'brand',commission=(b->>'commission')::numeric
                WHERE id=ref RETURNING * INTO STRICT partner;
        END IF;
        result := jsonb_build_object('linked_accounts',ARRAY(SELECT name FROM platform.account WHERE partner_id=partner.id ORDER BY name));
    WHEN 'create','contract' THEN
        SELECT * INTO STRICT p FROM platform.plan WHERE id=(b->>'plan')::uuid;
        IF op='create' THEN
            PERFORM FROM platform.recipient WHERE id=(b->>'owner')::uuid AND verified FOR SHARE;
            IF NOT FOUND THEN RAISE no_data_found; END IF;
            INSERT INTO platform.account(name,owner_id,plan_id,cadence,trial_end)
                VALUES(b->>'name',(b->>'owner')::uuid,p.id,b->>'cadence',
                    CASE WHEN p.trial>0 THEN clock_timestamp()+make_interval(days=>p.trial) END) RETURNING * INTO a;
        ELSE
            IF a.status<>'active' OR EXISTS(SELECT FROM platform.coupon WHERE account_id=target AND NOT revoked)
                THEN RAISE no_data_found; END IF;
            UPDATE platform.account SET plan_id=p.id,cadence=b->>'cadence' WHERE id=target RETURNING * INTO STRICT a;
        END IF;
        result := result || jsonb_build_object('plan',p.name,'version',p.version,'fee',
            CASE a.cadence WHEN 'monthly' THEN p.monthly ELSE p.annual END,
            'trial_days',CASE WHEN op='create' THEN p.trial ELSE 0 END,'seats',p.seats,'contacts',p.contacts);
    WHEN 'transfer' THEN
        PERFORM FROM platform.recipient WHERE id=(b->>'owner')::uuid AND verified AND id<>a.owner_id FOR SHARE;
        IF NOT FOUND OR a.status='archived' THEN RAISE no_data_found; END IF;
        result := result || jsonb_build_object('previous_owner',(SELECT badge FROM platform.recipient WHERE id=a.owner_id));
        UPDATE platform.account SET owner_id=(b->>'owner')::uuid WHERE id=target RETURNING * INTO STRICT a;
    WHEN 'rename' THEN
        UPDATE platform.account SET name=b->>'name' WHERE id=target AND status<>'archived' RETURNING * INTO STRICT a;
    WHEN 'link' THEN
        UPDATE platform.account SET partner_id=ref WHERE id=target AND status<>'archived' RETURNING * INTO STRICT a;
    WHEN 'lifecycle' THEN
        UPDATE platform.account SET status=b->>'status' WHERE id=target AND
           ((status='active' AND b->>'status' IN ('suspended','archived')) OR
            (status='suspended' AND b->>'status' IN ('active','archived'))) RETURNING * INTO STRICT a;
    WHEN 'defaults' THEN
        INSERT INTO platform.preset(version,accent,density)
            SELECT coalesce(max(version),0)+1,b->>'accent',b->>'density' FROM platform.preset RETURNING * INTO config;
        result := jsonb_build_object('version',config.version,'changed_workspaces',ARRAY(SELECT name FROM platform.account
            WHERE preset_id IS NULL AND status<>'archived' ORDER BY name));
    WHEN 'pin' THEN
        UPDATE platform.account SET preset_id=ref WHERE id=target AND status<>'archived' RETURNING * INTO STRICT a;
    WHEN 'notice' THEN
        IF layer NOT IN ('global','plan','account') OR (layer='global') IS DISTINCT FROM (ref IS NULL)
            OR (b->>'delay')::int NOT BETWEEN 0 AND 720 OR (b->>'hours')::int NOT BETWEEN 1 AND 720
            THEN RAISE no_data_found; END IF;
        SELECT ARRAY(SELECT id FROM platform.account WHERE status='active' AND
            (layer='global' OR (layer='account' AND id=ref) OR (layer='plan' AND plan_id=ref)) ORDER BY id) INTO audience_ids;
        begins := clock_timestamp()+make_interval(hours=>(b->>'delay')::int);
        INSERT INTO platform.notice(message,audience,starts,ends) VALUES(b->>'message',audience_ids,begins,
            begins+make_interval(hours=>(b->>'hours')::int)) RETURNING * INTO announcement;
        result := jsonb_build_object('audience',ARRAY(SELECT name FROM platform.account WHERE id=ANY(audience_ids) ORDER BY name));
    WHEN 'retract' THEN
        UPDATE platform.notice SET retracted=true WHERE id=ref AND NOT retracted AND ends>clock_timestamp()
            RETURNING * INTO STRICT announcement;
        result := jsonb_build_object('audience',ARRAY(SELECT name FROM platform.account WHERE id=ANY(announcement.audience) ORDER BY name));
    WHEN 'flag' THEN
        IF module NOT IN ('Inbox','Automation','Reports','API') OR layer NOT IN ('global','plan','account')
           OR (layer='global') IS DISTINCT FROM (ref IS NULL)
           OR (layer='plan' AND NOT EXISTS(SELECT FROM platform.plan WHERE id=ref))
           OR (layer='account' AND NOT EXISTS(SELECT FROM platform.account WHERE id=ref)) THEN RAISE no_data_found; END IF;
        SELECT ARRAY(SELECT name FROM platform.account x WHERE module=ANY(platform.effective(x)) ORDER BY name) INTO affected;
        IF layer='global' THEN
            UPDATE platform.catalog SET blocked=CASE WHEN (b->>'block')::boolean THEN array_append(array_remove(blocked,module),module)
                ELSE array_remove(blocked,module) END;
        ELSIF (b->>'block')::boolean THEN
            INSERT INTO platform.flag VALUES(ref,layer,module) ON CONFLICT DO NOTHING;
        ELSE
            DELETE FROM platform.flag WHERE scope_id=ref AND scope=layer AND feature=module;
        END IF;
        result := jsonb_build_object('changed_workspaces',ARRAY(SELECT name FROM platform.account x
            WHERE (module=ANY(platform.effective(x)))<>(name=ANY(affected)) ORDER BY name));
    WHEN 'coupon','amend','revoke','delete' THEN
        IF op IN ('coupon','amend') AND a.status<>'active' THEN RAISE no_data_found; END IF;
        IF op='coupon' THEN
            INSERT INTO platform.coupon(account_id,percent,duration,cycles)
                VALUES(target,(b->>'percent')::numeric,b->>'duration',(b->>'cycles')::int) RETURNING * INTO d;
        ELSIF op='amend' THEN
            UPDATE platform.coupon SET percent=(b->>'percent')::numeric,duration=b->>'duration',cycles=(b->>'cycles')::int
                WHERE id=ref AND account_id=target AND NOT revoked RETURNING * INTO STRICT d;
        ELSIF op='revoke' THEN
            UPDATE platform.coupon SET revoked=true WHERE id=ref AND account_id=target AND NOT revoked RETURNING * INTO STRICT d;
        ELSE
            DELETE FROM platform.coupon WHERE id=ref AND account_id=target AND revoked RETURNING * INTO STRICT d;
        END IF;
        result := result || jsonb_build_object('percentage',d.percent,'term',d.duration,'cycles',d.cycles);
        IF NOT d.revoked THEN
            SELECT CASE a.cadence WHEN 'monthly' THEN monthly ELSE annual END INTO STRICT amount FROM platform.plan WHERE id=a.plan_id;
            discount := round(amount*d.percent/100);
            result := result || jsonb_build_object('fee',amount,'discount',discount,'net',amount-discount,'cadence',a.cadence);
        END IF;
    ELSE RAISE no_data_found;
    END CASE;
    IF a.id IS NOT NULL THEN
        result := result || jsonb_build_object('after',platform.effective(a));
    END IF;
    RETURN result || jsonb_build_object('resource',coalesce(d.id,partner.id,a.id,p.id,config.id,announcement.id,ref));
END $$;

CREATE FUNCTION platform.business(digest bytea, view_ref uuid, operation text, expected uuid,
    b jsonb, review_id uuid, purpose text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE
    s platform.login;
    p platform.principal;
    current_rev uuid;
    proposal platform.review;
    report jsonb;
    fingerprint bytea;
    decision text := 'denied';
    event_name text := 'business';
BEGIN
    SELECT * INTO s FROM platform.login WHERE verifier=digest AND NOT ended FOR UPDATE;
    IF NOT FOUND THEN RETURN NULL; END IF;
    SELECT * INTO STRICT p FROM platform.principal WHERE actor=s.actor FOR SHARE;
    IF p.epoch<>s.epoch OR s.view_id IS DISTINCT FROM view_ref OR s.proof+interval '15 minutes'<=clock_timestamp()
        THEN RETURN NULL; END IF;
    IF p.authority='owner' THEN
        IF operation='directory' THEN
            RETURN platform.directory();
        END IF;
        SELECT revision INTO STRICT current_rev FROM platform.catalog FOR UPDATE;
        IF current_rev IS DISTINCT FROM expected THEN
            decision := 'conflict';
        ELSIF s.proof+interval '5 minutes'>clock_timestamp() AND operation IN ('preview','confirm')
              AND purpose IN ('setup','request','correction','policy') AND jsonb_typeof(b)='object' THEN
            fingerprint := sha256(convert_to(jsonb_build_array(expected,b,purpose)::text,'UTF8'));
            IF operation='confirm' THEN
                SELECT * INTO proposal FROM platform.review WHERE id=review_id AND view_id=s.view_id;
            END IF;
            IF operation='preview' OR (proposal.fingerprint=fingerprint AND proposal.expires>clock_timestamp()) THEN
                BEGIN
                    report := platform.apply_business(b);
                    IF operation='preview' THEN RAISE SQLSTATE 'ZP001'; END IF;
                    UPDATE platform.catalog SET revision=gen_random_uuid();
                    DELETE FROM platform.review;
                    event_name := 'business:' || (b->>'kind') || ':' || coalesce(b->>'account','-') || ':' || coalesce(report->>'resource','global');
                    decision := 'allowed';
                EXCEPTION
                    WHEN SQLSTATE 'ZP001' THEN
                        DELETE FROM platform.review WHERE view_id=s.view_id OR expires<=clock_timestamp();
                        INSERT INTO platform.review(view_id,fingerprint) VALUES(s.view_id,fingerprint) RETURNING * INTO proposal;
                        RETURN jsonb_build_object('review',proposal.id,'expires',proposal.expires,'impact',report-'resource');
                    WHEN no_data_found OR integrity_constraint_violation OR data_exception THEN
                        decision := 'conflict';
                END;
            ELSE
                decision := 'conflict';
            END IF;
        END IF;
    END IF;
    INSERT INTO platform.audit(actor,event,outcome,reason) VALUES(s.actor,event_name,decision,
        CASE WHEN purpose IN ('setup','request','correction','policy') THEN purpose END);
    RETURN jsonb_build_object('outcome',decision,'resource',report->'resource');
END $$;
GRANT EXECUTE ON FUNCTION platform.business(bytea,uuid,text,uuid,jsonb,uuid,text) TO of_platform_api;
COMMIT;

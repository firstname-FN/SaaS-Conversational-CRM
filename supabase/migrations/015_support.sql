-- Package 3. Disposable peer cluster only. No customer or merchant data is copied.
BEGIN;
SET LOCAL lock_timeout='2s';
SET LOCAL statement_timeout='10s';
DO $$ BEGIN
    IF current_setting('listen_addresses')<>'' OR inet_server_addr() IS NOT NULL THEN
        RAISE EXCEPTION 'Private socket only';
    END IF;
END $$;
CREATE SCHEMA continuity AUTHORIZATION of_platform_guard;
REVOKE ALL ON SCHEMA continuity FROM PUBLIC;
GRANT USAGE,CREATE ON SCHEMA continuity TO of_guard;
SET LOCAL ROLE of_guard;
-- The bridge exposes only verified membership, never sessions, profiles or CRM records.
CREATE FUNCTION continuity.owner_identity() RETURNS TABLE(tenant uuid, subject uuid, epoch uuid)
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT p.tenant,p.subject,m.epoch FROM crm.principal() p
        JOIN private.members m ON m.tenant=p.tenant AND m.subject=p.subject
        WHERE p.fresh AND p.capability='workspace_owner' FOR SHARE OF m
$$;
CREATE FUNCTION continuity.membership(t uuid,own uuid,member_id uuid)
RETURNS TABLE(owner_epoch uuid,member_epoch uuid,role_name text)
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT o.epoch,m.epoch,m.capability::text FROM private.tenants w
    JOIN private.members o ON o.tenant=w.id JOIN private.members m ON m.tenant=w.id
    WHERE w.id=t AND NOT w.suspended AND o.subject=own AND o.active AND o.capability='workspace_owner'
      AND m.subject=member_id AND m.active FOR SHARE OF w,o,m
$$;
REVOKE ALL ON FUNCTION continuity.owner_identity(),continuity.membership(uuid,uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION continuity.owner_identity(),continuity.membership(uuid,uuid,uuid) TO of_platform_guard;
RESET ROLE;
REVOKE CREATE ON SCHEMA continuity FROM of_guard;
SET LOCAL ROLE of_platform_guard;

-- Fixture-only identity bindings. Transferring a service account never provisions a CRM identity.
CREATE TABLE platform.support_link (
    account uuid PRIMARY KEY REFERENCES platform.account, tenant uuid UNIQUE NOT NULL,
    recipient uuid NOT NULL REFERENCES platform.recipient, owner_subject uuid NOT NULL,
    reviewer uuid NOT NULL REFERENCES platform.principal, hold boolean NOT NULL DEFAULT false
);
CREATE TABLE platform.support_member (
    account uuid REFERENCES platform.support_link, subject uuid NOT NULL,
    alias text NOT NULL CHECK(alias ~ '^Member [0-9]{2}$'),
    layout text CHECK(layout IN ('Compact','Comfortable')),
    revision uuid NOT NULL DEFAULT gen_random_uuid(),
    PRIMARY KEY(account,subject), UNIQUE(account,alias)
);
CREATE TABLE platform.support_case (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(), account uuid NOT NULL, subject uuid NOT NULL,
    account_epoch uuid NOT NULL, owner_epoch uuid NOT NULL, member_epoch uuid NOT NULL,
    purpose text NOT NULL CHECK(purpose IN ('display','repair','restore','security','recovery')),
    incident_ref text UNIQUE, reviewer uuid REFERENCES platform.principal, initiator uuid,
    opened timestamptz NOT NULL DEFAULT clock_timestamp(), deadline timestamptz NOT NULL,
    closed timestamptz, reviewed timestamptz, acknowledged timestamptz,
    FOREIGN KEY(account,subject) REFERENCES platform.support_member,
    CHECK ((purpose IN ('security','recovery'))=(incident_ref IS NOT NULL)),
    CHECK (incident_ref IS NULL OR (reviewer IS NOT NULL AND initiator IS NOT NULL AND reviewer<>initiator))
);
CREATE TABLE platform.support_event (
    seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, item uuid NOT NULL REFERENCES platform.support_case,
    actor text NOT NULL, action text NOT NULL, mode text NOT NULL, recorded timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX support_timeline ON platform.support_event(item,seq DESC);
CREATE TABLE platform.support_lease (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(), view_id uuid UNIQUE NOT NULL REFERENCES platform.login(view_id),
    item uuid NOT NULL REFERENCES platform.support_case, mode text NOT NULL CHECK(mode IN ('preview','elevated','recovery')),
    expires timestamptz NOT NULL, revision uuid NOT NULL, requested_copy uuid, proposed text CHECK(proposed IN ('Compact','Comfortable','Reset'))
);
CREATE TABLE platform.support_copy (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(), item uuid UNIQUE NOT NULL REFERENCES platform.support_case,
    image jsonb NOT NULL, checksum bytea NOT NULL, contract bytea NOT NULL, created timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE platform.quarantine (
    snapshot uuid PRIMARY KEY REFERENCES platform.support_copy, image jsonb NOT NULL,
    verified_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
DO $$
DECLARE item text;
BEGIN
    FOREACH item IN ARRAY ARRAY['support_link','support_member','support_case','support_event','support_lease','support_copy','quarantine'] LOOP
        EXECUTE format('ALTER TABLE platform.%I ENABLE ROW LEVEL SECURITY',item);
        EXECUTE format('ALTER TABLE platform.%I FORCE ROW LEVEL SECURITY',item);
        IF item IN ('support_event','support_copy','quarantine') THEN
            EXECUTE format('CREATE POLICY inspect ON platform.%I FOR SELECT TO of_platform_guard USING(true)',item);
            EXECUTE format('CREATE POLICY append ON platform.%I FOR INSERT TO of_platform_guard WITH CHECK(true)',item);
        ELSE
            EXECUTE format('CREATE POLICY internal ON platform.%I TO of_platform_guard USING(true)',item);
        END IF;
    END LOOP;
END $$;

CREATE FUNCTION platform.end_support(v uuid, why text) RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE l platform.support_lease;
BEGIN
    DELETE FROM platform.support_lease WHERE view_id=v RETURNING * INTO l;
    IF FOUND THEN
        INSERT INTO platform.support_event(item,actor,action,mode)
        SELECT l.item,p.badge,why,l.mode FROM platform.login s JOIN platform.principal p USING(actor) WHERE s.view_id=v;
    END IF;
END $$;
CREATE FUNCTION platform.close_support(c uuid, who text, why text) RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    UPDATE platform.support_case SET closed=clock_timestamp() WHERE id=c AND closed IS NULL;
    IF FOUND THEN
        PERFORM platform.end_support(view_id,'access ended') FROM platform.support_lease WHERE item=c;
        INSERT INTO platform.support_event(item,actor,action,mode) VALUES(c,who,why,'case');
    END IF;
END $$;

-- An old service epoch or platform designation cannot be revived by reactivation.
CREATE FUNCTION platform.support_invalidate() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF TG_TABLE_NAME='account' THEN
        PERFORM platform.close_support(id,'System','service authority changed') FROM platform.support_case
            WHERE account=NEW.id AND closed IS NULL;
    ELSE
        PERFORM platform.end_support(view_id,'platform authority changed') FROM platform.login WHERE actor=NEW.actor;
        PERFORM platform.close_support(id,'System','incident authority changed') FROM platform.support_case
            WHERE (initiator=NEW.actor OR reviewer=NEW.actor) AND closed IS NULL;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER service_support_revocation AFTER UPDATE ON platform.account
    FOR EACH ROW EXECUTE FUNCTION platform.support_invalidate();
CREATE TRIGGER principal_support_revocation AFTER UPDATE ON platform.principal
    FOR EACH ROW EXECUTE FUNCTION platform.support_invalidate();

-- Owner calls carry no workspace selector or operator identity.
CREATE FUNCTION continuity.owner_support(op text, item_id uuid, selected text, scope_name text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE
    p record;
    a platform.account;
    m platform.support_member;
    identity_row record;
    c platform.support_case;
BEGIN
    SELECT * INTO p FROM continuity.owner_identity();
    IF NOT FOUND THEN RETURN NULL; END IF;
    SELECT x.* INTO a FROM platform.account x JOIN platform.support_link l ON l.account=x.id
        WHERE l.tenant=p.tenant AND l.owner_subject=p.subject AND l.recipient=x.owner_id FOR UPDATE OF x;
    IF NOT FOUND THEN RETURN NULL; END IF;
    PERFORM platform.close_support(id,'System','ticket expired') FROM platform.support_case
        WHERE account=a.id AND closed IS NULL AND deadline<=clock_timestamp();
    IF op='open' AND scope_name IN ('display','repair','restore') AND a.status='active' THEN
        SELECT * INTO m FROM platform.support_member WHERE account=a.id AND alias=selected;
        IF NOT FOUND THEN RETURN NULL; END IF;
        SELECT * INTO identity_row FROM continuity.membership(p.tenant,p.subject,m.subject);
        IF NOT FOUND THEN RETURN NULL; END IF;
        IF EXISTS(SELECT FROM platform.support_case WHERE account=a.id AND subject=m.subject AND incident_ref IS NULL
            AND closed IS NULL AND deadline>clock_timestamp() AND account_epoch=a.epoch AND owner_epoch=p.epoch
            AND member_epoch=identity_row.member_epoch) THEN RETURN jsonb_build_object('conflict',true); END IF;
        INSERT INTO platform.support_case(account,subject,account_epoch,owner_epoch,member_epoch,purpose,deadline)
        VALUES(a.id,m.subject,a.epoch,p.epoch,identity_row.member_epoch,scope_name,clock_timestamp()+interval '30 minutes') RETURNING * INTO c;
        INSERT INTO platform.support_event(item,actor,action,mode) VALUES(c.id,'Workspace owner','ticket opened','case');
    ELSIF op IN ('close','acknowledge') THEN
        SELECT * INTO c FROM platform.support_case WHERE account=a.id AND id=item_id FOR UPDATE;
        IF NOT FOUND THEN RETURN NULL; END IF;
        IF op='close' AND c.incident_ref IS NULL AND c.closed IS NULL THEN
            PERFORM platform.close_support(c.id,'Workspace owner','owner closed ticket');
        ELSIF op='acknowledge' AND c.incident_ref IS NOT NULL AND c.acknowledged IS NULL THEN
            UPDATE platform.support_case SET acknowledged=clock_timestamp() WHERE id=c.id;
            INSERT INTO platform.support_event(item,actor,action,mode) VALUES(c.id,'Workspace owner','notice acknowledged','incident');
        ELSE RETURN NULL; END IF;
    ELSIF op IS DISTINCT FROM 'state' THEN RETURN NULL;
    END IF;
    RETURN jsonb_build_object('name',a.name,'members',ARRAY(SELECT alias FROM platform.support_member WHERE account=a.id ORDER BY alias),
        'cases',ARRAY(SELECT jsonb_build_object('id',k.id,'member',u.alias,'purpose',k.purpose,'reference',k.incident_ref,
            'deadline',k.deadline,'closed',k.closed,'reviewed',k.reviewed,'acknowledged',k.acknowledged,
            'events',ARRAY(SELECT jsonb_build_object('actor',e.actor,'action',e.action,'mode',e.mode,'time',e.recorded)
                FROM platform.support_event e WHERE e.item=k.id ORDER BY e.seq DESC LIMIT 100))
            FROM platform.support_case k JOIN platform.support_member u USING(account,subject)
            WHERE k.account=a.id ORDER BY k.opened DESC LIMIT 100));
END $$;
GRANT USAGE ON SCHEMA continuity TO of_api;
GRANT EXECUTE ON FUNCTION continuity.owner_support(text,uuid,text,text) TO of_api;

-- No commerce, staff administration or mode switch during a private lease. Check
-- after locking the login so simultaneous entry and mutation cannot interleave.
ALTER FUNCTION platform.business(bytea,uuid,text,uuid,jsonb,uuid,text) RENAME TO business_internal;
ALTER FUNCTION platform.command(bytea,text,uuid,uuid,text,int,text,uuid) RENAME TO command_internal;
REVOKE EXECUTE ON FUNCTION platform.business_internal(bytea,uuid,text,uuid,jsonb,uuid,text),
    platform.command_internal(bytea,text,uuid,uuid,text,int,text,uuid) FROM of_platform_api;
CREATE FUNCTION platform.busy(d bytea) RETURNS boolean LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE v uuid;
BEGIN
    SELECT view_id INTO v FROM platform.login WHERE verifier=d AND NOT ended FOR UPDATE;
    IF EXISTS(SELECT FROM platform.support_lease WHERE view_id=v AND expires<=clock_timestamp()) THEN
        PERFORM platform.end_support(v,'expired');
    END IF;
    RETURN EXISTS(SELECT FROM platform.support_lease WHERE view_id=v);
END $$;
CREATE FUNCTION platform.business(digest bytea,view_ref uuid,operation text,expected uuid,b jsonb,review_id uuid,purpose text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    IF platform.busy(digest) THEN RETURN jsonb_build_object('outcome','denied'); END IF;
    RETURN platform.business_internal(digest,view_ref,operation,expected,b,review_id,purpose);
END $$;
CREATE FUNCTION platform.command(digest bytea,operation text,recipient uuid,expected uuid,permission text,hours int,purpose text,view_ref uuid)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE occupied boolean; result jsonb;
BEGIN
    occupied := platform.busy(digest);
    IF occupied AND operation NOT IN ('state','logout') THEN RETURN jsonb_build_object('outcome','denied'); END IF;
    result := platform.command_internal(digest,operation,recipient,expected,permission,hours,purpose,view_ref);
    IF occupied AND operation='state' AND result IS NOT NULL THEN
        result := (result-'staff') || jsonb_build_object('private',true);
    ELSIF occupied AND operation='logout' AND result->>'outcome'='allowed' THEN
        PERFORM platform.end_support(view_ref,'logout');
    END IF;
    RETURN result;
END $$;
GRANT EXECUTE ON FUNCTION platform.business(bytea,uuid,text,uuid,jsonb,uuid,text),
    platform.command(bytea,text,uuid,uuid,text,int,text,uuid) TO of_platform_api;

CREATE FUNCTION platform.support_internal(digest bytea,view_ref uuid,op text,account_id uuid,item_id uuid,
    lease_id uuid,choice text,incident_code text,member_alias text,copy_id uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE
    s platform.login;
    p platform.principal;
    a platform.account;
    link platform.support_link;
    m platform.support_member;
    c platform.support_case;
    l platform.support_lease;
    saved platform.support_copy;
    identity_row record;
    evidence jsonb;
    contract_hash bytea;
    result jsonb := '{}'::jsonb;
    refused jsonb := jsonb_build_object('outcome','denied');
    activity text;
    access_mode text := 'case';
    fresh_until timestamptz;
BEGIN
    SELECT * INTO s FROM platform.login WHERE verifier=digest AND view_id=view_ref AND NOT ended FOR UPDATE;
    IF NOT FOUND THEN RETURN NULL; END IF;
    SELECT * INTO STRICT p FROM platform.principal WHERE actor=s.actor FOR SHARE;
    fresh_until := s.proof+interval '5 minutes';
    IF p.epoch<>s.epoch OR p.authority='disabled' OR least(s.proof+interval '15 minutes',p.until_at)<=clock_timestamp() THEN
        PERFORM platform.end_support(view_ref,'session revoked'); RETURN NULL;
    END IF;
    IF op IN ('reviews','review') AND p.authority='personal_history' THEN
        IF op='reviews' THEN
            RETURN jsonb_build_object('reviews',ARRAY(SELECT jsonb_build_object('id',k.id,'reference',k.incident_ref,
                'purpose',k.purpose,'closed',k.closed,'expires',k.deadline,'events',ARRAY(SELECT jsonb_build_object(
                    'actor',e.actor,'action',e.action,'time',e.recorded) FROM platform.support_event e WHERE e.item=k.id ORDER BY e.seq))
                FROM platform.support_case k WHERE k.reviewer=p.actor AND k.initiator<>p.actor AND k.reviewed IS NULL
                AND (k.closed IS NOT NULL OR k.deadline<=clock_timestamp()) ORDER BY k.opened DESC));
        END IF;
        UPDATE platform.support_case SET reviewed=clock_timestamp() WHERE id=item_id AND reviewer=p.actor
            AND initiator<>p.actor AND reviewed IS NULL AND (closed IS NOT NULL OR deadline<=clock_timestamp())
            AND fresh_until>clock_timestamp() RETURNING * INTO c;
        IF NOT FOUND THEN RETURN refused; END IF;
        activity := 'independent review recorded'; access_mode := 'review';
    ELSIF p.authority<>'owner' THEN RETURN refused;
    ELSIF op='exit' THEN
        PERFORM platform.end_support(view_ref,'explicit exit'); RETURN jsonb_build_object('ended',true);
    ELSIF op='queue' AND NOT platform.busy(digest) THEN
        RETURN jsonb_build_object('accounts',ARRAY(SELECT jsonb_build_object('id',x.id,'name',x.name,
            'members',ARRAY(SELECT u.alias FROM platform.support_member u WHERE u.account=x.id ORDER BY u.alias))
            FROM platform.account x JOIN platform.support_link y ON y.account=x.id
            WHERE x.status='active' AND x.owner_id=y.recipient ORDER BY x.name),
            'cases',ARRAY(SELECT jsonb_build_object('id',k.id,'account',x.id,'name',x.name,'member',u.alias,
              'purpose',k.purpose,'deadline',k.deadline,'reference',k.incident_ref,'closed',k.closed,'reviewed',k.reviewed,
              'copy',b.id,'verified',q.verified_at,'stale',k.account_epoch<>x.epoch)
            FROM platform.support_case k JOIN platform.account x ON x.id=k.account
            JOIN platform.support_member u ON u.account=x.id AND u.subject=k.subject
            LEFT JOIN platform.support_copy b ON b.item=k.id LEFT JOIN platform.quarantine q ON q.snapshot=b.id
            ORDER BY k.opened DESC LIMIT 100));
    ELSE
        SELECT * INTO l FROM platform.support_lease WHERE view_id=s.view_id;
        IF l.id IS NOT NULL AND (op NOT IN ('pulse','apply') OR lease_id IS DISTINCT FROM l.id OR item_id IS DISTINCT FROM l.item)
            THEN RETURN refused; END IF;
        IF l.id IS NULL AND op IN ('pulse','apply') THEN RETURN refused; END IF;
        -- Serialize the quarantine check with contract/coupon writes (same lock order as Package 2).
        IF op='apply' AND l.mode='recovery' THEN PERFORM FROM platform.catalog FOR SHARE; END IF;
        SELECT * INTO a FROM platform.account WHERE id=account_id FOR SHARE;
        IF NOT FOUND THEN RETURN refused; END IF;
        SELECT * INTO link FROM platform.support_link WHERE account=a.id FOR SHARE;
        IF NOT FOUND THEN RETURN refused; END IF;
        IF op='incident' THEN
            IF choice NOT IN ('security','recovery') OR incident_code IS NULL OR incident_code !~ '^(SEC|REC)-[0-9]{6}$'
               OR (choice='security')<>(left(incident_code,3)='SEC') OR fresh_until<=clock_timestamp()
               OR link.reviewer=p.actor OR NOT EXISTS(SELECT FROM platform.principal WHERE actor=link.reviewer
                    AND authority='personal_history' AND until_at>clock_timestamp()) THEN RETURN refused; END IF;
            SELECT * INTO m FROM platform.support_member WHERE account=a.id AND alias=member_alias FOR UPDATE;
            IF NOT FOUND THEN RETURN refused; END IF;
        ELSE
            SELECT * INTO c FROM platform.support_case WHERE id=item_id AND account=a.id FOR UPDATE;
            IF NOT FOUND THEN RETURN refused; END IF;
            SELECT * INTO STRICT m FROM platform.support_member WHERE account=a.id AND subject=c.subject FOR UPDATE;
        END IF;
        SELECT * INTO identity_row FROM continuity.membership(link.tenant,link.owner_subject,m.subject);
        IF NOT FOUND OR a.status<>'active' OR a.owner_id<>link.recipient OR p.actor IN (m.subject,link.owner_subject)
            OR (c.id IS NOT NULL AND (c.closed IS NOT NULL OR c.deadline<=clock_timestamp() OR c.account_epoch<>a.epoch
                OR c.owner_epoch<>identity_row.owner_epoch OR c.member_epoch<>identity_row.member_epoch
                OR (c.initiator IS NOT NULL AND c.initiator<>p.actor))) THEN
            IF c.id IS NOT NULL AND c.closed IS NULL THEN PERFORM platform.close_support(c.id,'System','expired or revoked'); END IF;
            RETURN refused;
        END IF;
        IF op='incident' THEN
            INSERT INTO platform.support_case(account,subject,account_epoch,owner_epoch,member_epoch,purpose,
                incident_ref,reviewer,initiator,deadline)
            VALUES(a.id,m.subject,a.epoch,identity_row.owner_epoch,identity_row.member_epoch,choice,
                incident_code,link.reviewer,p.actor,clock_timestamp()+interval '10 minutes')
            ON CONFLICT DO NOTHING RETURNING * INTO c;
            IF NOT FOUND THEN RETURN refused; END IF;
            -- The owner inbox is the protected timeline itself. No external messaging.
            activity := 'incident opened · owner notified'; access_mode := 'incident';
        ELSIF op='resolve' THEN
            PERFORM platform.close_support(c.id,p.badge,'resolved'); RETURN jsonb_build_object('ended',true);
        ELSIF op IN ('pulse','apply') THEN
            IF l.expires<=clock_timestamp() OR l.revision<>m.revision THEN
                PERFORM platform.end_support(s.view_id,'expired or stale'); RETURN refused;
            END IF;
            IF op='pulse' THEN RETURN jsonb_build_object('expires',l.expires); END IF;
            IF l.mode NOT IN ('elevated','recovery') OR fresh_until<=clock_timestamp() THEN RETURN refused; END IF;
            access_mode := l.mode;
            IF l.mode='elevated' THEN
                IF copy_id IS NOT NULL THEN RETURN refused; END IF;
                IF c.purpose NOT IN ('repair','security') OR l.proposed IS NULL THEN RETURN refused; END IF;
                UPDATE platform.support_member SET layout=nullif(l.proposed,'Reset'),revision=gen_random_uuid()
                WHERE account=c.account AND subject=c.subject AND revision=l.revision;
                IF NOT FOUND THEN RETURN refused; END IF;
                activity := CASE WHEN l.proposed='Reset' THEN 'removed layout override'
                                WHEN m.layout IS NULL THEN 'created layout override' ELSE 'updated layout override' END;
            ELSE
                IF c.purpose NOT IN ('restore','recovery') OR link.hold THEN RETURN refused; END IF;
                -- Capture only the selected member's setting, never authority, tokens, coupons or ledger entries.
                SELECT sha256(convert_to(jsonb_build_array(a.plan_id,a.cadence,
                    ARRAY(SELECT to_jsonb(d) FROM platform.coupon d WHERE d.account_id=a.id ORDER BY d.id))::text,'UTF8'))
                    INTO contract_hash;
                IF l.requested_copy IS DISTINCT FROM copy_id THEN RETURN refused; END IF;
                IF copy_id IS NULL THEN
                    evidence := jsonb_build_object('account',a.id,'member',m.subject,'layout',m.layout);
                    INSERT INTO platform.support_copy(item,image,checksum,contract)
                        VALUES(c.id,evidence,sha256(convert_to(evidence::text,'UTF8')),contract_hash)
                        ON CONFLICT DO NOTHING RETURNING * INTO saved;
                    IF NOT FOUND THEN RETURN refused; END IF;
                    activity := 'backup sealed';
                ELSE
                    SELECT * INTO saved FROM platform.support_copy WHERE id=copy_id AND item=c.id;
                    IF NOT FOUND OR saved.checksum<>sha256(convert_to(saved.image::text,'UTF8'))
                       OR saved.contract<>contract_hash OR saved.image->>'account' IS DISTINCT FROM a.id::text
                       OR saved.image->>'member' IS DISTINCT FROM m.subject::text THEN RETURN refused; END IF;
                    INSERT INTO platform.quarantine(snapshot,image) VALUES(saved.id,saved.image) ON CONFLICT DO NOTHING;
                    IF NOT FOUND THEN RETURN refused; END IF;
                    activity := 'restore verified in quarantine';
                END IF;
            END IF;
            DELETE FROM platform.support_lease WHERE id=l.id;
        ELSIF op IN ('preview','prepare','backup','restore') THEN
            IF fresh_until<=clock_timestamp() THEN RETURN refused; END IF;
            IF op='preview' AND c.purpose IN ('display','repair','security') THEN
                access_mode := 'preview';
            ELSIF op='prepare' AND choice IN ('Compact','Comfortable','Reset') AND
                (c.purpose='repair' OR (c.purpose='security' AND choice='Reset')) THEN
                access_mode := 'elevated';
            ELSIF op IN ('backup','restore') AND c.purpose IN ('restore','recovery') AND NOT link.hold THEN
                IF (op='restore' AND NOT EXISTS(SELECT FROM platform.support_copy WHERE item=c.id AND id=copy_id))
                   OR (op='backup' AND EXISTS(SELECT FROM platform.support_copy WHERE item=c.id)) THEN RETURN refused; END IF;
                access_mode := 'recovery';
            ELSE RETURN refused; END IF;
            INSERT INTO platform.support_lease(view_id,item,mode,expires,revision,requested_copy,proposed)
                VALUES(s.view_id,c.id,access_mode,least(clock_timestamp()+interval '3 minutes',fresh_until,c.deadline),
                    m.revision,CASE WHEN op='restore' THEN copy_id END,CASE WHEN op='prepare' THEN choice END) RETURNING * INTO l;
            activity := op || ' started';
            result := jsonb_build_object('lease',l.id,'expires',l.expires,'mode',access_mode,'workspace',a.name,
                'actor',p.badge,'member',m.alias,'role',identity_row.role_name,'purpose',c.purpose,
                'layout',CASE WHEN access_mode<>'recovery' THEN coalesce(m.layout,'Default') END,'proposed',l.proposed);
        ELSE RETURN refused; END IF;
    END IF;
    INSERT INTO platform.support_event(item,actor,action,mode) VALUES(c.id,p.badge,activity,access_mode);
    RETURN result || jsonb_build_object('case',c.id,'action',activity);
END $$;
-- Record authenticated refusals without persisting customer content or caller-provided labels.
CREATE FUNCTION platform.support(digest bytea,view_ref uuid,op text,account_id uuid,item_id uuid,
    lease_id uuid,choice text,incident_code text,member_alias text,copy_id uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE result jsonb;
BEGIN
    result := platform.support_internal(digest,view_ref,op,account_id,item_id,lease_id,choice,incident_code,member_alias,copy_id);
    IF result->>'outcome'='denied' THEN
        INSERT INTO platform.audit(actor,event,outcome) SELECT actor,'support_refused','denied'
            FROM platform.login WHERE verifier=digest AND view_id=view_ref AND NOT ended;
    END IF;
    RETURN result;
END $$;
GRANT EXECUTE ON FUNCTION platform.support(bytea,uuid,text,uuid,uuid,uuid,text,text,text,uuid) TO of_platform_api;
COMMIT;

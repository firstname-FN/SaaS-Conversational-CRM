-- Step Z only: install last in a dedicated, disposable integration cluster.
BEGIN;
SET LOCAL lock_timeout='2s';
SET LOCAL statement_timeout='10s';
DO $$ BEGIN
    IF current_setting('listen_addresses')<>'' OR inet_server_addr() IS NOT NULL THEN
        RAISE EXCEPTION 'Private socket only';
    END IF;
END $$;
GRANT CREATE ON SCHEMA continuity TO of_guard;
SET LOCAL ROLE of_platform_guard;
-- Seeded by the isolated fixture only. Neither portal clients nor CRM roles can map plans or subjects.
CREATE TABLE platform.mapping (
    plan_id uuid PRIMARY KEY REFERENCES platform.plan, version int NOT NULL,
    tier text NOT NULL CHECK(tier IN ('starter','team')), max_seats int NOT NULL CHECK(max_seats BETWEEN 1 AND 100)
);
CREATE TABLE platform.designation (
    recipient uuid PRIMARY KEY REFERENCES platform.recipient, subject uuid NOT NULL
);
ALTER TABLE platform.mapping ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform.mapping FORCE ROW LEVEL SECURITY;
CREATE POLICY mapping_read ON platform.mapping FOR SELECT TO of_platform_guard USING(true);
ALTER TABLE platform.designation ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform.designation FORCE ROW LEVEL SECURITY;
CREATE POLICY designation_read ON platform.designation FOR SELECT TO of_platform_guard USING(true);

-- Contract validation also runs at the billing boundary, before recording a sale.
CREATE FUNCTION platform.require_mapping() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE selected uuid;
BEGIN
    SELECT plan_id INTO selected FROM platform.account WHERE id=NEW.account;
    IF NOT EXISTS(SELECT FROM platform.account a JOIN platform.designation d ON d.recipient=a.owner_id
        JOIN platform.recipient r ON r.id=d.recipient WHERE a.id=NEW.account AND r.verified) THEN
        RAISE no_data_found;
    END IF;
    IF EXISTS(SELECT FROM unnest(ARRAY[selected,NEW.next_plan]) wanted
        WHERE wanted IS NOT NULL AND NOT EXISTS(
            SELECT FROM platform.plan p JOIN platform.mapping m ON m.plan_id=p.id AND m.version=p.version
            WHERE p.id=wanted AND p.seats<=m.max_seats AND p.features <@ ARRAY['Reports','API']
            AND p.contacts<=CASE WHEN m.tier='starter' THEN 100 ELSE 1000 END)) THEN
        RAISE no_data_found;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER mapped BEFORE INSERT OR UPDATE OF next_plan ON platform.subscription
    FOR EACH ROW EXECUTE FUNCTION platform.require_mapping();

-- The account, not the caller, selects the plan, limits, recipient and trial clock.
CREATE FUNCTION continuity.contract(target uuid) RETURNS TABLE(
    recipient uuid, subject uuid, business text, tier text, seats int, contacts int,
    phase text, deadline timestamptz, plan_id uuid, modules text[], cadence text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT a.owner_id,d.subject,a.name,m.tier,p.seats,p.contacts,
        CASE WHEN a.status='active' AND r.verified AND a.owner_id=v.recipient
          AND m.version=p.version AND p.seats<=m.max_seats
          AND p.contacts<=CASE WHEN m.tier='starter' THEN 100 ELSE 1000 END
          AND p.features <@ ARRAY['Reports','API'] AND s.today<s.boundary
          AND (s.phase IN ('trial','current') OR (s.phase='grace' AND EXISTS(
            SELECT FROM platform.invoice i WHERE i.account=a.id AND i.cycle=s.cycle-1
              AND (platform.balance(i)->>'paid')::bigint>0)))
          THEN s.phase ELSE 'blocked' END,
        s.boundary::timestamp AT TIME ZONE 'UTC',p.id,platform.effective(a),a.cadence
    FROM platform.account a JOIN platform.recipient r ON r.id=a.owner_id
    JOIN platform.plan p ON p.id=a.plan_id JOIN platform.subscription s ON s.account=a.id
    JOIN platform.provisioned v ON v.account=a.id
    LEFT JOIN platform.mapping m ON m.plan_id=p.id
    LEFT JOIN platform.designation d ON d.recipient=a.owner_id WHERE a.id=target
$$;
REVOKE ALL ON FUNCTION continuity.contract(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION continuity.contract(uuid) TO of_guard;
RESET ROLE;
SET LOCAL ROLE of_guard;
CREATE TABLE private.binding (
    account uuid PRIMARY KEY, tenant uuid UNIQUE NOT NULL DEFAULT gen_random_uuid(), recipient uuid NOT NULL,
    owner_id uuid NOT NULL, state text NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','applying','active')),
    generation uuid NOT NULL DEFAULT gen_random_uuid(), expires timestamptz NOT NULL,
    verifier bytea, review_until timestamptz, operation uuid UNIQUE, zone text, accent text, policy jsonb NOT NULL,
    changed timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE private.activation_log (
    event_id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant uuid NOT NULL, actor uuid,
    generation uuid NOT NULL, action text NOT NULL, target uuid, recorded timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE private.recovered (subject uuid PRIMARY KEY, cutoff timestamptz NOT NULL);
CREATE TABLE private.claim_nonce (id uuid PRIMARY KEY);
DO $$ DECLARE item text; BEGIN
    FOREACH item IN ARRAY ARRAY['binding','activation_log','recovered','claim_nonce'] LOOP
        EXECUTE format('ALTER TABLE private.%I ENABLE ROW LEVEL SECURITY',item);
        EXECUTE format('ALTER TABLE private.%I FORCE ROW LEVEL SECURITY',item);
        EXECUTE format('CREATE POLICY inspect ON private.%I FOR SELECT TO of_guard USING(true)',item);
        EXECUTE format('CREATE POLICY append ON private.%I FOR INSERT TO of_guard WITH CHECK(true)',item);
    END LOOP;
END $$;
CREATE POLICY revise ON private.binding FOR UPDATE TO of_guard USING(true) WITH CHECK(true);
CREATE POLICY revise ON private.recovered FOR UPDATE TO of_guard USING(true) WITH CHECK(true);

-- Synchronous projection: every restriction fences old sessions, invitations and deferred effects
-- in the very transaction committing the platform transition (including rollback previews).
CREATE FUNCTION continuity.refresh_binding(target uuid) RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE c record; b private.binding; data jsonb;
BEGIN
    SELECT * INTO c FROM continuity.contract(target);
    IF NOT FOUND THEN RETURN; END IF;
    data:=to_jsonb(c);
    SELECT * INTO b FROM private.binding WHERE account=target FOR UPDATE;
    IF NOT FOUND THEN
        IF c.phase NOT IN ('trial','current') OR c.subject IS NULL THEN RETURN; END IF;
        INSERT INTO private.binding(account,recipient,owner_id,policy,expires)
          VALUES(target,c.recipient,c.subject,data,least(c.deadline,clock_timestamp()+interval '24 hours')) RETURNING * INTO b;
    ELSE
        IF b.policy=data THEN RETURN; END IF;
        IF c.recipient<>b.recipient OR c.subject IS DISTINCT FROM b.owner_id THEN
            RAISE no_data_found; -- transfer requires separate verified cutover
        END IF;
        IF b.state='active' THEN
            PERFORM FROM private.tenants WHERE id=b.tenant FOR UPDATE;
            UPDATE private.sessions SET revoked=true WHERE tenant=b.tenant AND NOT revoked;
            DELETE FROM private.invites WHERE tenant=b.tenant;
            DELETE FROM private.exports WHERE tenant=b.tenant;
            DELETE FROM private.policy_changes WHERE tenant=b.tenant AND approved IS NULL;
        END IF;
        UPDATE private.binding SET policy=data,generation=gen_random_uuid(),changed=clock_timestamp(),verifier=NULL,
          expires=least(c.deadline,clock_timestamp()+interval '24 hours'),
          state=CASE WHEN state='active' THEN state ELSE 'pending' END
          WHERE account=target RETURNING * INTO b;
    END IF;
    INSERT INTO private.activation_log(tenant,generation,action) VALUES(b.tenant,b.generation,c.phase);
END $$;
REVOKE ALL ON FUNCTION continuity.refresh_binding(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION continuity.refresh_binding(uuid) TO of_platform_guard;
RESET ROLE;
REVOKE CREATE ON SCHEMA continuity FROM of_guard;
SET LOCAL ROLE of_platform_guard;
CREATE FUNCTION platform.refresh_activation() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE item uuid;
BEGIN
    IF TG_TABLE_NAME='account' THEN PERFORM continuity.refresh_binding(NEW.id);
    ELSIF TG_TABLE_NAME IN ('subscription','provisioned') THEN PERFORM continuity.refresh_binding(NEW.account);
    ELSE
        FOR item IN SELECT account FROM platform.provisioned ORDER BY account LOOP
            PERFORM continuity.refresh_binding(item);
        END LOOP;
    END IF;
    RETURN NULL;
END $$;
CREATE TRIGGER binding AFTER INSERT ON platform.provisioned FOR EACH ROW EXECUTE FUNCTION platform.refresh_activation();
CREATE TRIGGER binding AFTER UPDATE ON platform.subscription FOR EACH ROW EXECUTE FUNCTION platform.refresh_activation();
CREATE TRIGGER binding AFTER UPDATE ON platform.account FOR EACH ROW EXECUTE FUNCTION platform.refresh_activation();
CREATE TRIGGER binding AFTER UPDATE OF blocked ON platform.catalog FOR EACH ROW EXECUTE FUNCTION platform.refresh_activation();
CREATE TRIGGER binding AFTER INSERT OR UPDATE OR DELETE ON platform.flag FOR EACH STATEMENT EXECUTE FUNCTION platform.refresh_activation();
CREATE TRIGGER binding AFTER UPDATE ON platform.recipient FOR EACH ROW EXECUTE FUNCTION platform.refresh_activation();
RESET ROLE;
SET LOCAL ROLE of_guard;
-- No alternate customer bootstrap in this database. Legacy unbound tenants are inaccessible.
REVOKE EXECUTE ON FUNCTION crm.provision(uuid,uuid,text,text,text) FROM of_identity;
CREATE FUNCTION private.eligible(b private.binding) RETURNS boolean LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT b.policy->>'phase' IN ('trial','current','grace') AND (b.policy->>'deadline')::timestamptz>clock_timestamp()
        AND EXISTS(SELECT FROM continuity.contract(b.account) c WHERE to_jsonb(c)=b.policy)
$$;
ALTER TABLE private.invites ADD COLUMN invitation uuid NOT NULL DEFAULT gen_random_uuid();
CREATE FUNCTION private.rotate_invitation() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    NEW.invitation:=gen_random_uuid();
    RETURN NEW;
END $$;
CREATE TRIGGER invitation BEFORE UPDATE ON private.invites FOR EACH ROW EXECUTE FUNCTION private.rotate_invitation();
-- Recheck signed authority inside the same transaction as session creation. Session and
-- employee proofs are tied to the current policy; a prior subscription cannot be replayed.
CREATE FUNCTION crm.exchange_policy(t uuid,s uuid,g uuid,joining boolean,reviewed uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE b private.binding;
BEGIN
    SELECT * INTO b FROM private.binding WHERE tenant=t AND generation=g AND state='active' FOR SHARE;
    IF NOT FOUND OR NOT private.eligible(b) THEN RETURN false; END IF;
    PERFORM FROM private.tenants WHERE id=t AND NOT suspended FOR UPDATE;
    IF NOT FOUND THEN RETURN false; END IF;
    IF joining THEN
        RETURN b.policy->>'phase'<>'grace' AND EXISTS(SELECT FROM private.invites WHERE tenant=t
            AND recipient=s AND invitation=reviewed AND expires>clock_timestamp() FOR UPDATE);
    END IF;
    RETURN EXISTS(SELECT FROM private.members WHERE tenant=t AND subject=s AND active);
END $$;
GRANT EXECUTE ON FUNCTION crm.exchange_policy(uuid,uuid,uuid,boolean,uuid) TO of_identity;

CREATE FUNCTION crm.activation(t uuid,s uuid,nonce uuid,verified timestamptz,op text,challenge bytea,
    expected uuid,request_id uuid,tz text,color text) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE b private.binding; p jsonb;
BEGIN
    IF verified IS NULL OR verified<=clock_timestamp()-interval '2 minutes' OR verified>clock_timestamp()
        OR EXISTS(SELECT FROM private.recovered WHERE subject=s AND cutoff>=verified) THEN RETURN NULL; END IF;
    IF op='team' THEN
        INSERT INTO private.claim_nonce VALUES(nonce) ON CONFLICT DO NOTHING;
        IF NOT FOUND THEN RETURN NULL; END IF;
        RETURN (SELECT jsonb_build_object('state','invited','business',a.policy->>'business',
            'role',i.capability,'expires',i.expires,'invitation',i.invitation) FROM private.invites i JOIN private.binding a USING(tenant)
            WHERE i.tenant=t AND i.recipient=s AND i.expires>clock_timestamp() AND private.eligible(a)
            AND a.state='active' AND a.policy->>'phase'<>'grace');
    END IF;
    SELECT * INTO b FROM private.binding WHERE tenant=t AND owner_id=s FOR UPDATE;
    IF NOT FOUND OR NOT private.eligible(b)
        OR (b.state<>'active' AND b.policy->>'phase'='grace') THEN RETURN NULL; END IF;
    INSERT INTO private.claim_nonce VALUES(nonce) ON CONFLICT DO NOTHING;
    IF NOT FOUND THEN RETURN NULL; END IF;
    IF b.state='active' AND NOT EXISTS(SELECT FROM private.members m JOIN private.tenants w ON m.tenant=w.id
        WHERE m.tenant=t AND m.subject=s AND m.active AND m.capability='workspace_owner' AND NOT w.suspended)
        THEN RETURN NULL; END IF;
    p:=b.policy;
    IF op='remove' THEN
        IF expected IS DISTINCT FROM b.generation OR b.state<>'active' OR
            (SELECT count(*) FROM private.members WHERE tenant=t AND active)<=(p->>'seats')::int THEN RETURN NULL; END IF;
        PERFORM FROM private.tenants WHERE id=t AND NOT suspended FOR UPDATE;
        IF NOT FOUND THEN RETURN NULL; END IF;
        UPDATE private.members SET active=false WHERE tenant=t AND subject=request_id AND active AND capability<>'workspace_owner';
        IF NOT FOUND THEN RETURN NULL; END IF;
        UPDATE private.sessions SET revoked=true WHERE tenant=t;
        UPDATE private.binding SET generation=gen_random_uuid() WHERE tenant=t RETURNING * INTO b;
    ELSIF op='reissue' THEN
        IF b.state<>'pending' OR b.expires>clock_timestamp() THEN RETURN NULL; END IF;
        UPDATE private.binding SET expires=least((policy->>'deadline')::timestamptz,clock_timestamp()+interval '24 hours'),
            verifier=NULL,generation=gen_random_uuid() WHERE tenant=t RETURNING * INTO b;
    ELSIF op='review' THEN
        IF b.state='pending' THEN
            IF b.expires<=clock_timestamp() OR octet_length(challenge)<>32 THEN RETURN NULL; END IF;
            UPDATE private.binding SET verifier=challenge,review_until=clock_timestamp()+interval '10 minutes' WHERE tenant=t;
        END IF;
    ELSIF op='claim' THEN
        IF expected IS DISTINCT FROM b.generation OR request_id IS NULL OR color IS NULL OR tz IS NULL THEN RETURN NULL; END IF;
        IF b.state='pending' THEN
            IF b.expires<=clock_timestamp() OR b.review_until IS NULL OR b.review_until<=clock_timestamp()
               OR challenge IS NULL OR b.verifier IS DISTINCT FROM challenge THEN RETURN NULL; END IF;
            UPDATE private.binding SET state='applying',operation=request_id,zone=tz,accent=color,verifier=NULL
              WHERE tenant=t RETURNING * INTO b;
        ELSIF b.operation IS DISTINCT FROM request_id OR b.zone<>tz OR b.accent<>color THEN RETURN NULL; END IF;
    ELSIF op='apply' THEN
        IF expected IS DISTINCT FROM b.generation OR b.state='pending' OR b.operation IS DISTINCT FROM request_id THEN RETURN NULL; END IF;
        IF b.state='applying' THEN
            IF NOT crm.provision(t,s,p->>'business',b.accent,b.zone) THEN RETURN NULL; END IF;
            UPDATE private.tenants SET plan=p->>'tier',contact_limit=(p->>'contacts')::int WHERE id=t;
            IF NOT EXISTS(SELECT FROM private.members WHERE tenant=t AND subject=s AND active AND capability='workspace_owner')
              THEN RAISE EXCEPTION USING ERRCODE='P4101'; END IF;
            UPDATE private.binding SET state='active' WHERE tenant=t RETURNING * INTO b;
        END IF;
    ELSE RETURN NULL; END IF;
    INSERT INTO private.activation_log(tenant,actor,generation,action,target) VALUES(t,s,b.generation,op,request_id);
    RETURN (p-'recipient'-'subject'-'plan_id') || jsonb_build_object('state',b.state,'generation',b.generation,
        'operation',b.operation,'expires',b.expires,'amend',CASE WHEN b.state='active' AND
          (SELECT count(*) FROM private.members WHERE tenant=t AND active)>(p->>'seats')::int
          THEN (SELECT jsonb_agg(jsonb_build_object('id',subject,'role',capability)) FROM private.members
              WHERE tenant=t AND active AND capability<>'workspace_owner') END);
END $$;
GRANT EXECUTE ON FUNCTION crm.activation(uuid,uuid,uuid,timestamptz,text,bytea,uuid,uuid,text,text) TO of_identity;

-- Enforce membership and live contract together, even on old session cookies.
CREATE FUNCTION private.mode(t uuid) RETURNS text LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT CASE WHEN (SELECT count(*) FROM private.members WHERE tenant=t AND active)>(b.policy->>'seats')::int
        THEN 'seats' ELSE b.policy->>'phase' END FROM private.binding b
        WHERE b.tenant=t AND b.state='active' AND private.eligible(b)
$$;
CREATE OR REPLACE FUNCTION crm.principal() RETURNS TABLE (tenant uuid, subject uuid, capability text, fresh boolean, view_id uuid)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT s.tenant,s.subject,m.capability::text,s.verified_at>clock_timestamp()-interval '5 minutes',s.view_id
    FROM private.sessions s JOIN private.members m USING(tenant,subject,epoch) JOIN private.tenants w ON w.id=s.tenant
    WHERE encode(s.verifier,'hex')=current_setting('omni.session',true) AND NOT s.revoked AND m.active AND NOT w.suspended
      AND s.expires_at>clock_timestamp() AND s.last_used>clock_timestamp()-interval '15 minutes'
      AND private.mode(s.tenant) IN ('trial','current','grace')
$$;
CREATE FUNCTION private.check_session() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE b private.binding;
BEGIN
    SELECT * INTO b FROM private.binding WHERE tenant=NEW.tenant FOR SHARE;
    IF NOT FOUND OR private.mode(NEW.tenant) IS NULL OR private.mode(NEW.tenant)='seats'
        OR EXISTS(SELECT FROM private.recovered WHERE subject=NEW.subject AND cutoff>=NEW.verified_at) THEN
        RAISE EXCEPTION USING ERRCODE='P4101';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER check_session BEFORE INSERT ON private.sessions FOR EACH ROW EXECUTE FUNCTION private.check_session();

-- Serialize seat reservations and invitation acceptance with tenant mutations.
CREATE FUNCTION private.seats() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE cap int;
BEGIN
    IF TG_TABLE_NAME='members' THEN
        IF NOT NEW.active OR NEW.capability='workspace_owner' OR (TG_OP='UPDATE' AND OLD.active) THEN RETURN NULL; END IF;
    END IF;
    PERFORM FROM private.tenants WHERE id=NEW.tenant FOR UPDATE;
    SELECT (policy->>'seats')::int INTO cap FROM private.binding WHERE tenant=NEW.tenant;
    IF cap IS NULL OR coalesce(private.mode(NEW.tenant),'blocked') NOT IN ('trial','current') OR
        (SELECT count(*) FROM private.members WHERE tenant=NEW.tenant AND active)+
        (SELECT count(*) FROM private.invites WHERE tenant=NEW.tenant AND expires>clock_timestamp())>cap
      THEN RAISE EXCEPTION USING ERRCODE='P4101'; END IF;
    RETURN NULL;
END $$;
CREATE TRIGGER seats AFTER INSERT OR UPDATE ON private.invites FOR EACH ROW EXECUTE FUNCTION private.seats();
CREATE TRIGGER seats AFTER INSERT OR UPDATE ON private.members FOR EACH ROW EXECUTE FUNCTION private.seats();

-- Over-limit downgrades never rewrite counters or remove records. Apply the effective
-- ceiling in addition to the original physical cap and independent operator approval.
CREATE FUNCTION private.restrict_growth() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF NOT EXISTS(SELECT FROM private.binding b WHERE b.tenant=NEW.id AND private.eligible(b)
        AND NEW.contact_count<=(b.policy->>'contacts')::int AND b.policy->>'phase'<>'grace') THEN
        RAISE EXCEPTION USING ERRCODE='P4101';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER restrict_growth BEFORE UPDATE OF contact_count ON private.tenants FOR EACH ROW
    WHEN(NEW.contact_count>OLD.contact_count) EXECUTE FUNCTION private.restrict_growth();

ALTER TABLE private.work ADD COLUMN policy_epoch uuid;
CREATE FUNCTION private.stamp_work() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    SELECT generation INTO NEW.policy_epoch FROM private.binding WHERE tenant=NEW.tenant;
    RETURN NEW;
END $$;
CREATE TRIGGER stamp_work BEFORE INSERT ON private.work FOR EACH ROW EXECUTE FUNCTION private.stamp_work();
ALTER FUNCTION private.allowed_work(private.work) RENAME TO member_work;
CREATE FUNCTION private.allowed_work(j private.work) RETURNS boolean LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    PERFORM FROM private.binding WHERE tenant=j.tenant AND generation=j.policy_epoch FOR SHARE;
    RETURN FOUND AND coalesce(private.mode(j.tenant) IN ('trial','current'),false) AND private.member_work(j);
END $$;

CREATE OR REPLACE FUNCTION private.actor() RETURNS TABLE(tenant uuid,subject uuid,capability text,epoch uuid,plan text)
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    PERFORM FROM private.tenants t JOIN crm.principal() p ON p.tenant=t.id WHERE p.fresh FOR UPDATE OF t;
    RETURN QUERY SELECT p.tenant,p.subject,p.capability,m.epoch,
        CASE WHEN b.policy->>'tier'='team' AND t.plan='team' AND private.mode(t.id)<>'grace' THEN 'team' ELSE 'starter' END
        FROM crm.principal() p JOIN private.members m ON (m.tenant,m.subject)=(p.tenant,p.subject)
        JOIN private.tenants t ON t.id=p.tenant JOIN private.binding b ON b.tenant=t.id WHERE p.fresh;
END $$;
CREATE FUNCTION crm.entitlement(writing boolean) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE target uuid;
BEGIN
    SELECT tenant INTO target FROM crm.principal();
    IF writing THEN
        PERFORM FROM private.binding WHERE tenant=target FOR SHARE;
        PERFORM FROM private.tenants WHERE id=target FOR UPDATE;
    END IF;
    RETURN (SELECT jsonb_build_object('phase',private.mode(target),'modules',b.policy->'modules',
        'plan',CASE WHEN t.plan='team' AND b.policy->>'tier'='team' THEN 'team' ELSE 'starter' END,
        'limit',least(t.contact_limit,(b.policy->>'contacts')::int),'seats',b.policy->'seats',
        'occupied',(SELECT count(*) FROM private.members WHERE tenant=target AND active)+
                   (SELECT count(*) FROM private.invites WHERE tenant=target AND expires>clock_timestamp()))
        FROM private.binding b JOIN private.tenants t ON t.id=b.tenant JOIN crm.principal() p ON p.tenant=b.tenant
        WHERE b.tenant=target);
END $$;
GRANT EXECUTE ON FUNCTION crm.entitlement(boolean) TO of_api;

-- Independently authenticated recovery, not a CRM session, resets every local device for this subject.
CREATE FUNCTION crm.recover_identity(s uuid,nonce uuid,verified timestamptz) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    IF verified IS NULL OR verified<=clock_timestamp()-interval '2 minutes' OR verified>clock_timestamp() THEN RETURN false; END IF;
    INSERT INTO private.claim_nonce VALUES(nonce) ON CONFLICT DO NOTHING;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.recovered VALUES(s,clock_timestamp()) ON CONFLICT(subject) DO UPDATE SET cutoff=clock_timestamp()
        WHERE private.recovered.cutoff<verified;
    IF NOT FOUND THEN RETURN false; END IF;
    UPDATE private.binding SET generation=gen_random_uuid(),verifier=NULL,state='pending',operation=NULL
        WHERE owner_id=s AND state<>'active';
    DELETE FROM private.ceremonies WHERE owner_view IN (SELECT view_id FROM private.sessions WHERE subject=s);
    UPDATE private.sessions SET revoked=true WHERE subject=s;
    DELETE FROM private.passkeys WHERE subject=s;
    DELETE FROM private.invites WHERE inviter=s OR recipient=s;
    DELETE FROM private.exports WHERE requester=s;
    INSERT INTO private.activation_log(tenant,actor,generation,action)
        SELECT b.tenant,s,b.generation,'recover' FROM private.members m JOIN private.binding b USING(tenant) WHERE m.subject=s;
    RETURN true;
END $$;
GRANT EXECUTE ON FUNCTION crm.recover_identity(uuid,uuid,timestamptz) TO of_identity;
COMMIT;

-- Package 1: standalone platform authority in the disposable peer-only cluster.
BEGIN;
SET LOCAL lock_timeout='2s';
SET LOCAL statement_timeout='10s';
DO $$ BEGIN
    IF current_setting('listen_addresses')<>'' OR inet_server_addr() IS NOT NULL THEN
        RAISE EXCEPTION 'Private socket only';
    END IF;
END $$;
CREATE ROLE of_platform_guard NOLOGIN NOINHERIT;
CREATE ROLE of_platform_auth LOGIN NOINHERIT CONNECTION LIMIT 2;
CREATE ROLE of_platform_api LOGIN NOINHERIT CONNECTION LIMIT 4;
CREATE SCHEMA platform AUTHORIZATION of_platform_guard;
SET LOCAL ROLE of_platform_guard;
REVOKE ALL ON SCHEMA platform FROM PUBLIC;
ALTER DEFAULT PRIVILEGES REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;

-- No default owner, self-registration, or relationship to workspace identities.
CREATE TABLE platform.principal (
    actor uuid PRIMARY KEY,
    badge text NOT NULL UNIQUE CHECK (badge ~ '^PL-[0-9]{4}$'),
    authority text NOT NULL DEFAULT 'disabled' CHECK (authority IN ('owner','session','personal_history','disabled')),
    until_at timestamptz,
    epoch uuid NOT NULL DEFAULT gen_random_uuid(),
    CHECK ((authority IN ('owner','disabled')) = (until_at IS NULL))
);
CREATE UNIQUE INDEX one_platform_owner ON platform.principal(authority) WHERE authority='owner';
CREATE FUNCTION platform.rotate() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    NEW.epoch := gen_random_uuid();
    RETURN NEW;
END $$;
CREATE TRIGGER invalidate_access BEFORE UPDATE ON platform.principal
    FOR EACH ROW EXECUTE FUNCTION platform.rotate();

CREATE TABLE platform.login (
    verifier bytea PRIMARY KEY CHECK (octet_length(verifier)=32),
    view_id uuid NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    nonce uuid UNIQUE NOT NULL,
    actor uuid NOT NULL REFERENCES platform.principal,
    epoch uuid NOT NULL,
    proof timestamptz NOT NULL,
    method text NOT NULL CHECK (method IN ('passkey','totp')),
    ended boolean NOT NULL DEFAULT false
);
CREATE TABLE platform.audit (
    seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor uuid NOT NULL REFERENCES platform.principal,
    target uuid REFERENCES platform.principal,
    event text NOT NULL,
    reason text,
    previous text,
    grant_end timestamptz,
    outcome text NOT NULL CHECK (outcome IN ('allowed','denied','conflict')),
    recorded timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX platform_actor_history ON platform.audit(actor,seq DESC);
ALTER TABLE platform.principal ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform.principal FORCE ROW LEVEL SECURITY;
ALTER TABLE platform.login ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform.login FORCE ROW LEVEL SECURITY;
ALTER TABLE platform.audit ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform.audit FORCE ROW LEVEL SECURITY;
CREATE POLICY identities ON platform.principal TO of_platform_guard USING (true);
CREATE POLICY sessions ON platform.login TO of_platform_guard USING (true);
CREATE POLICY read_log ON platform.audit FOR SELECT TO of_platform_guard USING (true);
CREATE POLICY append_log ON platform.audit FOR INSERT TO of_platform_guard WITH CHECK (true);

CREATE FUNCTION platform.bind_session(person uuid, version_id uuid, assertion_id uuid, digest bytea,
    verified_at timestamptz, factor text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE
    p platform.principal;
    accepted boolean := false;
BEGIN
    SELECT * INTO p FROM platform.principal WHERE actor=person FOR SHARE;
    IF NOT FOUND THEN RETURN false; END IF;
    IF p.epoch=version_id AND p.authority<>'disabled' AND (p.until_at IS NULL OR p.until_at>clock_timestamp())
       AND verified_at BETWEEN clock_timestamp()-interval '2 minutes' AND clock_timestamp()
       AND factor IN ('passkey','totp') THEN
        INSERT INTO platform.login(verifier,nonce,actor,epoch,proof,method)
            VALUES(digest,assertion_id,person,p.epoch,verified_at,factor) ON CONFLICT DO NOTHING;
        accepted := FOUND;
    END IF;
    INSERT INTO platform.audit(actor,event,outcome) VALUES(person,'sign_in',
        CASE WHEN accepted THEN 'allowed' ELSE 'denied' END);
    RETURN accepted;
END $$;

CREATE FUNCTION platform.command(digest bytea, operation text, recipient uuid, expected uuid,
    permission text, hours integer, purpose text, view_ref uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE
    s platform.login;
    p platform.principal;
    staff platform.principal;
    result jsonb := '{}'::jsonb;
    decision text := 'denied';
    changed uuid;
    activity text := operation;
    deadline timestamptz;
    grant_until timestamptz;
BEGIN
    SELECT * INTO s FROM platform.login WHERE verifier=digest AND NOT ended FOR UPDATE;
    IF NOT FOUND THEN RETURN NULL; END IF;
    SELECT * INTO p FROM platform.principal WHERE actor=s.actor FOR SHARE;
    deadline := least(s.proof+interval '15 minutes',p.until_at);
    IF p.epoch<>s.epoch OR p.authority='disabled' OR deadline<=clock_timestamp() THEN
        UPDATE platform.login SET ended=true WHERE verifier=digest;
        INSERT INTO platform.audit(actor,event,outcome) VALUES(s.actor,'expired','denied');
        RETURN NULL;
    END IF;
    IF operation<>'state' AND s.view_id IS DISTINCT FROM view_ref THEN
        INSERT INTO platform.audit(actor,event,outcome) VALUES(s.actor,'session_changed','denied');
        RETURN NULL;
    END IF;
    IF operation='logout' THEN
        UPDATE platform.login SET ended=true WHERE verifier=digest;
        decision := 'allowed';
    ELSIF operation='state' THEN
        -- No event on refresh. Read only the caller's own security state unless owner.
        result := jsonb_build_object('view',s.view_id,'badge',p.badge,'authority',p.authority,'method',s.method,
            'verified',s.proof,'expires',deadline,'freshUntil',s.proof+interval '5 minutes');
        IF p.authority='owner' THEN
            result := result || jsonb_build_object('staff',coalesce((SELECT jsonb_agg(jsonb_build_object(
                'id',actor,'badge',badge,'permission',authority,'revision',epoch,'until',until_at) ORDER BY badge)
                FROM platform.principal WHERE authority<>'owner'),'[]'::jsonb));
        END IF;
        RETURN result;
    ELSIF operation='history' AND p.authority IN ('owner','personal_history') THEN
        SELECT jsonb_build_object('entries',coalesce(jsonb_agg(log ORDER BY log.seq DESC),'[]'::jsonb)) INTO result
        FROM (SELECT a.seq, who.badge AS actor, t.badge AS target, a.event, a.outcome, a.recorded, a.reason, a.previous, a.grant_end
              FROM platform.audit a JOIN platform.principal who ON who.actor=a.actor
              LEFT JOIN platform.principal t ON t.actor=a.target
              WHERE p.authority='owner' OR (a.actor=p.actor AND a.target IS NULL)
              ORDER BY a.seq DESC LIMIT 100) log;
        decision := 'allowed';
    ELSIF operation='change' AND p.authority='owner' AND recipient<>p.actor
          AND purpose IN ('assignment','review','offboarding')
          AND ((permission IN ('session','personal_history') AND hours IN (1,8,24))
               OR (permission='disabled' AND hours IS NULL)) THEN
        SELECT * INTO staff FROM platform.principal WHERE actor=recipient AND authority<>'owner' FOR UPDATE;
        IF FOUND AND s.proof+interval '5 minutes'>clock_timestamp() THEN
            changed := staff.actor;
            activity := 'set_' || permission;
            IF staff.epoch IS DISTINCT FROM expected THEN
                decision := 'conflict';
            ELSE
                UPDATE platform.principal SET authority=permission,
                    until_at=clock_timestamp()+make_interval(hours=>hours) WHERE actor=recipient RETURNING until_at INTO grant_until;
                decision := 'allowed';
            END IF;
        END IF;
    END IF;
    -- All accepted commands and authenticated refusals commit with their evidence.
    INSERT INTO platform.audit(actor,target,event,reason,outcome,previous,grant_end) VALUES(p.actor,changed,
        CASE WHEN operation IN ('history','logout','change') THEN activity ELSE 'unsupported' END,
        CASE WHEN purpose IN ('assignment','review','offboarding') THEN purpose END,decision,staff.authority,grant_until);
    RETURN result || jsonb_build_object('outcome',decision);
END $$;
GRANT USAGE ON SCHEMA platform TO of_platform_api,of_platform_auth;
GRANT EXECUTE ON FUNCTION platform.bind_session(uuid,uuid,uuid,bytea,timestamptz,text) TO of_platform_auth;
GRANT EXECUTE ON FUNCTION platform.command(bytea,text,uuid,uuid,text,int,text,uuid) TO of_platform_api;
COMMIT;

-- LOCAL ONLY. Fresh isolated database, administrative migration identity, no hosted target.
BEGIN;
SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '10s';
CREATE ROLE of_guard NOLOGIN NOSUPERUSER NOBYPASSRLS;
CREATE ROLE of_api LOGIN NOSUPERUSER NOBYPASSRLS NOINHERIT;
CREATE ROLE of_identity LOGIN NOSUPERUSER NOBYPASSRLS NOINHERIT;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
CREATE SCHEMA private AUTHORIZATION of_guard;
CREATE SCHEMA crm AUTHORIZATION of_guard;
SET LOCAL ROLE of_guard;
ALTER DEFAULT PRIVILEGES REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;

-- Only the isolated provisioner manages membership and suspension. No inheritance by agency.
CREATE TYPE private.member_role AS ENUM ('workspace_owner','admin','supervisor',
    'sales_agent','content_manager','readonly');
CREATE TABLE private.tenants (
    id uuid PRIMARY KEY, suspended boolean NOT NULL DEFAULT false
);
CREATE TABLE private.members (
    tenant uuid REFERENCES private.tenants NOT NULL,
    subject uuid NOT NULL, capability private.member_role NOT NULL,
    active boolean NOT NULL DEFAULT true, epoch uuid NOT NULL DEFAULT gen_random_uuid(),
    PRIMARY KEY (tenant, subject)
);
CREATE TABLE private.sessions (
    verifier bytea PRIMARY KEY CHECK (octet_length(verifier) = 32),
    view_id uuid UNIQUE NOT NULL DEFAULT gen_random_uuid(),
    assertion_id uuid UNIQUE NOT NULL, tenant uuid NOT NULL, subject uuid NOT NULL,
    epoch uuid NOT NULL, verified_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL, last_used timestamptz NOT NULL DEFAULT now(),
    revoked boolean NOT NULL DEFAULT false,
    FOREIGN KEY (tenant, subject) REFERENCES private.members
);
CREATE INDEX session_owner ON private.sessions (tenant, subject);
CREATE TABLE private.events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, tenant uuid NOT NULL,
    subject uuid NOT NULL, happened_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    event text NOT NULL CHECK (event IN ('session.started','session.ended','profile.updated')),
    FOREIGN KEY (tenant, subject) REFERENCES private.members
);
CREATE INDEX event_time ON private.events (tenant, happened_at DESC);

CREATE FUNCTION private.rotate_epoch() RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN
    NEW.epoch := gen_random_uuid();
    RETURN NEW;
END $$;
CREATE TRIGGER change_membership BEFORE UPDATE ON private.members
    FOR EACH ROW EXECUTE FUNCTION private.rotate_epoch();
CREATE FUNCTION private.suspend() RETURNS trigger LANGUAGE plpgsql SET search_path = pg_catalog AS $$
BEGIN
    UPDATE private.members SET epoch = gen_random_uuid() WHERE tenant = NEW.id;
    RETURN NEW;
END $$;
CREATE TRIGGER suspend AFTER UPDATE OF suspended ON private.tenants
    FOR EACH ROW WHEN (NEW.suspended) EXECUTE FUNCTION private.suspend();

-- Only the trusted identity adapter can exchange a verified one-use assertion.
CREATE FUNCTION crm.issue(t uuid, s uuid, j uuid, key_hash bytea, verified timestamptz,
                          expires timestamptz) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
DECLARE revision uuid;
BEGIN
    IF verified < now() - interval '2 minutes' OR verified > now() + interval '5 seconds'
       OR expires <= now() OR expires > now() + interval '1 hour' THEN RETURN false; END IF;
    SELECT m.epoch INTO revision FROM private.members m JOIN private.tenants w ON w.id=m.tenant
        WHERE m.tenant=t AND m.subject=s AND m.active AND NOT w.suspended FOR SHARE OF m,w;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.sessions(verifier, assertion_id, tenant, subject, epoch, verified_at, expires_at)
        VALUES (key_hash,j,t,s,revision,verified,expires) ON CONFLICT DO NOTHING;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.events(tenant,subject,event) VALUES (t,s,'session.started');
    RETURN true;
END $$;

-- Transaction-local verifier is a lookup key, not a caller-supplied tenant or role.
CREATE FUNCTION crm.principal() RETURNS TABLE (tenant uuid, subject uuid, capability text, fresh boolean, view_id uuid)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog AS $$
    SELECT s.tenant,s.subject,m.capability::text,s.verified_at > now() - interval '5 minutes',s.view_id
    FROM private.sessions s JOIN private.members m USING (tenant,subject,epoch)
    JOIN private.tenants w ON w.id=s.tenant
    WHERE encode(s.verifier,'hex')=current_setting('omni.session',true)
      AND NOT s.revoked AND s.expires_at>now() AND s.last_used>now()-interval '15 minutes'
      AND m.active AND NOT w.suspended
$$;
CREATE UNIQUE INDEX session_lookup ON private.sessions (encode(verifier,'hex'));
CREATE FUNCTION crm.touch() RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
BEGIN
    -- Lock current membership for the duration of a profile write.
    PERFORM 1 FROM private.members m JOIN crm.principal() p USING (tenant,subject) FOR SHARE OF m;
    UPDATE private.sessions a SET last_used=now() FROM crm.principal() p
      WHERE a.tenant=p.tenant AND a.subject=p.subject AND NOT a.revoked
        AND encode(a.verifier,'hex')=current_setting('omni.session',true);
    IF NOT FOUND THEN RETURN NULL; END IF;
    RETURN (SELECT view_id FROM crm.principal());
END $$;
CREATE FUNCTION crm.end_session() RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog AS $$
    WITH closed AS (UPDATE private.sessions SET revoked=true WHERE NOT revoked
        AND encode(verifier,'hex')=current_setting('omni.session',true) RETURNING tenant,subject)
    INSERT INTO private.events(tenant,subject,event) SELECT tenant,subject,'session.ended' FROM closed
$$;

CREATE TABLE crm.profile (
    tenant uuid PRIMARY KEY REFERENCES private.tenants,
    name text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 60 AND name !~ '[[:cntrl:]]'),
    accent text NOT NULL CHECK (accent IN ('ocean','grove','iris','slate')),
    zone text NOT NULL CHECK (zone IN ('Asia/Kolkata','UTC','Europe/London','America/New_York')),
    version integer NOT NULL DEFAULT 1 CHECK (version > 0)
);
ALTER TABLE crm.profile ENABLE ROW LEVEL SECURITY;
ALTER TABLE crm.profile FORCE ROW LEVEL SECURITY;
CREATE POLICY visibility ON crm.profile FOR SELECT TO of_api
    USING (tenant = (SELECT p.tenant FROM crm.principal() p));
CREATE POLICY edit ON crm.profile FOR UPDATE TO of_api
    USING (tenant = (SELECT p.tenant FROM crm.principal() p WHERE p.fresh AND p.capability IN ('workspace_owner','admin')))
    WITH CHECK (tenant = (SELECT p.tenant FROM crm.principal() p WHERE p.fresh AND p.capability IN ('workspace_owner','admin')));
CREATE FUNCTION private.log_profile() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $$
BEGIN
    NEW.version := OLD.version + 1;
    INSERT INTO private.events(tenant,subject,event)
        SELECT NEW.tenant,p.subject,'profile.updated' FROM crm.principal() p WHERE p.tenant=NEW.tenant;
    IF NOT FOUND THEN RAISE EXCEPTION 'Access denied'; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER profile_change BEFORE UPDATE ON crm.profile FOR EACH ROW EXECUTE FUNCTION private.log_profile();
CREATE FUNCTION crm.activity() RETURNS TABLE (event text, happened_at timestamptz)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog AS $$
    SELECT e.event,e.happened_at FROM private.events e JOIN crm.principal() p USING (tenant)
      WHERE e.subject=p.subject OR p.capability IN ('workspace_owner','admin')
      ORDER BY e.id DESC LIMIT 20
$$;
-- Internal, non-dispatching reservation gate. No HTTP, identity or API role has access.
CREATE TABLE private.budgets (
    tenant uuid PRIMARY KEY REFERENCES private.tenants,
    currency text NOT NULL CHECK (currency ~ '^[A-Z]{3}$'),
    cap_minor bigint NOT NULL DEFAULT 0 CHECK (cap_minor >= 0),
    settled_minor bigint NOT NULL DEFAULT 0 CHECK (settled_minor >= 0),
    held_minor bigint NOT NULL DEFAULT 0 CHECK (held_minor BETWEEN 0 AND least(cap_minor, settled_minor)),
    UNIQUE (tenant, currency)
);
CREATE TABLE private.holds (
    tenant uuid NOT NULL, operation uuid NOT NULL, currency text NOT NULL,
    amount bigint NOT NULL CHECK (amount > 0), created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant,operation), FOREIGN KEY (tenant,currency) REFERENCES private.budgets(tenant,currency)
);
CREATE FUNCTION private.reserve(t uuid, op uuid, unit text, amount_minor bigint)
RETURNS boolean LANGUAGE plpgsql SET search_path = pg_catalog AS $$
DECLARE b private.budgets%ROWTYPE; prior bigint;
BEGIN
    PERFORM 1 FROM private.tenants WHERE id=t AND NOT suspended FOR SHARE;
    IF NOT FOUND THEN RETURN false; END IF;
    SELECT * INTO b FROM private.budgets WHERE tenant=t AND currency=unit FOR UPDATE;
    IF NOT FOUND OR amount_minor IS NULL OR amount_minor <= 0 THEN RETURN false; END IF;
    SELECT amount INTO prior FROM private.holds WHERE tenant=t AND operation=op;
    IF FOUND THEN RETURN prior=amount_minor; END IF;
    IF amount_minor > least(b.cap_minor,b.settled_minor) - b.held_minor THEN RETURN false; END IF;
    INSERT INTO private.holds(tenant,operation,currency,amount) VALUES(t,op,unit,amount_minor);
    UPDATE private.budgets SET held_minor=held_minor+amount_minor WHERE tenant=t;
    RETURN true;
END $$;
GRANT USAGE ON SCHEMA crm TO of_api,of_identity;
GRANT EXECUTE ON FUNCTION crm.issue(uuid,uuid,uuid,bytea,timestamptz,timestamptz) TO of_identity;
GRANT EXECUTE ON FUNCTION crm.touch(), crm.principal(), crm.end_session(), crm.activity() TO of_api;
GRANT SELECT, UPDATE(name,accent,zone) ON crm.profile TO of_api;
COMMIT;

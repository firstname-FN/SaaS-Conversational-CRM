-- Only the socket-bound 007 rehearsal. Never include in managed assembly.
BEGIN;
SET LOCAL lock_timeout='2s';
SET LOCAL statement_timeout='10s';
DO $$ BEGIN
    IF current_setting('listen_addresses')<>'' OR inet_server_addr() IS NOT NULL THEN
        RAISE EXCEPTION 'Private socket only';
    END IF;
END $$;
SET LOCAL ROLE of_guard;
ALTER TABLE private.case_staff ADD COLUMN platform_owner boolean NOT NULL DEFAULT false;
CREATE TRIGGER platform_designation BEFORE UPDATE OF platform_owner ON private.case_staff
    FOR EACH ROW WHEN (OLD.platform_owner IS DISTINCT FROM NEW.platform_owner) EXECUTE FUNCTION private.rotate_epoch();
CREATE TRIGGER platform_removal AFTER UPDATE OF platform_owner ON private.case_staff
    FOR EACH ROW WHEN (OLD.platform_owner AND NOT NEW.platform_owner) EXECUTE FUNCTION private.revoke_cases();
CREATE UNIQUE INDEX sole_diagnostic_operator ON private.case_staff(platform_owner) WHERE platform_owner AND enabled;
CREATE TABLE private.owner_ticket (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(), tenant uuid NOT NULL, raised_by uuid NOT NULL,
    owner_epoch uuid NOT NULL, opened timestamptz NOT NULL DEFAULT clock_timestamp(), closed timestamptz,
    FOREIGN KEY(tenant,raised_by) REFERENCES private.members
);
ALTER TABLE private.owner_ticket ENABLE ROW LEVEL SECURITY;
ALTER TABLE private.owner_ticket FORCE ROW LEVEL SECURITY;
CREATE POLICY ticket_read ON private.owner_ticket FOR SELECT TO of_guard USING(true);
CREATE POLICY ticket_open ON private.owner_ticket FOR INSERT TO of_guard WITH CHECK(EXISTS(
    SELECT FROM crm.principal() p WHERE p.fresh AND p.tenant=owner_ticket.tenant AND p.subject=raised_by
        AND p.capability='workspace_owner'));
CREATE POLICY ticket_close ON private.owner_ticket FOR UPDATE TO of_guard USING(closed IS NULL) WITH CHECK(closed IS NOT NULL);
-- No supplied tenant, staff ID, free text, customer payload, or selectable diagnostic scope.
CREATE FUNCTION crm.raise_queue_ticket() RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; item uuid;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability='workspace_owner';
    IF NOT FOUND OR EXISTS(SELECT FROM private.owner_ticket WHERE tenant=p.tenant AND closed IS NULL
        AND opened>clock_timestamp()-interval '1 hour') THEN RETURN NULL; END IF;
    INSERT INTO private.owner_ticket(tenant,raised_by,owner_epoch) VALUES(p.tenant,p.subject,p.epoch) RETURNING id INTO item;
    RETURN item;
END $$;
CREATE FUNCTION crm.close_queue_ticket(item uuid) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability='workspace_owner';
    IF NOT FOUND THEN RETURN false; END IF;
    UPDATE private.owner_ticket SET closed=clock_timestamp() WHERE tenant=p.tenant AND id=item AND closed IS NULL;
    RETURN FOUND;
END $$;
-- The ticket ID must be the unique case ID. Check both the original owner membership
-- and platform designation on admission and on every action, including reads.
CREATE FUNCTION private.ticket_live(item uuid) RETURNS boolean LANGUAGE sql VOLATILE SET search_path=pg_catalog AS $$
    SELECT EXISTS(SELECT FROM private.owner_ticket t JOIN private.case_file c ON c.id=t.id AND c.tenant=t.tenant
        JOIN private.members m ON m.tenant=t.tenant AND m.subject=t.raised_by AND m.epoch=t.owner_epoch
        JOIN private.case_staff s ON s.actor=c.requester AND s.platform_owner AND s.enabled
        WHERE t.id=item AND t.closed IS NULL AND t.opened>clock_timestamp()-interval '1 hour'
          AND m.active AND m.capability='workspace_owner' AND s.actor<>m.subject)
$$;
ALTER FUNCTION casework.bind_case(uuid,uuid,uuid,uuid,bytea,timestamptz) RENAME TO bind_internal;
ALTER FUNCTION casework.act(bytea,uuid,int,text) RENAME TO act_internal;
REVOKE ALL ON FUNCTION casework.bind_internal(uuid,uuid,uuid,uuid,bytea,timestamptz) FROM PUBLIC,of_case_auth;
REVOKE ALL ON FUNCTION casework.act_internal(bytea,uuid,int,text) FROM PUBLIC,of_case_api;
CREATE FUNCTION casework.bind_case(t uuid,item uuid,person uuid,assertion uuid,digest bytea,verified timestamptz)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    IF NOT private.ticket_live(item) THEN RETURN false; END IF;
    RETURN casework.bind_internal(t,item,person,assertion,digest,verified);
END $$;
CREATE FUNCTION casework.act(digest bytea,expected_view uuid,expected_revision int,command text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE item uuid; result jsonb;
BEGIN
    SELECT c.id INTO item FROM private.case_session s JOIN private.case_file c ON s.ticket=c.id
        WHERE s.verifier=digest FOR UPDATE OF c;
    IF NOT FOUND OR NOT private.ticket_live(item) THEN RETURN NULL; END IF;
    result:=casework.act_internal(digest,expected_view,expected_revision,command);
    IF NOT private.ticket_live(item) THEN RETURN NULL; END IF;
    RETURN result;
END $$;
REVOKE ALL ON FUNCTION crm.raise_queue_ticket(),crm.close_queue_ticket(uuid),private.ticket_live(uuid),
    casework.bind_case(uuid,uuid,uuid,uuid,bytea,timestamptz),casework.act(bytea,uuid,int,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION crm.raise_queue_ticket(),crm.close_queue_ticket(uuid) TO of_api;
GRANT EXECUTE ON FUNCTION casework.bind_case(uuid,uuid,uuid,uuid,bytea,timestamptz) TO of_case_auth;
GRANT EXECUTE ON FUNCTION casework.act(bytea,uuid,int,text) TO of_case_api;
COMMIT;

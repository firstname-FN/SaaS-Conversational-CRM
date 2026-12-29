-- Disposable rehearsal. Keep tenant-bound event references, not deleted key metadata.
BEGIN;
SET LOCAL lock_timeout='2s';
SET LOCAL statement_timeout='10s';
SET LOCAL ROLE of_guard;
CREATE TABLE private.client_refs (
    tenant uuid REFERENCES private.tenants, id uuid, PRIMARY KEY(tenant,id)
);
-- Backfill inside the migration transaction only, with no grants to runtime roles.
LOCK TABLE private.clients IN ACCESS EXCLUSIVE MODE;
CREATE POLICY migrate_refs ON private.clients FOR SELECT TO of_guard USING(true);
INSERT INTO private.client_refs SELECT tenant,id FROM private.clients;
DROP POLICY migrate_refs ON private.clients;
ALTER TABLE private.client_refs ENABLE ROW LEVEL SECURITY;
ALTER TABLE private.client_refs FORCE ROW LEVEL SECURITY;
CREATE POLICY issue_ref ON private.client_refs FOR INSERT TO of_guard WITH CHECK(EXISTS(
    SELECT FROM crm.principal() p WHERE p.tenant=client_refs.tenant AND p.fresh AND p.capability='workspace_owner'));
CREATE FUNCTION private.reserve_client_ref() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    INSERT INTO private.client_refs VALUES(NEW.tenant,NEW.id);
    RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION private.reserve_client_ref() FROM PUBLIC;
CREATE TRIGGER reserve_client_ref BEFORE INSERT ON private.clients FOR EACH ROW EXECUTE FUNCTION private.reserve_client_ref();
ALTER TABLE private.clients ADD FOREIGN KEY(tenant,id) REFERENCES private.client_refs;
ALTER TABLE private.console_log
    DROP CONSTRAINT console_log_tenant_client_fkey,
    ADD FOREIGN KEY(tenant,client) REFERENCES private.client_refs,
    DROP CONSTRAINT console_log_outcome_check,
    ADD CHECK(outcome IN ('branding','requested','approved','paused','revoked','simulated receipt',
                          'simulated rejection','scope allowed','scope denied','deleted'));
CREATE INDEX console_recent ON private.console_log(tenant,sequence_no DESC);
CREATE POLICY remove_revoked_key ON private.clients FOR DELETE TO of_guard USING(
    kind='key' AND state='revoked' AND EXISTS(SELECT FROM crm.principal() p
        WHERE p.tenant=clients.tenant AND p.fresh AND p.capability='workspace_owner'));
CREATE FUNCTION crm.delete_key(item uuid, expected int) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability='workspace_owner';
    IF NOT FOUND THEN RETURN false; END IF;
    DELETE FROM private.clients WHERE tenant=p.tenant AND id=item AND revision=expected
        AND kind='key' AND state='revoked';
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.console_log(tenant,actor,client,outcome) VALUES(p.tenant,p.subject,item,'deleted');
    RETURN true;
END $$;
REVOKE ALL ON FUNCTION crm.delete_key(uuid,int) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION crm.delete_key(uuid,int) TO of_api;
COMMIT;

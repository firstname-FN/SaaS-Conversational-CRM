-- Step V: report only on simulations observed from enrollment, never infer past states.
BEGIN;
SET LOCAL lock_timeout='2s';
SET LOCAL statement_timeout='10s';
DO $$ BEGIN
    IF current_setting('listen_addresses')<>'' OR inet_server_addr() IS NOT NULL THEN
        RAISE EXCEPTION 'Private socket only';
    END IF;
END $$;
SET LOCAL ROLE of_platform_guard;
LOCK TABLE platform.subscription IN SHARE ROW EXCLUSIVE MODE;
DO $$ BEGIN
    IF EXISTS(SELECT FROM platform.subscription) THEN RAISE EXCEPTION 'Fresh local fixture required'; END IF;
END $$;
CREATE TABLE platform.phase_log (
    seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    account uuid NOT NULL REFERENCES platform.subscription,
    day date NOT NULL, phase text NOT NULL, paid boolean NOT NULL
);
ALTER TABLE platform.phase_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE platform.phase_log FORCE ROW LEVEL SECURITY;
CREATE POLICY observe ON platform.phase_log FOR SELECT TO of_platform_guard USING(true);
CREATE POLICY append ON platform.phase_log FOR INSERT TO of_platform_guard WITH CHECK(true);
CREATE INDEX phase_order ON platform.phase_log(account,seq);
CREATE FUNCTION platform.observe_phase() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF TG_OP='INSERT' OR OLD.phase IS DISTINCT FROM NEW.phase THEN
        INSERT INTO platform.phase_log(account,day,phase,paid)
        VALUES(NEW.account,NEW.today,NEW.phase,NEW.phase='current' AND EXISTS(
            SELECT FROM platform.invoice i JOIN platform.journal j ON j.invoice_id=i.id AND j.account=i.account
            WHERE i.account=NEW.account AND i.cycle=NEW.cycle AND j.kind='payment'));
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER phase_transition AFTER INSERT OR UPDATE OF phase ON platform.subscription
FOR EACH ROW EXECUTE FUNCTION platform.observe_phase();

-- One statement snapshot. No CRM joins, owner references, coupon definitions or payment identifiers.
CREATE FUNCTION platform.report(digest bytea, view_ref uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE s platform.login; p platform.principal; occupied boolean; result jsonb;
BEGIN
    occupied := platform.busy(digest);
    SELECT * INTO s FROM platform.login WHERE verifier=digest AND NOT ended FOR UPDATE;
    IF NOT FOUND THEN RETURN NULL; END IF;
    SELECT * INTO STRICT p FROM platform.principal WHERE actor=s.actor FOR SHARE;
    IF p.epoch<>s.epoch OR s.view_id IS DISTINCT FROM view_ref OR s.proof+interval '15 minutes'<=clock_timestamp()
        THEN RETURN NULL; END IF;
    IF occupied OR p.authority<>'owner' THEN
        INSERT INTO platform.audit(actor,event,outcome) VALUES(s.actor,'report','denied');
        RETURN jsonb_build_object('outcome','denied');
    END IF;
    SELECT jsonb_build_object('generated',statement_timestamp(),'rows',ARRAY(
        SELECT jsonb_build_object('name',a.name,'plan',v.name,'version',v.version,'cadence',a.cadence,
            'status',a.status,'phase',b.phase,'today',b.today,'cycle',b.cycle,
            'coupon',EXISTS(SELECT FROM platform.coupon c WHERE c.account_id=a.id AND NOT c.revoked),
            'tickets',(SELECT count(*) FROM platform.support_case c WHERE c.account=a.id AND c.incident_ref IS NULL
                AND c.closed IS NULL AND c.deadline>statement_timestamp()),
            'events',ARRAY(SELECT jsonb_build_array(l.day,l.phase,l.paid) FROM platform.phase_log l
                WHERE l.account=a.id ORDER BY l.seq),
            'invoices',ARRAY(SELECT platform.balance(i) || jsonb_build_object('cycle',i.cycle,'issued',i.issued,
                'total',i.total,'tax',i.tax,'usage',i.usage_fee,'fee',i.fee,'discount',i.discount,
                'meters',ARRAY(SELECT jsonb_build_array(m.category,m.rate_version,sum(m.units),sum(m.units*m.rate))
                    FROM platform.meter m WHERE m.account=a.id AND m.cycle=i.cycle GROUP BY m.category,m.rate_version))
                FROM platform.invoice i WHERE i.account=a.id ORDER BY i.cycle))
        FROM platform.subscription b JOIN platform.account a ON a.id=b.account
        JOIN platform.plan v ON v.id=a.plan_id ORDER BY a.name,a.id)) INTO result;
    INSERT INTO platform.audit(actor,event,outcome) VALUES(s.actor,'report','allowed');
    RETURN result;
END $$;
REVOKE ALL ON FUNCTION platform.report(bytea,uuid),platform.observe_phase() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION platform.report(bytea,uuid) TO of_platform_api;
COMMIT;

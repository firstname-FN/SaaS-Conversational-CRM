-- Step W: join the disposable support and billing policies without granting CRM access.
BEGIN;
SET LOCAL lock_timeout='2s';
SET LOCAL statement_timeout='10s';
DO $$ BEGIN
    IF current_setting('listen_addresses')<>'' OR inet_server_addr() IS NOT NULL THEN
        RAISE EXCEPTION 'Private socket only';
    END IF;
END $$;
SET LOCAL ROLE of_platform_guard;

-- Preserve catalog-only rehearsals. A subscription never confers membership or ticket authority.
CREATE FUNCTION platform.support_eligible(target uuid) RETURNS boolean
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT EXISTS(SELECT FROM platform.account a LEFT JOIN platform.subscription s ON s.account=a.id
        WHERE a.id=target AND a.status='active' AND (s.account IS NULL OR s.phase IN ('trial','current','grace')))
$$;
CREATE FUNCTION platform.end_ineligible_support() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF NEW.phase NOT IN ('trial','current','grace') THEN
        PERFORM platform.close_support(id,'System','subscription access ended') FROM platform.support_case
            WHERE account=NEW.account AND closed IS NULL;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER end_ineligible_support AFTER INSERT OR UPDATE OF phase ON platform.subscription
    FOR EACH ROW EXECUTE FUNCTION platform.end_ineligible_support();

-- Use the existing membership resolver and account lock. Preserve history and acknowledgment
-- even when ticket creation is no longer permitted. The original entry point becomes private.
ALTER FUNCTION continuity.owner_support(text,uuid,text,text) RENAME TO owner_support_internal;
REVOKE EXECUTE ON FUNCTION continuity.owner_support_internal(text,uuid,text,text) FROM of_api;
CREATE FUNCTION continuity.owner_support(op text,item_id uuid,selected text,scope_name text) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE result jsonb; target uuid;
BEGIN
    SELECT a.id INTO target FROM continuity.owner_identity() p
        JOIN platform.support_link l ON l.tenant=p.tenant AND l.owner_subject=p.subject
        JOIN platform.account a ON a.id=l.account AND a.owner_id=l.recipient FOR UPDATE OF a;
    IF NOT FOUND THEN RETURN NULL; END IF;
    IF NOT platform.support_eligible(target) THEN
        IF op='open' THEN RETURN NULL; END IF;
        result := continuity.owner_support_internal(op,item_id,selected,scope_name);
        RETURN result || jsonb_build_object('members','[]'::jsonb,'paused',true);
    END IF;
    RETURN continuity.owner_support_internal(op,item_id,selected,scope_name);
END $$;
REVOKE ALL ON FUNCTION continuity.owner_support(text,uuid,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION continuity.owner_support(text,uuid,text,text) TO of_api;

-- Do not strand money in a permanently archived account or certify unsettled recovery.
CREATE FUNCTION platform.reconciled(target uuid) RETURNS boolean LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT NOT EXISTS(SELECT FROM platform.instruction x LEFT JOIN platform.receipt r USING(id)
        WHERE x.account=target AND r.id IS NULL)
    AND NOT EXISTS(SELECT FROM platform.invoice i CROSS JOIN LATERAL platform.balance(i) b(value)
        WHERE i.account=target AND ((b.value->>'held')::bigint<>0 OR (b.value->>'due')::bigint<>0
            OR (b.value->>'unsettled')::bigint<>0))
$$;
CREATE FUNCTION platform.archive_check() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF NEW.status='archived' AND NOT platform.reconciled(NEW.id) THEN RAISE no_data_found; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER archive_check BEFORE UPDATE OF status ON platform.account
    FOR EACH ROW EXECUTE FUNCTION platform.archive_check();

-- Pending deliveries and disputes are already blocked in 016. A delivered but
-- mismatched payout remains unresolved until the corresponding correction posts.
CREATE FUNCTION platform.coupon_reconciliation() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF EXISTS(SELECT FROM platform.invoice i JOIN platform.instruction x ON x.invoice_id=i.id
        JOIN platform.receipt r ON r.id=x.id WHERE i.account=OLD.account_id AND i.coupon_ref=OLD.id
        AND NOT r.matched AND NOT EXISTS(SELECT FROM platform.instruction y JOIN platform.receipt q USING(id)
            WHERE y.invoice_id=i.id AND y.kind='payout' AND q.matched AND q.recorded>r.recorded))
        THEN RAISE no_data_found; END IF;
    RETURN OLD;
END $$;
CREATE TRIGGER coupon_reconciliation BEFORE DELETE ON platform.coupon
    FOR EACH ROW EXECUTE FUNCTION platform.coupon_reconciliation();

-- The protected insert paths in 015 already hold the catalog share lock and check
-- ownership, case, hold, integrity, plan and coupons. Bind the append-only billing
-- history too. Store no financial data in the member image. Older copies fail closed.
ALTER TABLE platform.support_copy ADD COLUMN billing_revision bytea;
CREATE FUNCTION platform.billing_revision(target uuid) RETURNS bytea LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT sha256(convert_to(jsonb_build_array(
        (SELECT to_jsonb(s) FROM platform.subscription s WHERE s.account=target),
        ARRAY(SELECT id FROM platform.invoice WHERE account=target ORDER BY id),
        ARRAY(SELECT id FROM platform.meter WHERE account=target ORDER BY id),
        ARRAY(SELECT id FROM platform.journal WHERE account=target ORDER BY id),
        ARRAY(SELECT id FROM platform.instruction WHERE account=target ORDER BY id)
    )::text,'UTF8'))
$$;
CREATE FUNCTION platform.check_recovery() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE target uuid; prior bytea;
BEGIN
    IF TG_TABLE_NAME='support_copy' THEN
        SELECT account INTO STRICT target FROM platform.support_case WHERE id=NEW.item;
        NEW.billing_revision := platform.billing_revision(target);
    ELSE
        SELECT c.account,b.billing_revision INTO STRICT target,prior FROM platform.support_copy b
            JOIN platform.support_case c ON c.id=b.item WHERE b.id=NEW.snapshot;
        IF prior IS DISTINCT FROM platform.billing_revision(target) THEN RETURN NULL; END IF;
    END IF;
    IF NOT platform.support_eligible(target) OR NOT platform.reconciled(target) THEN RETURN NULL; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER seal_billing BEFORE INSERT ON platform.support_copy FOR EACH ROW EXECUTE FUNCTION platform.check_recovery();
CREATE TRIGGER verify_billing BEFORE INSERT ON platform.quarantine FOR EACH ROW EXECUTE FUNCTION platform.check_recovery();

-- The checked dispatcher takes login, principal, account and case locks before
-- the lease insert. Cancel outstanding quotes on every entry to private mode.
CREATE FUNCTION platform.check_private_entry() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE target uuid;
BEGIN
    SELECT account INTO STRICT target FROM platform.support_case WHERE id=NEW.item;
    IF NOT platform.support_eligible(target) OR (NEW.mode='recovery' AND NOT platform.reconciled(target))
        THEN RAISE SQLSTATE 'PW001'; END IF;
    IF NEW.requested_copy IS NOT NULL AND NOT EXISTS(SELECT FROM platform.support_copy b
        WHERE b.id=NEW.requested_copy AND b.item=NEW.item AND b.billing_revision=platform.billing_revision(target))
        THEN RAISE SQLSTATE 'PW001'; END IF;
    DELETE FROM platform.review WHERE view_id=NEW.view_id;
    RETURN NEW;
END $$;
CREATE TRIGGER check_private_entry BEFORE INSERT ON platform.support_lease
    FOR EACH ROW EXECUTE FUNCTION platform.check_private_entry();
CREATE FUNCTION platform.check_case_entry() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF NOT platform.support_eligible(NEW.account) THEN RAISE SQLSTATE 'PW001'; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER check_case_entry BEFORE INSERT ON platform.support_case
    FOR EACH ROW EXECUTE FUNCTION platform.check_case_entry();

CREATE OR REPLACE FUNCTION platform.support(digest bytea,view_ref uuid,op text,account_id uuid,item_id uuid,
    lease_id uuid,choice text,incident_code text,member_alias text,copy_id uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE result jsonb;
BEGIN
    BEGIN
        result := platform.support_internal(digest,view_ref,op,account_id,item_id,lease_id,choice,incident_code,member_alias,copy_id);
    EXCEPTION WHEN SQLSTATE 'PW001' THEN
        result := jsonb_build_object('outcome','denied');
    END;
    IF result->>'outcome'='denied' THEN
        INSERT INTO platform.audit(actor,event,outcome) SELECT actor,'support_refused','denied'
            FROM platform.login WHERE verifier=digest AND view_id=view_ref AND NOT ended;
    ELSIF op='queue' AND result ? 'accounts' THEN
        result := result || jsonb_build_object('accounts',ARRAY(SELECT x FROM jsonb_array_elements(result->'accounts') x
            WHERE platform.support_eligible((x->>'id')::uuid)),
            'cases',ARRAY(SELECT CASE WHEN x->>'purpose' IN ('restore','recovery') AND x->>'closed' IS NULL
                THEN x || jsonb_build_object('reconciled',platform.reconciled((x->>'account')::uuid),
                    'billing_changed',EXISTS(SELECT FROM platform.support_copy b WHERE b.id=(x->>'copy')::uuid
                        AND b.billing_revision IS DISTINCT FROM platform.billing_revision((x->>'account')::uuid)))
                ELSE x END
                FROM jsonb_array_elements(result->'cases') x));
    END IF;
    RETURN result;
END $$;
COMMIT;

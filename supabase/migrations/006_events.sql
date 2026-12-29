-- Synthetic local projection only. No URL, message body, credential or payment.
BEGIN;
SET LOCAL lock_timeout='2s';
SET LOCAL statement_timeout='10s';
CREATE ROLE of_worker LOGIN NOINHERIT CONNECTION LIMIT 2;
SET LOCAL ROLE of_guard;
ALTER TABLE private.tenants ADD COLUMN last_claim timestamptz;
ALTER TABLE private.events ADD UNIQUE(tenant,id);
-- One immutable source occurrence, at most one row per lane. The inbox row is
-- both the durable receipt and the pending unit of work; never delete it on ack.
CREATE TABLE private.work (
    tenant uuid NOT NULL, ticket uuid NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    source bigint NOT NULL, lane text NOT NULL CHECK(lane IN ('outbox.v1','inbox.v1')),
    entity uuid NOT NULL, contact uuid NOT NULL, actor uuid NOT NULL, epoch uuid NOT NULL,
    assignee uuid NOT NULL, assignment_epoch uuid NOT NULL,
    state text NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','leased','done','dead','cancelled')),
    created timestamptz NOT NULL DEFAULT clock_timestamp(), due timestamptz NOT NULL DEFAULT clock_timestamp(),
    deadline timestamptz NOT NULL, lease uuid, attempts int NOT NULL DEFAULT 0 CHECK(attempts BETWEEN 0 AND 3),
    revision int NOT NULL DEFAULT 1, result text NOT NULL DEFAULT 'queued',
    requested name, requester_oid oid, review_until timestamptz, replayed boolean NOT NULL DEFAULT false,
    PRIMARY KEY(tenant,source,lane), UNIQUE(tenant,ticket),
    FOREIGN KEY(tenant,source) REFERENCES private.events(tenant,id),
    FOREIGN KEY(tenant,entity) REFERENCES private.enquiries(tenant,id),
    FOREIGN KEY(tenant,contact) REFERENCES private.contacts(tenant,record_id),
    FOREIGN KEY(tenant,actor) REFERENCES private.members(tenant,subject),
    CHECK((state='leased')=(lease IS NOT NULL)), CHECK((requested IS NULL)=(review_until IS NULL)),
    CHECK((requested IS NULL)=(requester_oid IS NULL)),
    CHECK(requested IS NULL OR (state='dead' AND NOT replayed))
);
CREATE INDEX work_due ON private.work(tenant,due,ticket) WHERE state IN ('pending','leased');
CREATE INDEX work_contact ON private.work(tenant,contact) WHERE state NOT IN ('done','cancelled');
CREATE INDEX work_entity ON private.work(tenant,entity) WHERE state NOT IN ('done','cancelled');
CREATE TABLE private.work_log (
    tenant uuid NOT NULL,ticket uuid NOT NULL,revision int NOT NULL,result text NOT NULL,
    recorded timestamptz NOT NULL DEFAULT clock_timestamp(),principal name NOT NULL DEFAULT session_user,
    PRIMARY KEY(tenant,ticket,revision), FOREIGN KEY(tenant,ticket) REFERENCES private.work(tenant,ticket)
);
-- Append-only facts. A later arrival of a lower rank never rolls a stage back.
CREATE TABLE private.stage_facts (
    tenant uuid NOT NULL, source bigint NOT NULL, entity uuid NOT NULL, rank int NOT NULL CHECK(rank BETWEEN 1 AND 3),
    recorded timestamptz NOT NULL DEFAULT clock_timestamp(), PRIMARY KEY(tenant,source),
    FOREIGN KEY(tenant,entity) REFERENCES private.enquiries(tenant,id),
    FOREIGN KEY(tenant,source) REFERENCES private.events(tenant,id), UNIQUE(tenant,entity,rank)
);
-- Application-triggered changes require the live tenant. Worker/operator paths
-- are closed definer routines; neither login has private schema usage.
CREATE FUNCTION private.work_access(t uuid) RETURNS boolean LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT session_user='of_worker' OR pg_has_role(session_user,'of_operator','USAGE')
        OR EXISTS(SELECT FROM crm.principal() p WHERE p.tenant=t AND p.fresh)
$$;
ALTER TABLE private.work ENABLE ROW LEVEL SECURITY;
ALTER TABLE private.work FORCE ROW LEVEL SECURITY;
CREATE POLICY work_read ON private.work FOR SELECT TO of_guard USING(private.work_access(tenant));
CREATE POLICY work_create ON private.work FOR INSERT TO of_guard WITH CHECK(private.work_access(tenant) AND state='pending');
CREATE POLICY work_transition ON private.work FOR UPDATE TO of_guard USING(private.work_access(tenant))
    WITH CHECK(private.work_access(tenant));
ALTER TABLE private.work_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE private.work_log FORCE ROW LEVEL SECURITY;
CREATE POLICY work_append ON private.work_log FOR INSERT TO of_guard WITH CHECK(private.work_access(tenant));
CREATE POLICY work_history ON private.work_log FOR SELECT TO of_guard USING(pg_has_role(session_user,'of_operator','USAGE'));
ALTER TABLE private.stage_facts ENABLE ROW LEVEL SECURITY;
ALTER TABLE private.stage_facts FORCE ROW LEVEL SECURITY;
CREATE POLICY facts_read ON private.stage_facts FOR SELECT TO of_guard USING(private.work_access(tenant));
CREATE POLICY facts_append ON private.stage_facts FOR INSERT TO of_guard WITH CHECK(session_user='of_worker');
CREATE FUNCTION private.work_audit() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    INSERT INTO private.work_log(tenant,ticket,revision,result) VALUES(NEW.tenant,NEW.ticket,NEW.revision,
        CASE WHEN NEW.requested IS NOT NULL THEN 'review requested' ELSE NEW.result END);
    RETURN NEW;
END $$;
CREATE TRIGGER work_audit AFTER INSERT OR UPDATE ON private.work FOR EACH ROW EXECUTE FUNCTION private.work_audit();
CREATE FUNCTION private.enqueue_stage() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    INSERT INTO private.work(tenant,source,lane,entity,contact,actor,epoch,assignee,assignment_epoch,deadline)
      SELECT NEW.tenant,NEW.id,'outbox.v1',e.id,c.record_id,p.subject,m.epoch,e.assigned,e.assigned_epoch,clock_timestamp()+interval '24 hours'
      FROM crm.principal() p JOIN private.members m USING(tenant,subject)
      JOIN private.enquiries e ON e.tenant=p.tenant AND e.id=NEW.target
      JOIN private.contacts c ON c.tenant=e.tenant AND c.reference=e.reference
      WHERE p.tenant=NEW.tenant AND p.subject=NEW.subject AND p.fresh AND c.lifecycle='active'
        AND (p.capability IN ('workspace_owner','admin') OR
          (p.capability='sales_agent' AND e.assigned=p.subject AND e.assigned_epoch=m.epoch));
    IF NOT FOUND THEN RAISE EXCEPTION 'Stage not admitted'; END IF;
    -- Preserve the business receipt without admitting a new projection after opt-out.
    UPDATE private.work w SET state='cancelled',result='withdrawn',revision=w.revision+1
      FROM private.contacts c WHERE w.tenant=NEW.tenant AND w.source=NEW.id
        AND c.tenant=w.tenant AND c.record_id=w.contact AND c.consent='withdrawn';
    RETURN NEW;
END $$;
CREATE TRIGGER enqueue_stage AFTER INSERT ON private.events FOR EACH ROW
    WHEN(NEW.event IN ('enquiry.created','enquiry.qualified','enquiry.closed')) EXECUTE FUNCTION private.enqueue_stage();

-- CRM mutations already hold the tenant lock. Fence both lanes, including live
-- leases and review proposals, before the new assignment/privacy state commits.
CREATE FUNCTION private.cancel_work() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE t uuid; item uuid; person uuid;
BEGIN
    IF TG_TABLE_NAME='tenants' THEN t:=NEW.id;
    ELSIF TG_TABLE_NAME='contacts' THEN t:=NEW.tenant; person:=NEW.record_id;
    ELSE t:=NEW.tenant; item:=NEW.id; END IF;
    UPDATE private.work SET state='cancelled',result='scope changed',lease=NULL,revision=revision+1,
        requested=NULL,requester_oid=NULL,review_until=NULL WHERE tenant=t AND (item IS NULL OR entity=item)
        AND (person IS NULL OR contact=person) AND state NOT IN ('done','cancelled');
    RETURN NEW;
END $$;
CREATE TRIGGER stop_suspended AFTER UPDATE OF suspended ON private.tenants FOR EACH ROW
    WHEN(NEW.suspended) EXECUTE FUNCTION private.cancel_work();
CREATE TRIGGER stop_restricted AFTER UPDATE OF lifecycle,consent ON private.contacts FOR EACH ROW
    WHEN(NEW.lifecycle<>'active' OR (NEW.consent='withdrawn' AND OLD.consent<>'withdrawn')) EXECUTE FUNCTION private.cancel_work();
CREATE TRIGGER stop_reassigned AFTER UPDATE OF assigned,assigned_epoch ON private.enquiries FOR EACH ROW
    WHEN(OLD.assigned IS DISTINCT FROM NEW.assigned OR OLD.assigned_epoch IS DISTINCT FROM NEW.assigned_epoch)
    EXECUTE FUNCTION private.cancel_work();

CREATE FUNCTION private.allowed_work(j private.work) RETURNS boolean LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    PERFORM FROM private.members m JOIN private.tenants t ON t.id=m.tenant
      WHERE m.tenant=j.tenant AND m.subject=j.actor AND m.active AND m.epoch=j.epoch AND NOT t.suspended
        AND m.capability IN ('workspace_owner','admin','sales_agent') FOR SHARE OF m;
    IF NOT FOUND THEN RETURN false; END IF;
    -- Assignment/privacy mutations cancel the ticket under the same tenant lock.
    -- Recheck both member generations without exposing CRM rows to the worker.
    PERFORM FROM private.members a WHERE a.tenant=j.tenant AND a.subject=j.assignee
        AND a.active AND a.epoch=j.assignment_epoch FOR SHARE OF a;
    RETURN FOUND AND j.deadline>clock_timestamp();
END $$;
CREATE FUNCTION private.has_receipt(j private.work) RETURNS boolean LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT CASE WHEN j.lane='outbox.v1' THEN EXISTS(SELECT FROM private.work w
        WHERE w.tenant=j.tenant AND w.source=j.source AND w.lane='inbox.v1')
        ELSE EXISTS(SELECT FROM private.stage_facts f WHERE f.tenant=j.tenant AND f.source=j.source) END
$$;
CREATE FUNCTION private.end_work(j private.work, outcome text, reason text) RETURNS text
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    UPDATE private.work SET state=outcome,result=reason,lease=NULL,requested=NULL,requester_oid=NULL,review_until=NULL,revision=revision+1
      WHERE tenant=j.tenant AND ticket=j.ticket AND revision=j.revision;
    IF NOT FOUND THEN RAISE EXCEPTION 'Work changed'; END IF;
    RETURN outcome;
END $$;
CREATE FUNCTION crm.queue_registry() RETURNS text[] LANGUAGE sql IMMUTABLE SET search_path=pg_catalog AS $$
    SELECT ARRAY['outbox.v1','inbox.v1']
$$;
-- Choose a workspace before a job so a noisy tenant cannot monopolize the head.
CREATE FUNCTION crm.claim_work() RETURNS TABLE(job uuid,queue_name text,fence uuid)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid; j private.work; token uuid;
BEGIN
    SELECT w.id INTO t FROM private.tenants w WHERE NOT w.suspended AND EXISTS(
        SELECT FROM private.work x WHERE x.tenant=w.id AND x.state IN ('pending','leased') AND x.due<=statement_timestamp())
        ORDER BY w.last_claim NULLS FIRST,w.id FOR UPDATE OF w SKIP LOCKED LIMIT 1;
    IF NOT FOUND THEN RETURN; END IF;
    SELECT * INTO j FROM private.work WHERE tenant=t AND state IN ('pending','leased') AND due<=statement_timestamp()
        ORDER BY due,ticket FOR UPDATE SKIP LOCKED LIMIT 1;
    IF NOT FOUND THEN RETURN; END IF;
    UPDATE private.tenants SET last_claim=clock_timestamp() WHERE id=t;
    IF private.has_receipt(j) THEN PERFORM private.end_work(j,'done','reconciled');
    ELSIF NOT private.allowed_work(j) THEN PERFORM private.end_work(j,'cancelled','authority expired');
    ELSIF j.attempts>=3 THEN PERFORM private.end_work(j,'dead','lease exhausted');
    ELSE
        token:=gen_random_uuid();
        UPDATE private.work SET state='leased',lease=token,attempts=attempts+1,revision=revision+1,
            result=CASE WHEN j.state='leased' THEN 'reclaimed' ELSE 'claimed' END,
            due=least(deadline,clock_timestamp()+interval '30 seconds') WHERE ticket=j.ticket;
        RETURN QUERY SELECT j.ticket,j.lane,token;
        RETURN;
    END IF;
    -- A maintenance transition consumed one unit of the batch, not an empty queue.
    RETURN QUERY SELECT j.ticket,j.lane,NULL::uuid;
END $$;

-- Each call is a separate short transaction. Never acknowledge an outbox before
-- its inbox exists. A lost response is recoverable by receipt, never by guessing.
CREATE FUNCTION crm.run_work(job uuid, fence uuid, operation text, retry_after int DEFAULT 0) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE j private.work; stage_rank int; wait_seconds double precision;
BEGIN
    PERFORM FROM private.tenants t JOIN private.work w ON w.tenant=t.id WHERE w.ticket=job AND w.lease=fence
        AND NOT t.suspended FOR UPDATE OF t;
    IF NOT FOUND THEN RETURN 'stale'; END IF;
    SELECT * INTO j FROM private.work WHERE ticket=job AND lease=fence AND state='leased' FOR UPDATE;
    IF NOT FOUND OR j.due<=clock_timestamp() THEN RETURN 'stale'; END IF;
    IF NOT private.allowed_work(j) THEN RETURN private.end_work(j,'cancelled','authority expired'); END IF;
    IF j.due<=clock_timestamp() THEN RETURN 'stale'; END IF;
    IF operation='receive' AND j.lane='outbox.v1' THEN
        INSERT INTO private.work(tenant,source,lane,entity,contact,actor,epoch,assignee,assignment_epoch,deadline)
          VALUES(j.tenant,j.source,'inbox.v1',j.entity,j.contact,j.actor,j.epoch,j.assignee,j.assignment_epoch,j.deadline)
          ON CONFLICT(tenant,source,lane) DO NOTHING;
        RETURN CASE WHEN FOUND THEN 'received' ELSE 'duplicate' END;
    ELSIF private.has_receipt(j) THEN
        RETURN private.end_work(j,'done','reconciled');
    ELSIF operation='project' AND j.lane='inbox.v1' THEN
        SELECT CASE event WHEN 'enquiry.created' THEN 1 WHEN 'enquiry.qualified' THEN 2 WHEN 'enquiry.closed' THEN 3 END
          INTO stage_rank FROM private.events WHERE tenant=j.tenant AND id=j.source AND target=j.entity AND subject=j.actor;
        IF stage_rank IS NULL THEN RETURN private.end_work(j,'dead','invalid event'); END IF;
        INSERT INTO private.stage_facts(tenant,source,entity,rank) VALUES(j.tenant,j.source,j.entity,stage_rank);
        RETURN private.end_work(j,'done','projected');
    ELSIF operation='reject' THEN RETURN private.end_work(j,'dead','rejected');
    ELSIF operation='retry' AND retry_after>=0 THEN
        IF j.attempts>=3 THEN RETURN private.end_work(j,'dead','retry exhausted'); END IF;
        wait_seconds:=greatest(retry_after,power(2,j.attempts)*(1+random()));
        IF wait_seconds>=extract(epoch FROM (j.deadline-clock_timestamp())) THEN
            RETURN private.end_work(j,'cancelled','retry beyond deadline');
        END IF;
        UPDATE private.work SET state='pending',lease=NULL,result='backoff',revision=revision+1,
            due=clock_timestamp()+wait_seconds*interval '1 second' WHERE ticket=job;
        RETURN 'retry';
    END IF;
    RETURN 'invalid';
END $$;

CREATE FUNCTION crm.work_report(t uuid, cursor_id uuid) RETURNS jsonb
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('suspended',suspended,
        'queues',coalesce((SELECT jsonb_agg(r) FROM (
            SELECT lane,state,count(*) AS total,
              greatest(0,extract(epoch FROM now()-min(created))::bigint) AS oldest_seconds,
              count(*) FILTER(WHERE state='leased' AND due<=now()) AS overdue_leases
            FROM private.work WHERE tenant=t GROUP BY lane,state ORDER BY lane,state) r),'[]'),
        'facts',(SELECT count(*) FROM private.stage_facts WHERE tenant=t),
        'stages',coalesce((SELECT jsonb_object_agg(stage,total) FROM (
            SELECT stage,count(*) AS total FROM (SELECT max(rank) AS stage FROM private.stage_facts
                WHERE tenant=t GROUP BY entity) latest GROUP BY stage) counts),'{}'),
        'dead',coalesce((SELECT jsonb_agg(r) FROM (
            SELECT ticket,lane,attempts,result,revision,deadline,review_until,replayed,
              requested=session_user AS mine FROM private.work WHERE tenant=t AND state='dead'
              AND (cursor_id IS NULL OR ticket>cursor_id) ORDER BY ticket LIMIT 20) r),'[]'))
    FROM private.tenants WHERE id=t
$$;
-- Replay one exact, uncompleted local occurrence. No payload replacement or new
-- deadline. Distinct current staff logins are required, even after a lost reply.
CREATE FUNCTION crm.review_work(t uuid,job uuid,expected int,action text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE j private.work;
BEGIN
    IF NOT EXISTS(SELECT FROM pg_roles WHERE rolname=session_user AND rolcanlogin
        AND NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication)
        AND pg_has_role(oid,'of_operator','USAGE')) THEN RETURN false; END IF;
    PERFORM FROM private.tenants WHERE id=t AND NOT suspended FOR UPDATE;
    IF NOT FOUND THEN RETURN false; END IF;
    SELECT * INTO j FROM private.work WHERE tenant=t AND ticket=job AND state='dead' AND revision=expected
        AND NOT replayed AND result IN ('rejected','retry exhausted','lease exhausted') FOR UPDATE;
    IF NOT FOUND OR private.has_receipt(j) OR NOT private.allowed_work(j) THEN RETURN false; END IF;
    IF action='request' AND (j.review_until IS NULL OR j.review_until<=clock_timestamp()) THEN
        UPDATE private.work SET requested=session_user,requester_oid=session_user::regrole,review_until=least(deadline,clock_timestamp()+interval '10 minutes'),
            revision=revision+1 WHERE ticket=job;
    ELSIF action='approve' AND j.review_until>clock_timestamp() AND j.requested<>session_user AND j.requester_oid<>session_user::regrole
        AND EXISTS(SELECT FROM pg_roles r WHERE r.oid=j.requester_oid AND r.rolname=j.requested AND r.rolcanlogin
            AND pg_has_role(r.oid,'of_operator','USAGE')) THEN
        UPDATE private.work SET state='pending',result='replayed',due=clock_timestamp(),attempts=0,
            replayed=true,requested=NULL,requester_oid=NULL,review_until=NULL,revision=revision+1 WHERE ticket=job;
    ELSE RETURN false; END IF;
    RETURN true;
END $$;
GRANT USAGE ON SCHEMA crm TO of_worker;
GRANT EXECUTE ON FUNCTION crm.queue_registry(),crm.claim_work(),crm.run_work(uuid,uuid,text,int) TO of_worker;
GRANT EXECUTE ON FUNCTION crm.work_report(uuid,uuid),crm.review_work(uuid,uuid,int,text) TO of_operator;
COMMIT;

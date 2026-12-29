-- Synthetic, disposable Phase 1 only. Never apply the local role bootstrap on a host.
BEGIN;
SET LOCAL lock_timeout='2s';
SET LOCAL statement_timeout='10s';
CREATE ROLE of_operator NOLOGIN NOINHERIT;
SET LOCAL ROLE of_guard;
ALTER TABLE private.tenants ADD COLUMN plan text NOT NULL DEFAULT 'starter' CHECK(plan IN ('starter','team'));
ALTER TABLE private.tenants ADD COLUMN contact_limit int NOT NULL DEFAULT 100 CHECK(contact_limit BETWEEN 1 AND 1000);
ALTER TABLE private.tenants ADD COLUMN contact_count int NOT NULL DEFAULT 0;
ALTER TABLE private.contacts ADD COLUMN fields jsonb NOT NULL DEFAULT '{}' CHECK(jsonb_typeof(fields)='object');
ALTER TABLE private.contacts ADD COLUMN revision int NOT NULL DEFAULT 1;
ALTER TABLE private.contacts ADD COLUMN consent text NOT NULL DEFAULT 'unknown'
    CHECK(consent IN ('unknown','granted','withdrawn'));
ALTER TABLE private.contacts ADD COLUMN lifecycle text NOT NULL DEFAULT 'active'
    CHECK(lifecycle IN ('active','restricted','erased'));
ALTER TABLE private.contacts ADD COLUMN legal_hold boolean NOT NULL DEFAULT false;
ALTER TABLE private.contacts ADD COLUMN requested_by uuid;
ALTER TABLE private.contacts ADD FOREIGN KEY(tenant,requested_by) REFERENCES private.members;
ALTER TABLE private.contacts ADD COLUMN record_id uuid NOT NULL DEFAULT gen_random_uuid();
ALTER TABLE private.contacts ADD UNIQUE(tenant,record_id);
ALTER TABLE private.enquiries ADD COLUMN revision int NOT NULL DEFAULT 1;
ALTER TABLE private.enquiries ADD COLUMN deal text CHECK(deal IN ('open','proposal','won','lost'));
ALTER TABLE private.enquiries ADD COLUMN amount_minor bigint CHECK(amount_minor BETWEEN 1 AND 100000000000);
ALTER TABLE private.enquiries ADD CHECK((deal IS NULL)=(amount_minor IS NULL));
-- Existing contacts are protected by forced RLS. Refuse a populated predecessor;
-- upgrade/backfill requires a separately reviewed migration.
DO $$ BEGIN
    IF EXISTS(SELECT FROM private.tenants) THEN RAISE EXCEPTION 'Fresh disposable install required'; END IF;
END $$;
ALTER TABLE private.events DROP CONSTRAINT events_event_check;
ALTER TABLE private.events ADD CONSTRAINT events_event_check CHECK(event IN (
    'session.started','session.ended','profile.updated','workspace.created','team.invited',
    'team.joined','team.removed','team.cancelled','passkey.added','passkey.removed','session.revoked',
    'enquiry.created','enquiry.qualified','enquiry.closed','enquiry.assigned','scope.enabled','scope.disabled',
    'contact.updated','contact.imported','contact.restricted','contact.erased','consent.granted','consent.withdrawn',
    'deal.open','deal.proposal','deal.won','deal.lost','export.requested','export.approved','export.cancelled','export.collected'));
CREATE INDEX record_history ON private.events(tenant,target,id);
CREATE TABLE private.scope_links(
    tenant uuid, viewer uuid, agent uuid, viewer_epoch uuid NOT NULL, agent_epoch uuid NOT NULL,
    PRIMARY KEY(tenant,viewer,agent), FOREIGN KEY(tenant,viewer) REFERENCES private.members,
    FOREIGN KEY(tenant,agent) REFERENCES private.members, CHECK(viewer<>agent)
);
CREATE FUNCTION private.in_scope(t uuid, viewer_id uuid, agent_id uuid, generation uuid) RETURNS boolean
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT EXISTS(SELECT FROM private.scope_links l
        JOIN private.members v ON (v.tenant,v.subject,v.epoch)=(l.tenant,l.viewer,l.viewer_epoch)
        JOIN private.members a ON (a.tenant,a.subject,a.epoch)=(l.tenant,l.agent,l.agent_epoch)
        WHERE l.tenant=t AND l.viewer=viewer_id AND l.agent=agent_id AND a.epoch=generation
        AND v.active AND a.active AND a.capability='sales_agent' AND v.capability IN ('supervisor','readonly'))
$$;
CREATE FUNCTION crm.has_scope() RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT EXISTS(SELECT FROM crm.principal() p JOIN private.scope_links l ON l.tenant=p.tenant AND l.viewer=p.subject
        WHERE private.in_scope(p.tenant,p.subject,l.agent,l.agent_epoch))
$$;
CREATE POLICY delegated_read ON private.enquiries FOR SELECT TO of_guard USING(EXISTS(
    SELECT FROM crm.principal() p WHERE p.tenant=enquiries.tenant AND
    private.in_scope(p.tenant,p.subject,assigned,assigned_epoch)));
CREATE POLICY supervisor_assignment ON private.enquiries FOR UPDATE TO of_guard USING(EXISTS(
    SELECT FROM crm.principal() p WHERE p.tenant=enquiries.tenant AND p.capability='supervisor' AND p.fresh
    AND private.in_scope(p.tenant,p.subject,assigned,assigned_epoch)));
CREATE POLICY contact_management ON private.contacts FOR UPDATE TO of_guard USING(EXISTS(
    SELECT FROM crm.principal() p WHERE p.tenant=contacts.tenant AND p.capability IN ('workspace_owner','admin') AND p.fresh));

-- All state-changing routines acquire the tenant lock before rechecking live membership.
CREATE FUNCTION private.actor() RETURNS TABLE(tenant uuid,subject uuid,capability text,epoch uuid,plan text)
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    PERFORM FROM private.tenants t JOIN crm.principal() p ON p.tenant=t.id WHERE p.fresh FOR UPDATE OF t;
    RETURN QUERY SELECT p.tenant,p.subject,p.capability,m.epoch,t.plan FROM crm.principal() p
        JOIN private.members m ON (m.tenant,m.subject)=(p.tenant,p.subject) JOIN private.tenants t ON t.id=p.tenant WHERE p.fresh;
END $$;
CREATE FUNCTION crm.link_scope(who uuid, salesperson uuid, enabled boolean) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability IN ('workspace_owner','admin');
    IF NOT FOUND THEN RETURN false; END IF;
    IF enabled THEN
        IF (SELECT count(*) FROM private.scope_links WHERE tenant=p.tenant)>=100 AND NOT EXISTS(
            SELECT FROM private.scope_links WHERE tenant=p.tenant AND viewer=who AND agent=salesperson)
            THEN RETURN false; END IF;
        INSERT INTO private.scope_links SELECT p.tenant,v.subject,a.subject,v.epoch,a.epoch
        FROM private.members v JOIN private.members a USING(tenant) WHERE v.tenant=p.tenant
        AND v.subject=who AND a.subject=salesperson AND v.active AND a.active
        AND v.capability IN ('supervisor','readonly') AND a.capability='sales_agent'
        ON CONFLICT(tenant,viewer,agent) DO UPDATE SET viewer_epoch=excluded.viewer_epoch,agent_epoch=excluded.agent_epoch;
    ELSE
        DELETE FROM private.scope_links WHERE tenant=p.tenant AND viewer=who AND agent=salesperson;
    END IF;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,
        CASE WHEN enabled THEN 'scope.enabled' ELSE 'scope.disabled' END,who);
    RETURN true;
END $$;

-- Never expose labels, codes, owner IDs or a text-search oracle to masked viewers.
DROP FUNCTION crm.enquiries(text,text,uuid);
CREATE FUNCTION crm.enquiries(term text, phase text, cursor_id uuid, deal_filter text)
RETURNS TABLE(id uuid, reference text, label text, interest text, priority text, stage text,
              assigned uuid, mine boolean, current_owner boolean, created_at timestamptz, sequence_no bigint, deal_stage text, value_minor bigint)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT e.id,CASE WHEN p.capability<>'readonly' THEN e.reference END,
           CASE WHEN p.capability='readonly' THEN 'Masked contact' ELSE c.label END,
           CASE WHEN p.capability<>'readonly' THEN e.interest END,e.priority,e.stage,
           CASE WHEN p.capability<>'readonly' THEN e.assigned END,e.assigned=p.subject,
           m.active AND m.epoch=e.assigned_epoch,e.created_at,e.sequence_no,
           CASE WHEN p.capability<>'readonly' THEN e.deal END,
           CASE WHEN p.capability<>'readonly' THEN e.amount_minor END
    FROM private.enquiries e JOIN private.contacts c USING(tenant,reference)
    JOIN crm.principal() p USING(tenant) JOIN private.members m ON m.tenant=e.tenant AND m.subject=e.assigned
    WHERE c.lifecycle='active' AND (cursor_id IS NULL OR e.sequence_no < (SELECT x.sequence_no FROM private.enquiries x
           WHERE x.tenant=e.tenant AND x.id=cursor_id)) AND (phase IS NULL OR phase=e.stage)
      AND (deal_filter IS NULL OR (p.capability<>'readonly' AND e.deal=deal_filter))
      AND (term='' OR (p.capability<>'readonly' AND strpos(lower(c.label||' '||e.reference||' '||e.interest),lower(term))>0))
    ORDER BY e.sequence_no DESC LIMIT 11
$$;
CREATE OR REPLACE FUNCTION crm.pipeline() RETURNS TABLE(stage text,total bigint)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT e.stage,count(*) FROM private.enquiries e JOIN private.contacts c USING(tenant,reference)
        WHERE c.lifecycle='active' GROUP BY e.stage
$$;
CREATE FUNCTION crm.analytics() RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('contacts',count(DISTINCT e.reference),'urgent',count(*) FILTER(WHERE e.priority='high' AND e.stage<>'closed'),
        'open',count(*) FILTER(WHERE e.deal='open'),'proposal',count(*) FILTER(WHERE e.deal='proposal'),
        'won',count(*) FILTER(WHERE e.deal='won'),'lost',count(*) FILTER(WHERE e.deal='lost'),
        'forecast',coalesce(sum(e.amount_minor) FILTER(WHERE e.deal IN ('open','proposal')),0)::text,
        'won_value',coalesce(sum(e.amount_minor) FILTER(WHERE e.deal='won'),0)::text)
    FROM private.enquiries e JOIN private.contacts c USING(tenant,reference) JOIN crm.principal() p USING(tenant)
    WHERE c.lifecycle='active' AND p.capability<>'readonly'
$$;

CREATE FUNCTION private.check_contact_limit() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    UPDATE private.tenants SET contact_count=contact_count+1 WHERE id=NEW.tenant AND contact_count<contact_limit;
    IF NOT FOUND THEN RAISE EXCEPTION 'Contact capacity' USING ERRCODE='P4100'; END IF;
    RETURN NEW;
END $$;
-- AFTER so a returning contact or duplicate submission never consumes a second slot.
CREATE TRIGGER count_contact AFTER INSERT ON private.contacts FOR EACH ROW EXECUTE FUNCTION private.check_contact_limit();
-- Serialize stage changes with privacy actions and deny restricted receipt replay.
CREATE OR REPLACE FUNCTION crm.capture(op uuid, ref text, display_name text, topic text, urgency text, agent uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; owner_epoch uuid; receipt uuid;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability IN ('workspace_owner','admin');
    IF NOT FOUND THEN RETURN NULL; END IF;
    agent := coalesce(agent,p.subject);
    SELECT m.epoch INTO owner_epoch FROM private.members m WHERE m.tenant=p.tenant
      AND m.subject=agent AND m.active AND (agent=p.subject OR m.capability='sales_agent');
    IF NOT FOUND THEN RETURN NULL; END IF;
    SELECT e.id INTO receipt FROM private.enquiries e JOIN private.contacts c USING(tenant,reference)
      WHERE e.tenant=p.tenant AND e.creator=p.subject AND e.operation=op AND e.reference=ref
        AND c.lifecycle='active' AND e.assigned_epoch=owner_epoch AND c.label=display_name AND e.assigned=agent AND e.interest=topic AND e.priority=urgency;
    IF FOUND THEN RETURN receipt; END IF;
    IF EXISTS (SELECT FROM private.enquiries WHERE tenant=p.tenant AND creator=p.subject AND operation=op)
       OR EXISTS (SELECT FROM private.contacts WHERE tenant=p.tenant AND reference=ref AND (label<>display_name OR lifecycle<>'active'))
       THEN RETURN NULL; END IF;
    INSERT INTO private.contacts VALUES(p.tenant,ref,display_name) ON CONFLICT DO NOTHING;
    INSERT INTO private.enquiries(tenant,reference,creator,operation,assigned,assigned_epoch,interest,priority)
      VALUES(p.tenant,ref,p.subject,op,agent,owner_epoch,topic,urgency) RETURNING id INTO receipt;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,'enquiry.created',receipt);
    RETURN receipt;
END $$;

CREATE OR REPLACE FUNCTION crm.advance(item uuid, previous text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; next_stage text;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability IN ('workspace_owner','admin','sales_agent');
    IF NOT FOUND OR previous NOT IN ('new','qualified') THEN RETURN false; END IF;
    next_stage := CASE previous WHEN 'new' THEN 'qualified' ELSE 'closed' END;
    UPDATE private.enquiries SET stage=next_stage WHERE tenant=p.tenant AND id=item AND stage=previous;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,'enquiry.'||next_stage,item);
    RETURN true;
END $$;

CREATE FUNCTION private.enquiry_guard() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF TG_OP='UPDATE' THEN
        IF NEW.stage='closed' AND NEW.deal IN ('open','proposal') THEN RETURN NULL; END IF;
        NEW.revision:=OLD.revision+1;
    END IF;
    IF TG_OP='UPDATE' AND NEW.interest='Redacted' AND OLD.interest IS DISTINCT FROM NEW.interest THEN RETURN NEW; END IF;
    IF NOT EXISTS(SELECT FROM private.contacts c WHERE c.tenant=NEW.tenant AND c.reference=NEW.reference
        AND c.lifecycle='active') THEN RAISE EXCEPTION 'Restricted' USING ERRCODE='P4101'; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER guard_record BEFORE INSERT OR UPDATE ON private.enquiries FOR EACH ROW EXECUTE FUNCTION private.enquiry_guard();
CREATE FUNCTION crm.opportunity(item uuid) RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('id',e.id,'revision',e.revision,'stage',e.stage,'deal',e.deal,'amount',e.amount_minor,
        'assigned',e.assigned,'history',(SELECT jsonb_agg(jsonb_build_object('action',h.event,'at',h.happened_at) ORDER BY h.id)
        FROM private.events h WHERE h.tenant=e.tenant AND h.target=e.id AND h.event IN
        ('enquiry.created','enquiry.qualified','enquiry.closed','deal.open','deal.proposal','deal.won','deal.lost')))
    FROM private.enquiries e JOIN crm.principal() p USING(tenant) JOIN private.contacts c USING(tenant,reference)
    WHERE e.id=item AND c.lifecycle='active' AND p.capability<>'readonly'
$$;
CREATE FUNCTION crm.opportunity_change(item uuid, expected int, action text, agent uuid, amount bigint) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; target_epoch uuid;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability IN ('workspace_owner','admin','supervisor','sales_agent');
    IF NOT FOUND THEN RETURN false; END IF;
    IF action='assign' AND p.capability<>'sales_agent' THEN
        SELECT m.epoch INTO target_epoch FROM private.members m WHERE m.tenant=p.tenant AND m.active
          AND m.subject=agent AND m.capability='sales_agent' AND (p.capability<>'supervisor'
          OR private.in_scope(p.tenant,p.subject,m.subject,m.epoch));
        IF NOT FOUND THEN RETURN false; END IF;
        UPDATE private.enquiries SET assigned=agent,assigned_epoch=target_epoch
          WHERE tenant=p.tenant AND id=item AND revision=expected AND stage<>'closed';
    ELSIF p.capability<>'supervisor' THEN
        UPDATE private.enquiries SET deal=action,amount_minor=CASE WHEN action='open' THEN amount ELSE amount_minor END
          WHERE tenant=p.tenant AND id=item AND revision=expected AND stage='qualified' AND
          ((deal IS NULL AND action='open' AND amount>0) OR (deal='open' AND action IN ('proposal','lost'))
           OR (deal='proposal' AND action IN ('won','lost')));
    ELSE RETURN false; END IF;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,
        CASE WHEN action='assign' THEN 'enquiry.assigned' ELSE 'deal.'||action END,item);
    RETURN true;
END $$;

CREATE FUNCTION crm.contacts(term text, cursor_ref text) RETURNS TABLE(reference text,label text,lifecycle text,revision int)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT c.reference,c.label,c.lifecycle,c.revision FROM private.contacts c JOIN crm.principal() p USING(tenant)
    WHERE p.capability IN ('workspace_owner','admin') AND c.reference>cursor_ref
        AND strpos(lower(c.reference||' '||c.label),lower(term))>0 ORDER BY c.reference LIMIT 11
$$;
CREATE TABLE private.consent_receipts(
    tenant uuid, contact uuid, revision int, decision text NOT NULL, evidence uuid, actor uuid NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(tenant,contact,revision),
    FOREIGN KEY(tenant,contact) REFERENCES private.contacts(tenant,record_id),
    FOREIGN KEY(tenant,actor) REFERENCES private.members
);
CREATE FUNCTION crm.contact_detail(ref text) RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('reference',c.reference,'label',c.label,'revision',c.revision,'fields',c.fields,
       'consent',c.consent,'lifecycle',c.lifecycle,'hold',c.legal_hold,'requested',c.requested_by=p.subject,
       'enquiries',(SELECT count(*) FROM private.enquiries e WHERE e.tenant=c.tenant AND e.reference=c.reference),
       'receipts',(SELECT jsonb_agg(r ORDER BY r.revision DESC) FROM
          (SELECT revision,decision,recorded_at FROM private.consent_receipts WHERE tenant=c.tenant AND contact=c.record_id
           ORDER BY revision DESC LIMIT 10) r))
    FROM private.contacts c JOIN crm.principal() p USING(tenant)
    WHERE c.reference=ref AND p.capability IN ('workspace_owner','admin')
$$;
CREATE FUNCTION crm.contact_change(ref text, expected int, action text, display_name text, attributes jsonb, proof uuid)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; c private.contacts; note text;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability IN ('workspace_owner','admin');
    IF NOT FOUND THEN RETURN false; END IF;
    SELECT * INTO c FROM private.contacts WHERE tenant=p.tenant AND reference=ref AND revision=expected FOR UPDATE;
    IF NOT FOUND OR c.lifecycle='erased' OR (c.lifecycle='restricted' AND action<>'erase') THEN RETURN false; END IF;
    IF action='edit' THEN
        IF display_name IS NULL OR attributes IS NULL OR jsonb_typeof(attributes)<>'object' OR
            (SELECT count(*) FROM jsonb_each(attributes))>5 OR EXISTS(SELECT FROM jsonb_each(attributes)
              WHERE key !~ '^[A-Za-z][A-Za-z0-9_]{0,23}$' OR jsonb_typeof(value)<>'string' OR length(value#>>'{}')>100)
            THEN RETURN false; END IF;
        IF c.consent='granted' AND c.label<>display_name THEN
            INSERT INTO private.consent_receipts VALUES(p.tenant,c.record_id,expected+1,'identity changed',NULL,p.subject);
            INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,'consent.withdrawn',c.record_id);
        END IF;
        UPDATE private.contacts SET label=display_name,fields=attributes,revision=revision+1,
            consent=CASE WHEN consent='granted' AND label<>display_name THEN 'withdrawn' ELSE consent END
            WHERE tenant=p.tenant AND reference=ref;
        note:='contact.updated';
    ELSIF action IN ('grant','withdraw','restrict') THEN
        IF action='grant' AND (proof IS NULL OR EXISTS(SELECT FROM private.consent_receipts
              WHERE tenant=p.tenant AND evidence=proof)) THEN RETURN false; END IF;
        UPDATE private.contacts SET consent=CASE WHEN action='grant' THEN 'granted' ELSE 'withdrawn' END,
            lifecycle=CASE WHEN action='restrict' THEN 'restricted' ELSE lifecycle END,
            requested_by=CASE WHEN action='restrict' THEN p.subject END,revision=revision+1
            WHERE tenant=p.tenant AND reference=ref;
        INSERT INTO private.consent_receipts VALUES(p.tenant,c.record_id,expected+1,action,proof,p.subject);
        note:=CASE action WHEN 'restrict' THEN 'contact.restricted' WHEN 'grant' THEN 'consent.granted' ELSE 'consent.withdrawn' END;
    ELSIF action='erase' AND c.lifecycle='restricted' AND NOT c.legal_hold AND c.requested_by<>p.subject THEN
        -- Redact synthetic descriptive fields, retain opaque references and accounting/history.
        UPDATE private.enquiries SET interest='Redacted' WHERE tenant=p.tenant AND reference=ref AND interest<>'Redacted';
        UPDATE private.contacts SET label='Redacted',fields='{}',lifecycle='erased',revision=revision+1
            WHERE tenant=p.tenant AND reference=ref;
        note:='contact.erased';
    ELSE RETURN false; END IF;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,note,c.record_id);
    RETURN true;
END $$;
CREATE FUNCTION crm.import_contact(ref text, display_name text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; receipt uuid;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability='workspace_owner' AND plan='team';
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.contacts(reference,label,tenant) VALUES(ref,display_name,p.tenant)
        ON CONFLICT DO NOTHING RETURNING record_id INTO receipt;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,'contact.imported',receipt);
    RETURN true;
END $$;

-- Export requests hold only versioned opaque record references, never a snapshot of names.
CREATE TABLE private.exports(
    tenant uuid, id uuid DEFAULT gen_random_uuid(), requester uuid NOT NULL, requester_epoch uuid NOT NULL,
    approver uuid, approver_epoch uuid, records jsonb NOT NULL, expires timestamptz NOT NULL DEFAULT now()+interval '10 minutes',
    PRIMARY KEY(tenant,id), FOREIGN KEY(tenant,requester) REFERENCES private.members,
    FOREIGN KEY(tenant,approver) REFERENCES private.members, CHECK(approver<>requester)
);
CREATE FUNCTION crm.request_export(refs text[]) RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; snapshot jsonb; receipt uuid;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability='workspace_owner' AND plan='team';
    IF NOT FOUND OR cardinality(refs) NOT BETWEEN 1 AND 10 THEN RETURN NULL; END IF;
    DELETE FROM private.exports WHERE tenant=p.tenant AND expires<=now();
    IF (SELECT count(*) FROM private.exports WHERE tenant=p.tenant)>=10 THEN RETURN NULL; END IF;
    SELECT jsonb_object_agg(reference,revision) INTO snapshot FROM private.contacts
       WHERE tenant=p.tenant AND lifecycle='active' AND consent='granted' AND reference=ANY(refs);
    IF (SELECT count(*) FROM jsonb_each(snapshot))<>cardinality(refs) THEN RETURN NULL; END IF;
    INSERT INTO private.exports(tenant,requester,requester_epoch,records) VALUES(p.tenant,p.subject,p.epoch,snapshot) RETURNING id INTO receipt;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,'export.requested',receipt);
    RETURN receipt;
END $$;
CREATE FUNCTION crm.export_action(ticket uuid, action text) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; x private.exports; result jsonb:='[]'; note text;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability IN ('workspace_owner','admin') AND plan='team';
    IF NOT FOUND THEN RETURN NULL; END IF;
    SELECT * INTO x FROM private.exports WHERE tenant=p.tenant AND id=ticket AND expires>now() FOR UPDATE;
    IF NOT FOUND THEN RETURN NULL; END IF;
    IF action='cancel' THEN note:='export.cancelled';
    ELSE
        IF NOT EXISTS(SELECT FROM private.members WHERE tenant=p.tenant AND subject=x.requester AND active
            AND capability='workspace_owner' AND epoch=x.requester_epoch) THEN RETURN NULL; END IF;
        IF EXISTS(SELECT FROM jsonb_each_text(x.records) r WHERE NOT EXISTS(SELECT FROM private.contacts c
            WHERE c.tenant=p.tenant AND c.reference=r.key AND c.revision=r.value::int AND c.lifecycle='active'
              AND c.consent='granted')) THEN RETURN NULL; END IF;
        IF action='approve' AND x.requester<>p.subject AND x.approver IS NULL THEN
            UPDATE private.exports SET approver=p.subject,approver_epoch=p.epoch WHERE tenant=p.tenant AND id=ticket;
            note:='export.approved';
        ELSIF action='collect' AND x.requester=p.subject AND EXISTS(SELECT FROM private.members WHERE tenant=p.tenant
            AND subject=x.approver AND epoch=x.approver_epoch AND active AND capability IN ('workspace_owner','admin')) THEN
            SELECT jsonb_agg(jsonb_build_object('reference',reference,'label',label) ORDER BY reference) INTO result
              FROM private.contacts WHERE tenant=p.tenant AND x.records ? reference;
            note:='export.collected';
        ELSE RETURN NULL; END IF;
    END IF;
    IF action<>'approve' THEN DELETE FROM private.exports WHERE tenant=p.tenant AND id=ticket; END IF;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,note,ticket);
    RETURN result;
END $$;

-- No operator credential or control API in application processes. Two distinct
-- operator login identities must separately propose and confirm a policy.
CREATE TABLE private.policy_changes(
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),tenant uuid NOT NULL REFERENCES private.tenants,
    requested name NOT NULL DEFAULT session_user, approved name, created timestamptz NOT NULL DEFAULT now(),
    plan text NOT NULL CHECK(plan IN ('starter','team')), ceiling int NOT NULL CHECK(ceiling BETWEEN 1 AND 1000),
    CHECK(approved<>requested), CHECK(plan='team' OR ceiling<=100)
);
-- Invalidate pending decisions on suspension, including quarantine after recovery.
CREATE FUNCTION private.clear_decisions() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    DELETE FROM private.exports WHERE tenant=NEW.id;
    DELETE FROM private.policy_changes WHERE tenant=NEW.id AND approved IS NULL;
    DELETE FROM private.scope_links WHERE tenant=NEW.id;
    RETURN NEW;
END $$;
CREATE TRIGGER clear_decisions AFTER UPDATE OF suspended ON private.tenants FOR EACH ROW
    WHEN(NEW.suspended) EXECUTE FUNCTION private.clear_decisions();
CREATE FUNCTION crm.propose_policy(t uuid, tier text, ceiling int) RETURNS uuid
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
    INSERT INTO private.policy_changes(tenant,plan,ceiling) SELECT t,tier,$3 FROM private.tenants w WHERE w.id=t AND NOT w.suspended RETURNING id
$$;
CREATE FUNCTION crm.confirm_policy(request_id uuid, t uuid, tier text, cap int) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    PERFORM FROM private.tenants WHERE id=t AND NOT suspended AND contact_count<=cap FOR UPDATE;
    IF NOT FOUND THEN RETURN false; END IF;
    UPDATE private.policy_changes SET approved=session_user WHERE tenant=t AND id=request_id AND plan=tier
        AND ceiling=cap AND approved IS NULL AND requested<>session_user AND created>now()-interval '10 minutes';
    IF NOT FOUND THEN RETURN false; END IF;
    UPDATE private.tenants SET plan=tier,contact_limit=cap WHERE id=t;
    DELETE FROM private.exports WHERE tenant=t;
    DELETE FROM private.policy_changes WHERE tenant=t AND approved IS NULL;
    RETURN true;
END $$;
CREATE TABLE private.journal(
    tenant uuid,operation uuid,kind text CHECK(kind IN ('hold','release')),amount bigint NOT NULL CHECK(amount>0),
    happened_at timestamptz NOT NULL DEFAULT now(),actor name NOT NULL DEFAULT session_user,
    PRIMARY KEY(tenant,operation,kind),FOREIGN KEY(tenant,operation) REFERENCES private.holds
);
CREATE FUNCTION private.journal_hold() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    INSERT INTO private.journal(tenant,operation,kind,amount) VALUES(NEW.tenant,NEW.operation,'hold',NEW.amount);
    RETURN NEW;
END $$;
CREATE TRIGGER record_hold AFTER INSERT ON private.holds FOR EACH ROW EXECUTE FUNCTION private.journal_hold();
CREATE OR REPLACE FUNCTION private.reserve(t uuid, op uuid, unit text, amount_minor bigint)
RETURNS boolean LANGUAGE plpgsql SET search_path = pg_catalog AS $$
DECLARE b private.budgets%ROWTYPE; prior bigint;
BEGIN
    PERFORM 1 FROM private.tenants WHERE id=t AND NOT suspended FOR SHARE;
    IF NOT FOUND THEN RETURN false; END IF;
    SELECT * INTO b FROM private.budgets WHERE tenant=t AND currency=unit FOR UPDATE;
    IF NOT FOUND OR amount_minor IS NULL OR amount_minor <= 0 THEN RETURN false; END IF;
    SELECT amount INTO prior FROM private.holds WHERE tenant=t AND operation=op;
    IF FOUND THEN RETURN prior=amount_minor AND NOT EXISTS(SELECT FROM private.journal WHERE tenant=t AND operation=op AND kind='release'); END IF;
    IF amount_minor > least(b.cap_minor,b.settled_minor) - b.held_minor THEN RETURN false; END IF;
    INSERT INTO private.holds(tenant,operation,currency,amount) VALUES(t,op,unit,amount_minor);
    UPDATE private.budgets SET held_minor=held_minor+amount_minor WHERE tenant=t;
    RETURN true;
END $$;
CREATE FUNCTION crm.release_hold(t uuid, op uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE value_minor bigint;
BEGIN
    PERFORM FROM private.tenants WHERE id=t AND NOT suspended FOR SHARE;
    IF NOT FOUND THEN RETURN false; END IF;
    PERFORM FROM private.budgets WHERE tenant=t FOR UPDATE;
    SELECT amount INTO value_minor FROM private.holds WHERE tenant=t AND operation=op;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.journal(tenant,operation,kind,amount) VALUES(t,op,'release',value_minor) ON CONFLICT DO NOTHING;
    IF FOUND THEN UPDATE private.budgets SET held_minor=held_minor-value_minor WHERE tenant=t; END IF;
    RETURN true;
END $$;
CREATE FUNCTION crm.workspace_controls() RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('plan',t.plan,'limit',t.contact_limit,'used',t.contact_count,
        'links',(SELECT jsonb_agg(jsonb_build_object('viewer',viewer,'agent',agent,'active',
                    private.in_scope(l.tenant,viewer,agent,agent_epoch))) FROM private.scope_links l WHERE l.tenant=t.id),
        'requests',(SELECT jsonb_agg(jsonb_build_object('id',id,'mine',requester=p.subject,'approved',approver IS NOT NULL,
                    'records',records,'expires',expires)) FROM private.exports WHERE tenant=t.id AND expires>now()),
        'wallet',CASE WHEN p.capability='workspace_owner' AND p.fresh THEN
        (SELECT jsonb_build_object('currency',currency,'cap',cap_minor::text,'settled',settled_minor::text,
             'held',held_minor::text,'available',(least(cap_minor,settled_minor)-held_minor)::text,
             'entries',(SELECT jsonb_agg(row_to_json(r)) FROM (SELECT kind,amount::text,happened_at FROM private.journal
                         WHERE tenant=t.id ORDER BY happened_at DESC LIMIT 20) r)) FROM private.budgets WHERE tenant=t.id) END)
    FROM private.tenants t JOIN crm.principal() p ON p.tenant=t.id WHERE p.capability IN ('workspace_owner','admin')
$$;
GRANT USAGE ON SCHEMA crm TO of_operator;
GRANT EXECUTE ON FUNCTION crm.propose_policy(uuid,text,int),crm.confirm_policy(uuid,uuid,text,int),
    crm.release_hold(uuid,uuid) TO of_operator;
GRANT EXECUTE ON FUNCTION crm.enquiries(text,text,uuid,text),crm.has_scope(),crm.link_scope(uuid,uuid,boolean),crm.analytics(),crm.opportunity(uuid),
    crm.opportunity_change(uuid,int,text,uuid,bigint),crm.contacts(text,text),crm.contact_detail(text),
    crm.contact_change(text,int,text,text,jsonb,uuid),crm.import_contact(text,text),crm.request_export(text[]),
    crm.export_action(uuid,text),crm.workspace_controls() TO of_api;
COMMIT;

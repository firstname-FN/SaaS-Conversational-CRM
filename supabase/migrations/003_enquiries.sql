-- Local synthetic Phase 1 only. Apply after 002 in a disposable cluster.
BEGIN;
SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '10s';
SET LOCAL ROLE of_guard;
CREATE TABLE private.contacts (
    tenant uuid REFERENCES private.tenants NOT NULL,
    reference text CHECK (reference ~ '^[A-Z0-9][A-Z0-9_-]{0,31}$'),
    label text NOT NULL CHECK (length(label) BETWEEN 1 AND 80),
    PRIMARY KEY (tenant,reference)
);
CREATE TABLE private.enquiries (
    tenant uuid NOT NULL, id uuid NOT NULL DEFAULT gen_random_uuid(),
    sequence_no bigint GENERATED ALWAYS AS IDENTITY,
    reference text NOT NULL, creator uuid NOT NULL, operation uuid NOT NULL,
    assigned uuid NOT NULL, assigned_epoch uuid NOT NULL,
    interest text NOT NULL CHECK (length(interest) BETWEEN 1 AND 160),
    priority text NOT NULL CHECK (priority IN ('normal','high')),
    stage text NOT NULL DEFAULT 'new' CHECK (stage IN ('new','qualified','closed')),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant,id), UNIQUE (tenant,creator,operation), UNIQUE (tenant,sequence_no),
    FOREIGN KEY (tenant,reference) REFERENCES private.contacts,
    FOREIGN KEY (tenant,creator) REFERENCES private.members,
    FOREIGN KEY (tenant,assigned) REFERENCES private.members
);
CREATE INDEX enquiry_owner ON private.enquiries(tenant,assigned,sequence_no);
ALTER TABLE private.contacts ENABLE ROW LEVEL SECURITY;
ALTER TABLE private.contacts FORCE ROW LEVEL SECURITY;
ALTER TABLE private.enquiries ENABLE ROW LEVEL SECURITY;
ALTER TABLE private.enquiries FORCE ROW LEVEL SECURITY;
-- Table access is private even to the API. Definer reads require live scope;
-- there is no delete policy and sales agents cannot insert or change contacts.
CREATE POLICY enquiry_scope ON private.enquiries FOR SELECT TO of_guard USING (EXISTS (
    SELECT FROM crm.principal() p JOIN private.members m USING(tenant,subject)
    WHERE p.tenant=enquiries.tenant AND (p.capability IN ('workspace_owner','admin') OR
        (p.capability='sales_agent' AND p.subject=assigned AND m.epoch=assigned_epoch))));
CREATE POLICY enquiry_intake ON private.enquiries FOR INSERT TO of_guard WITH CHECK (EXISTS (
    SELECT FROM crm.principal() p JOIN private.members m ON m.tenant=p.tenant
    WHERE p.tenant=enquiries.tenant AND p.subject=creator AND p.fresh AND p.capability IN ('workspace_owner','admin')
      AND m.active AND m.subject=assigned AND m.epoch=assigned_epoch AND (m.subject=p.subject OR m.capability='sales_agent')));
CREATE POLICY enquiry_stage ON private.enquiries FOR UPDATE TO of_guard USING (EXISTS (
    SELECT FROM crm.principal() p JOIN private.members m USING(tenant,subject)
    WHERE p.fresh AND p.tenant=enquiries.tenant AND (p.capability IN ('workspace_owner','admin') OR
        (p.capability='sales_agent' AND p.subject=assigned AND m.epoch=assigned_epoch))))
    WITH CHECK (EXISTS (SELECT FROM crm.principal() p JOIN private.members m USING(tenant,subject)
    WHERE p.fresh AND p.tenant=enquiries.tenant AND (p.capability IN ('workspace_owner','admin') OR
        (p.capability='sales_agent' AND p.subject=assigned AND m.epoch=assigned_epoch))));
CREATE POLICY contact_scope ON private.contacts FOR SELECT TO of_guard USING (EXISTS (
    SELECT FROM crm.principal() p WHERE p.tenant=contacts.tenant AND
        (p.capability IN ('workspace_owner','admin') OR EXISTS (
            SELECT FROM private.enquiries e WHERE e.tenant=contacts.tenant AND e.reference=contacts.reference))));
CREATE POLICY contact_intake ON private.contacts FOR INSERT TO of_guard WITH CHECK (EXISTS (
    SELECT FROM crm.principal() p WHERE p.tenant=contacts.tenant AND p.fresh AND p.capability IN ('workspace_owner','admin')));
ALTER TABLE private.events DROP CONSTRAINT events_event_check;
ALTER TABLE private.events ADD CONSTRAINT events_event_check CHECK (event IN (
    'session.started','session.ended','profile.updated','workspace.created','team.invited',
    'team.joined','team.removed','team.cancelled','passkey.added','passkey.removed','session.revoked',
    'enquiry.created','enquiry.qualified','enquiry.closed'));

-- Serialize intake with membership changes. A reused intent can only return its original receipt.
CREATE FUNCTION crm.capture(op uuid, ref text, display_name text, topic text, urgency text, agent uuid)
RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; owner_epoch uuid; receipt uuid;
BEGIN
    SELECT * INTO p FROM crm.principal() WHERE fresh AND capability IN ('workspace_owner','admin');
    IF NOT FOUND THEN RETURN NULL; END IF;
    PERFORM FROM private.tenants WHERE id=p.tenant AND NOT suspended FOR UPDATE;
    IF NOT FOUND THEN RETURN NULL; END IF;
    agent := coalesce(agent,p.subject);
    SELECT m.epoch INTO owner_epoch FROM private.members m WHERE m.tenant=p.tenant
      AND m.subject=agent AND m.active AND (agent=p.subject OR m.capability='sales_agent');
    IF NOT FOUND THEN RETURN NULL; END IF;
    SELECT e.id INTO receipt FROM private.enquiries e JOIN private.contacts c USING(tenant,reference)
      WHERE e.tenant=p.tenant AND e.creator=p.subject AND e.operation=op AND e.reference=ref
        AND c.label=display_name AND e.assigned=agent AND e.interest=topic AND e.priority=urgency;
    IF FOUND THEN RETURN receipt; END IF;
    IF EXISTS (SELECT FROM private.enquiries WHERE tenant=p.tenant AND creator=p.subject AND operation=op)
       OR EXISTS (SELECT FROM private.contacts WHERE tenant=p.tenant AND reference=ref AND label<>display_name)
       THEN RETURN NULL; END IF;
    INSERT INTO private.contacts VALUES(p.tenant,ref,display_name) ON CONFLICT DO NOTHING;
    INSERT INTO private.enquiries(tenant,reference,creator,operation,assigned,assigned_epoch,interest,priority)
      VALUES(p.tenant,ref,p.subject,op,agent,owner_epoch,topic,urgency) RETURNING id INTO receipt;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,'enquiry.created',receipt);
    RETURN receipt;
END $$;

CREATE FUNCTION crm.advance(item uuid, previous text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; next_stage text;
BEGIN
    SELECT * INTO p FROM crm.principal() WHERE fresh AND capability IN ('workspace_owner','admin','sales_agent');
    IF NOT FOUND OR previous NOT IN ('new','qualified') THEN RETURN false; END IF;
    next_stage := CASE previous WHEN 'new' THEN 'qualified' ELSE 'closed' END;
    UPDATE private.enquiries SET stage=next_stage WHERE tenant=p.tenant AND id=item AND stage=previous;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,'enquiry.'||next_stage,item);
    RETURN true;
END $$;

CREATE FUNCTION crm.enquiries(term text, phase text, cursor_id uuid)
RETURNS TABLE(id uuid, reference text, label text, interest text, priority text, stage text,
              assigned uuid, mine boolean, current_owner boolean, created_at timestamptz, sequence_no bigint)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT e.id,e.reference,c.label,e.interest,e.priority,e.stage,e.assigned,e.assigned=p.subject,
           m.active AND m.epoch=e.assigned_epoch,e.created_at,e.sequence_no
    FROM private.enquiries e JOIN private.contacts c USING(tenant,reference)
    JOIN crm.principal() p USING(tenant) JOIN private.members m ON m.tenant=e.tenant AND m.subject=e.assigned
    WHERE (cursor_id IS NULL OR e.sequence_no < (SELECT x.sequence_no FROM private.enquiries x
           WHERE x.tenant=e.tenant AND x.id=cursor_id)) AND (phase IS NULL OR phase=e.stage)
      AND strpos(lower(c.label||' '||e.reference||' '||e.interest),lower(term))>0
    ORDER BY e.sequence_no DESC LIMIT 11
$$;
CREATE FUNCTION crm.pipeline() RETURNS TABLE(stage text,total bigint)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT e.stage,count(*) FROM private.enquiries e GROUP BY e.stage
$$;
GRANT EXECUTE ON FUNCTION crm.capture(uuid,text,text,text,text,uuid),crm.advance(uuid,text),
    crm.enquiries(text,text,uuid),crm.pipeline() TO of_api;
COMMIT;

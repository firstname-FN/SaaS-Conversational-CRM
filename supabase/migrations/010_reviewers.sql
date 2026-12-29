-- Local Phase 1. Pre-assignment rows remain unassigned and cannot be approved.
BEGIN;
SET LOCAL lock_timeout='2s';
SET LOCAL statement_timeout='10s';
SET LOCAL ROLE of_guard;
ALTER TABLE private.exports ADD COLUMN assigned uuid, ADD COLUMN assigned_epoch uuid,
    ADD FOREIGN KEY(tenant,assigned) REFERENCES private.members,
    ADD CHECK(assigned<>requester AND (assigned IS NULL)=(assigned_epoch IS NULL));
ALTER TABLE private.clients ADD COLUMN assigned uuid, ADD COLUMN assigned_epoch uuid,
    ADD FOREIGN KEY(tenant,assigned) REFERENCES private.members,
    ADD CHECK(assigned<>requester AND (assigned IS NULL)=(assigned_epoch IS NULL));
DROP FUNCTION crm.request_export(text[]);
DROP FUNCTION crm.request_client(text,text,text,text,int);
CREATE FUNCTION crm.request_export(refs text[], reviewer_id uuid) RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE reviewer_epoch uuid; p record; snapshot jsonb; receipt uuid;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability='workspace_owner' AND plan='team';
    IF NOT FOUND OR cardinality(refs) NOT BETWEEN 1 AND 10 THEN RETURN NULL; END IF;
    SELECT epoch INTO reviewer_epoch FROM private.members WHERE tenant=p.tenant AND subject=reviewer_id
        AND active AND capability IN ('workspace_owner','admin') AND subject<>p.subject;
    IF NOT FOUND THEN RETURN NULL; END IF;
    DELETE FROM private.exports WHERE tenant=p.tenant AND expires<=now();
    IF (SELECT count(*) FROM private.exports WHERE tenant=p.tenant)>=10 THEN RETURN NULL; END IF;
    SELECT jsonb_object_agg(reference,revision) INTO snapshot FROM private.contacts
       WHERE tenant=p.tenant AND lifecycle='active' AND consent='granted' AND reference=ANY(refs);
    IF (SELECT count(*) FROM jsonb_each(snapshot))<>cardinality(refs) THEN RETURN NULL; END IF;
    INSERT INTO private.exports(tenant,requester,requester_epoch,assigned,assigned_epoch,records) VALUES(p.tenant,p.subject,p.epoch,reviewer_id,reviewer_epoch,snapshot) RETURNING id INTO receipt;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,'export.requested',receipt);
    RETURN receipt;
END $$;
CREATE FUNCTION crm.request_client(k text, title text, permission text, sink text, days int, reviewer_id uuid) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE reviewer_epoch uuid; p record; item uuid;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability='workspace_owner';
    IF NOT FOUND OR days NOT IN (1,7,30) OR (SELECT count(*) FROM private.clients WHERE tenant=p.tenant)>=50
       OR EXISTS(SELECT FROM private.clients WHERE tenant=p.tenant AND lower(label)=lower(title)
                 AND private.client_state(clients) IN ('pending','approved','paused')) THEN RETURN NULL; END IF;
    SELECT epoch INTO reviewer_epoch FROM private.members WHERE tenant=p.tenant AND subject=reviewer_id
        AND active AND capability IN ('workspace_owner','admin') AND subject<>p.subject;
    IF NOT FOUND THEN RETURN NULL; END IF;
    INSERT INTO private.clients(tenant,kind,label,scope,target,requester,requester_epoch,assigned,assigned_epoch,expires)
        VALUES(p.tenant,k,title,permission,sink,p.subject,p.epoch,reviewer_id,reviewer_epoch,now()+days*interval '24 hours') RETURNING id INTO item;
    INSERT INTO private.console_log(tenant,actor,client,outcome) VALUES(p.tenant,p.subject,item,'requested');
    RETURN item;
END $$;
CREATE OR REPLACE FUNCTION crm.export_action(ticket uuid, action text) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; x private.exports; result jsonb:='[]'; note text;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability IN ('workspace_owner','admin') AND plan='team';
    IF NOT FOUND THEN RETURN NULL; END IF;
    SELECT * INTO x FROM private.exports WHERE tenant=p.tenant AND id=ticket AND expires>now()
        AND ((requester=p.subject AND requester_epoch=p.epoch) OR (assigned=p.subject AND assigned_epoch=p.epoch)) FOR UPDATE;
    IF NOT FOUND THEN RETURN NULL; END IF;
    IF action='cancel' THEN note:='export.cancelled';
    ELSE
        IF NOT EXISTS(SELECT FROM private.members WHERE tenant=p.tenant AND subject=x.requester AND active
            AND capability='workspace_owner' AND epoch=x.requester_epoch) THEN RETURN NULL; END IF;
        IF EXISTS(SELECT FROM jsonb_each_text(x.records) r WHERE NOT EXISTS(SELECT FROM private.contacts c
            WHERE c.tenant=p.tenant AND c.reference=r.key AND c.revision=r.value::int AND c.lifecycle='active'
              AND c.consent='granted')) THEN RETURN NULL; END IF;
        IF action='approve' AND x.assigned=p.subject AND x.assigned_epoch=p.epoch AND x.requester<>p.subject AND x.approver IS NULL THEN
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
CREATE OR REPLACE FUNCTION crm.workspace_controls() RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('plan',t.plan,'limit',t.contact_limit,'used',t.contact_count,
        'links',(SELECT jsonb_agg(jsonb_build_object('viewer',viewer,'agent',agent,'active',
                    private.in_scope(l.tenant,viewer,agent,agent_epoch))) FROM private.scope_links l WHERE l.tenant=t.id),
        'reviewers',CASE WHEN p.capability='workspace_owner' THEN coalesce((SELECT jsonb_agg(r) FROM (
            SELECT subject AS id,capability AS role FROM private.members WHERE tenant=p.tenant AND active
              AND subject<>p.subject AND capability IN ('admin','workspace_owner') ORDER BY subject LIMIT 100) r),'[]') END,
        'requests',(SELECT jsonb_agg(jsonb_build_object('id',id,'mine',requester=p.subject,'approved',approver IS NOT NULL,
                    'records',records,'expires',expires)) FROM private.exports x WHERE x.tenant=t.id AND expires>now()
            AND EXISTS(SELECT FROM private.members m WHERE m.tenant=t.id AND m.active AND m.subject=p.subject
                AND ((m.subject=x.requester AND m.epoch=x.requester_epoch) OR (m.subject=x.assigned AND m.epoch=x.assigned_epoch)))),
        'wallet',CASE WHEN p.capability='workspace_owner' AND p.fresh THEN
        (SELECT jsonb_build_object('currency',currency,'cap',cap_minor::text,'settled',settled_minor::text,
             'held',held_minor::text,'available',(least(cap_minor,settled_minor)-held_minor)::text,
             'entries',(SELECT jsonb_agg(row_to_json(r)) FROM (SELECT kind,amount::text,happened_at FROM private.journal
                         WHERE tenant=t.id ORDER BY happened_at DESC LIMIT 20) r)) FROM private.budgets WHERE tenant=t.id) END)
    FROM private.tenants t JOIN crm.principal() p ON p.tenant=t.id WHERE p.capability IN ('workspace_owner','admin')
$$;
CREATE OR REPLACE FUNCTION crm.client_decision(item uuid, expected int, action text, probe text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; c private.clients; status text; note text;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability IN ('workspace_owner','admin');
    IF NOT FOUND THEN RETURN false; END IF;
    SELECT * INTO c FROM private.clients WHERE tenant=p.tenant AND id=item AND revision=expected FOR UPDATE;
    IF NOT FOUND THEN RETURN false; END IF;
    status:=private.client_state(c);
    IF (probe IS NOT NULL)<>(action='test' AND c.kind='key') OR probe NOT IN ('totals:read','pipeline:read') THEN
        RETURN false;
    END IF;
    IF action='approve' AND status='pending' AND c.assigned=p.subject AND c.assigned_epoch=p.epoch AND c.requester<>p.subject THEN
        c.reviewer:=p.subject; c.reviewer_epoch:=p.epoch; c.state:='approved'; note:='approved';
    ELSIF action='pause' AND status='approved' AND c.kind='hook' THEN
        c.state:='paused'; note:='paused';
    ELSIF action='revoke' AND status IN ('pending','approved','paused') THEN
        c.state:='revoked'; note:='revoked';
    ELSIF action='test' AND status='approved' AND c.attempts<10 THEN
        c.attempts:=c.attempts+1;
        note:=CASE WHEN c.kind='key' THEN CASE WHEN probe=c.scope THEN 'scope allowed' ELSE 'scope denied' END WHEN c.target='local-receipt' THEN 'simulated receipt'
                   ELSE 'simulated rejection' END;
    ELSE RETURN false; END IF;
    UPDATE private.clients SET state=c.state,reviewer=c.reviewer,reviewer_epoch=c.reviewer_epoch,
        attempts=c.attempts,revision=revision+1 WHERE tenant=p.tenant AND id=item;
    INSERT INTO private.console_log(tenant,actor,client,outcome) VALUES(p.tenant,p.subject,item,note);
    RETURN true;
END $$;
CREATE OR REPLACE FUNCTION crm.console_state() RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('brand',jsonb_build_object('agency',t.agency_label,'slug',t.preview_slug,'units',t.agency_units,'revision',t.brand_revision),
        'clients',coalesce((SELECT jsonb_agg(r) FROM (
            SELECT c.id,c.kind,c.label,c.scope,c.target,c.expires,c.requester=p.subject AS mine,
                   EXISTS(SELECT FROM private.members m WHERE m.tenant=p.tenant AND m.subject=p.subject AND m.active
                       AND m.subject=c.assigned AND m.epoch=c.assigned_epoch) AS assigned_to_me,
                   c.created+interval '10 minutes' AS deadline,c.revision,c.attempts,private.client_state(c) AS state
            FROM private.clients c WHERE c.tenant=p.tenant ORDER BY c.created DESC,c.id LIMIT 50) r),'[]'),
        'log',coalesce((SELECT jsonb_agg(r) FROM (
            SELECT client,recorded,outcome,sequence_no FROM private.console_log WHERE tenant=p.tenant
            ORDER BY sequence_no DESC LIMIT 100) r),'[]'))
    FROM crm.principal() p JOIN private.tenants t ON t.id=p.tenant WHERE p.capability IN ('workspace_owner','admin')
$$;
REVOKE ALL ON FUNCTION crm.request_export(text[],uuid),crm.request_client(text,text,text,text,int,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION crm.request_export(text[],uuid),crm.request_client(text,text,text,text,int,uuid) TO of_api;
COMMIT;

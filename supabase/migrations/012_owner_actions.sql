-- Direct owner operations in the isolated workspace. No synthetic second signature.
BEGIN;
SET LOCAL lock_timeout='2s';
SET LOCAL statement_timeout='10s';
SET LOCAL ROLE of_guard;
ALTER TABLE private.exports ADD COLUMN owner_direct boolean NOT NULL DEFAULT false;
DROP FUNCTION crm.request_export(text[],uuid);
DROP FUNCTION crm.request_client(text,text,text,text,int,uuid);
ALTER TABLE private.clients DROP CONSTRAINT clients_state_check,
    ADD CHECK(state IN ('pending','approved','active','paused','revoked'));
ALTER TABLE private.console_log DROP CONSTRAINT console_log_outcome_check,
    ADD CHECK(outcome IN ('branding','requested','approved','activated','paused','revoked','simulated receipt',
                          'simulated rejection','scope allowed','scope denied','deleted'));
ALTER POLICY client_requested ON private.clients WITH CHECK (state='active' AND reviewer IS NULL AND assigned IS NULL
    AND EXISTS(SELECT FROM crm.principal() p WHERE p.tenant=clients.tenant AND p.subject=clients.requester
        AND p.fresh AND p.capability='workspace_owner'));
ALTER POLICY client_review ON private.clients USING (EXISTS(SELECT FROM crm.principal() p
    WHERE p.tenant=clients.tenant AND p.subject=clients.requester AND p.fresh AND p.capability='workspace_owner'))
    WITH CHECK(state IN ('active','approved','paused','revoked') AND EXISTS(SELECT FROM crm.principal() p
        WHERE p.tenant=clients.tenant AND p.subject=clients.requester AND p.fresh AND p.capability='workspace_owner'));
ALTER POLICY remove_revoked_key ON private.clients USING (kind='key' AND state='revoked' AND EXISTS(
    SELECT FROM crm.principal() p WHERE p.tenant=clients.tenant AND p.subject=clients.requester
        AND p.fresh AND p.capability='workspace_owner'));
CREATE OR REPLACE FUNCTION crm.prepare_export(refs text[]) RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; snapshot jsonb; receipt uuid;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability='workspace_owner' AND plan='team';
    IF NOT FOUND OR cardinality(refs) NOT BETWEEN 1 AND 10 THEN RETURN NULL; END IF;
    DELETE FROM private.exports WHERE tenant=p.tenant AND expires<=now();
    IF (SELECT count(*) FROM private.exports WHERE tenant=p.tenant)>=10 THEN RETURN NULL; END IF;
    SELECT jsonb_object_agg(reference,revision) INTO snapshot FROM private.contacts
       WHERE tenant=p.tenant AND lifecycle='active' AND consent='granted' AND reference=ANY(refs);
    IF (SELECT count(*) FROM jsonb_each(snapshot))<>cardinality(refs) THEN RETURN NULL; END IF;
    INSERT INTO private.exports(tenant,requester,requester_epoch,owner_direct,records) VALUES(p.tenant,p.subject,p.epoch,true,snapshot) RETURNING id INTO receipt;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,'export.requested',receipt);
    RETURN receipt;
END $$;
CREATE OR REPLACE FUNCTION crm.export_action(ticket uuid, action text) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; x private.exports; result jsonb:='[]'; note text;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability='workspace_owner' AND plan='team';
    IF NOT FOUND THEN RETURN NULL; END IF;
    SELECT * INTO x FROM private.exports WHERE tenant=p.tenant AND id=ticket AND owner_direct AND requester=p.subject AND requester_epoch=p.epoch AND expires>now() FOR UPDATE;
    IF NOT FOUND THEN RETURN NULL; END IF;
    IF action='cancel' THEN note:='export.cancelled';
    ELSE
        IF NOT EXISTS(SELECT FROM private.members WHERE tenant=p.tenant AND subject=x.requester AND active
            AND capability='workspace_owner' AND epoch=x.requester_epoch) THEN RETURN NULL; END IF;
        IF EXISTS(SELECT FROM jsonb_each_text(x.records) r WHERE NOT EXISTS(SELECT FROM private.contacts c
            WHERE c.tenant=p.tenant AND c.reference=r.key AND c.revision=r.value::int AND c.lifecycle='active'
              AND c.consent='granted')) THEN RETURN NULL; END IF;
        IF action='collect' THEN
            SELECT jsonb_agg(jsonb_build_object('reference',reference,'label',label) ORDER BY reference) INTO result
              FROM private.contacts WHERE tenant=p.tenant AND x.records ? reference;
            note:='export.collected';
        ELSE RETURN NULL; END IF;
    END IF;
    DELETE FROM private.exports WHERE tenant=p.tenant AND id=ticket;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,note,ticket);
    RETURN result;
END $$;
CREATE OR REPLACE FUNCTION crm.workspace_controls() RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('plan',t.plan,'limit',t.contact_limit,'used',t.contact_count,
        'links',(SELECT jsonb_agg(jsonb_build_object('viewer',viewer,'agent',agent,'active',
                    private.in_scope(l.tenant,viewer,agent,agent_epoch))) FROM private.scope_links l WHERE l.tenant=t.id),
        'requests',(SELECT jsonb_agg(jsonb_build_object('id',id,
                    'records',records,'expires',expires)) FROM private.exports x JOIN private.members m ON m.tenant=x.tenant AND m.subject=x.requester
            WHERE x.tenant=t.id AND x.owner_direct AND x.requester=p.subject AND m.epoch=x.requester_epoch
            AND p.capability='workspace_owner' AND p.fresh AND x.expires>now()),
        'wallet',CASE WHEN p.capability='workspace_owner' AND p.fresh THEN
        (SELECT jsonb_build_object('currency',currency,'cap',cap_minor::text,'settled',settled_minor::text,
             'held',held_minor::text,'available',(least(cap_minor,settled_minor)-held_minor)::text,
             'entries',(SELECT jsonb_agg(row_to_json(r)) FROM (SELECT kind,amount::text,happened_at FROM private.journal
                         WHERE tenant=t.id ORDER BY happened_at DESC LIMIT 20) r)) FROM private.budgets WHERE tenant=t.id) END)
    FROM private.tenants t JOIN crm.principal() p ON p.tenant=t.id WHERE p.capability IN ('workspace_owner','admin')
$$;
CREATE OR REPLACE FUNCTION crm.activate_client(k text, title text, permission text, sink text, days int) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; item uuid;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability='workspace_owner';
    IF NOT FOUND OR days NOT IN (1,7,30) OR (SELECT count(*) FROM private.clients WHERE tenant=p.tenant)>=50
       OR EXISTS(SELECT FROM private.clients WHERE tenant=p.tenant AND lower(label)=lower(title)
                 AND private.client_state(clients) IN ('pending','approved','active','paused')) THEN RETURN NULL; END IF;
    INSERT INTO private.clients(tenant,kind,label,scope,target,requester,requester_epoch,state,expires)
        VALUES(p.tenant,k,title,permission,sink,p.subject,p.epoch,'active',now()+days*interval '24 hours') RETURNING id INTO item;
    INSERT INTO private.console_log(tenant,actor,client,outcome) VALUES(p.tenant,p.subject,item,'activated');
    RETURN item;
END $$;
CREATE OR REPLACE FUNCTION crm.client_decision(item uuid, expected int, action text, probe text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; c private.clients; status text; note text;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability='workspace_owner';
    IF NOT FOUND THEN RETURN false; END IF;
    SELECT * INTO c FROM private.clients WHERE tenant=p.tenant AND id=item AND revision=expected AND requester=p.subject FOR UPDATE;
    IF NOT FOUND THEN RETURN false; END IF;
    status:=private.client_state(c);
    IF (probe IS NOT NULL)<>(action='test' AND c.kind='key') OR probe NOT IN ('totals:read','pipeline:read') THEN
        RETURN false;
    END IF;
    IF action='pause' AND status IN ('active','approved') AND c.kind='hook' THEN
        c.state:='paused'; note:='paused';
    ELSIF action='revoke' AND status IN ('pending','active','approved','paused') THEN
        c.state:='revoked'; note:='revoked';
    ELSIF action='test' AND status IN ('active','approved') AND c.attempts<10 THEN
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
                   c.revision,c.attempts,private.client_state(c) AS state
            FROM private.clients c WHERE c.tenant=p.tenant ORDER BY c.created DESC,c.id LIMIT 50) r),'[]'),
        'log',coalesce((SELECT jsonb_agg(r) FROM (
            SELECT client,recorded,outcome,sequence_no FROM private.console_log WHERE tenant=p.tenant
            ORDER BY sequence_no DESC LIMIT 100) r),'[]'))
    FROM crm.principal() p JOIN private.tenants t ON t.id=p.tenant WHERE p.capability IN ('workspace_owner','admin')
$$;
ALTER TABLE private.events DROP CONSTRAINT events_event_check;
ALTER TABLE private.events ADD CONSTRAINT events_event_check CHECK(event IN (
    'session.started','session.ended','profile.updated','workspace.created','team.invited',
    'team.joined','team.removed','team.role_changed','team.cancelled','passkey.added','passkey.removed','session.revoked',
    'enquiry.created','enquiry.qualified','enquiry.closed','enquiry.assigned','scope.enabled','scope.disabled',
    'contact.updated','contact.imported','contact.restricted','contact.erased','consent.granted','consent.withdrawn',
    'deal.open','deal.proposal','deal.won','deal.lost','export.requested','export.approved','export.cancelled','export.collected'));
ALTER POLICY edit ON crm.profile
    USING (tenant=(SELECT p.tenant FROM crm.principal() p WHERE p.fresh AND p.capability='workspace_owner'))
    WITH CHECK (tenant=(SELECT p.tenant FROM crm.principal() p WHERE p.fresh AND p.capability='workspace_owner'));
CREATE FUNCTION crm.change_role(person uuid, previous_role text, next_role text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability='workspace_owner';
    IF NOT FOUND OR person=p.subject OR next_role IS NULL OR next_role=previous_role
       OR next_role NOT IN ('admin','supervisor','sales_agent','content_manager','readonly') THEN RETURN false; END IF;
    -- The membership trigger rotates epoch. No previous visibility grant survives.
    UPDATE private.members SET capability=next_role::private.member_role WHERE tenant=p.tenant AND subject=person
        AND active AND capability<>'workspace_owner' AND capability::text=previous_role;
    IF NOT FOUND THEN RETURN false; END IF;
    UPDATE private.sessions SET revoked=true WHERE tenant=p.tenant AND subject=person AND NOT revoked;
    DELETE FROM private.invites WHERE tenant=p.tenant AND inviter=person;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,'team.role_changed',person);
    RETURN true;
END $$;
REVOKE ALL ON FUNCTION crm.change_role(uuid,text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION crm.change_role(uuid,text,text) TO of_api;
CREATE OR REPLACE FUNCTION crm.manage(action text,person uuid,access_role text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; note text;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability IN ('workspace_owner','admin');
    IF NOT FOUND OR person=p.subject THEN RETURN false; END IF;
    IF action='invite' AND (access_role IN ('readonly','sales_agent','content_manager','supervisor')
        OR (access_role='admin' AND p.capability='workspace_owner')) THEN
        IF EXISTS(SELECT FROM private.members WHERE tenant=p.tenant AND subject=person AND (active OR p.capability<>'workspace_owner')) THEN RETURN false; END IF;
        INSERT INTO private.invites(tenant,recipient,inviter,capability)
          VALUES(p.tenant,person,p.subject,access_role::private.member_role)
          ON CONFLICT (tenant,recipient) DO UPDATE SET inviter=excluded.inviter,
              capability=excluded.capability,expires=excluded.expires WHERE private.invites.expires<=now();
        IF NOT FOUND THEN RETURN false; END IF;
        note:='team.invited';
    ELSIF action='cancel' AND p.capability='workspace_owner' THEN
        DELETE FROM private.invites WHERE tenant=p.tenant AND recipient=person;
        IF NOT FOUND THEN RETURN false; END IF;
        note:='team.cancelled';
    ELSIF action='remove' AND p.capability='workspace_owner' THEN
        UPDATE private.members SET active=false WHERE tenant=p.tenant AND subject=person AND active
          AND capability<>'workspace_owner';
        IF NOT FOUND THEN RETURN false; END IF;
        UPDATE private.sessions SET revoked=true WHERE tenant=p.tenant AND subject=person AND NOT revoked;
        DELETE FROM private.invites WHERE tenant=p.tenant AND inviter=person;
        note:='team.removed';
    ELSE RETURN false; END IF;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,note,person);
    RETURN true;
END $$;
CREATE OR REPLACE FUNCTION crm.accept_invite(t uuid,s uuid) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE r private.member_role;
BEGIN
    PERFORM 1 FROM private.tenants WHERE id=t AND NOT suspended FOR UPDATE;
    IF NOT FOUND THEN RETURN false; END IF;
    DELETE FROM private.invites i USING private.members m WHERE i.tenant=t AND i.recipient=s AND i.expires>now()
      AND m.tenant=t AND m.subject=i.inviter AND m.active AND (m.capability='workspace_owner' OR (m.capability='admin' AND i.capability<>'admin'))
      RETURNING i.capability INTO r;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.members(tenant,subject,capability) VALUES(t,s,r) ON CONFLICT(tenant,subject)
      DO UPDATE SET active=true,capability=r WHERE NOT private.members.active;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.events(tenant,subject,event) VALUES(t,s,'team.joined');
    RETURN true;
END $$;
CREATE OR REPLACE FUNCTION crm.link_scope(who uuid, salesperson uuid, enabled boolean) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability='workspace_owner';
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
CREATE OR REPLACE FUNCTION crm.contact_change(ref text, expected int, action text, display_name text, attributes jsonb, proof uuid)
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
    ELSIF action='erase' AND c.lifecycle='restricted' AND NOT c.legal_hold AND p.capability='workspace_owner' THEN
        -- Redact synthetic descriptive fields, retain opaque references and accounting/history.
        UPDATE private.enquiries SET interest='Redacted' WHERE tenant=p.tenant AND reference=ref AND interest<>'Redacted';
        UPDATE private.contacts SET label='Redacted',fields='{}',lifecycle='erased',revision=revision+1
            WHERE tenant=p.tenant AND reference=ref;
        note:='contact.erased';
    ELSE RETURN false; END IF;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,note,c.record_id);
    RETURN true;
END $$;
REVOKE ALL ON FUNCTION crm.prepare_export(text[]),crm.activate_client(text,text,text,text,int) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION crm.prepare_export(text[]),crm.activate_client(text,text,text,text,int) TO of_api;
COMMIT;

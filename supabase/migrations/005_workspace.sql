-- Fresh synthetic workspaces only. No credential, URL, delivery or support channel.
BEGIN;
SET LOCAL lock_timeout='2s';
SET LOCAL statement_timeout='10s';
SET LOCAL ROLE of_guard;
ALTER TABLE private.tenants ADD COLUMN agency_label text NOT NULL DEFAULT ''
    CHECK (agency_label='' OR agency_label ~ '^[A-Za-z0-9][A-Za-z0-9 -]{0,47}$');
ALTER TABLE private.tenants ADD COLUMN preview_slug text NOT NULL DEFAULT ''
    CHECK (preview_slug='' OR preview_slug ~ '^[a-z0-9][a-z0-9-]{0,30}[a-z0-9]$');
-- Reserved labels only, deliberately not foreign keys or routable tenant identifiers.
ALTER TABLE private.tenants ADD COLUMN agency_units text[] NOT NULL DEFAULT '{}' CHECK(cardinality(agency_units)<=8);
ALTER TABLE private.tenants ADD COLUMN brand_revision int NOT NULL DEFAULT 1;
CREATE INDEX report_window ON private.enquiries(tenant,created_at);
CREATE INDEX contact_timeline ON private.enquiries(tenant,reference,sequence_no);

-- Forced policies on the joined tables supply the assignment and linked-team boundaries.
CREATE FUNCTION crm.intake_report() RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT coalesce(jsonb_agg(r ORDER BY r.day,r.priority),'[]') FROM (
      SELECT (e.created_at AT TIME ZONE 'UTC')::date AS day,e.priority,count(*) AS total,
          count(*) FILTER(WHERE stage='new') AS waiting,count(*) FILTER(WHERE stage='qualified') AS qualified,
          count(*) FILTER(WHERE deal='won') AS won
      FROM private.enquiries e JOIN private.contacts c USING(tenant,reference) JOIN crm.principal() p USING(tenant)
      WHERE c.lifecycle='active' AND p.capability IN ('admin','workspace_owner','supervisor','sales_agent')
        AND e.created_at>=(((now() AT TIME ZONE 'UTC')::date-29) AT TIME ZONE 'UTC') AND e.created_at<=now()
      GROUP BY 1,2) r
$$;
CREATE FUNCTION crm.sales_choices() RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT coalesce(jsonb_agg(r.subject ORDER BY r.subject),'[]') FROM (
      SELECT m.subject FROM private.members m JOIN crm.principal() p USING(tenant)
      WHERE m.active AND m.capability='sales_agent' AND (p.capability IN ('workspace_owner','admin')
        OR (p.capability='supervisor' AND private.in_scope(m.tenant,p.subject,m.subject,m.epoch)))
      ORDER BY m.subject LIMIT 100) r
$$;
DROP FUNCTION crm.enquiries(text,text,uuid,text);
CREATE FUNCTION crm.enquiries(term text, phase text, cursor_id uuid, deal_filter text,
    exact_ref text, window_days int, urgency text)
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
    WHERE c.lifecycle='active'
      AND (exact_ref IS NULL OR (p.capability IN ('workspace_owner','admin') AND e.reference=exact_ref))
      AND (urgency IS NULL OR (p.capability<>'readonly' AND e.priority=urgency))
      AND (window_days IS NULL OR (p.capability<>'readonly' AND window_days IN (1,7,30)
         AND e.created_at>=(((now() AT TIME ZONE 'UTC')::date-(window_days-1)) AT TIME ZONE 'UTC') AND e.created_at<=now()))
      AND (cursor_id IS NULL OR e.sequence_no < (SELECT x.sequence_no FROM private.enquiries x
           WHERE x.tenant=e.tenant AND x.id=cursor_id)) AND (phase IS NULL OR phase=e.stage)
      AND (deal_filter IS NULL OR (p.capability<>'readonly' AND e.deal=deal_filter))
      AND (term='' OR (p.capability<>'readonly' AND strpos(lower(c.label||' '||e.reference||' '||e.interest),lower(term))>0))
    ORDER BY e.sequence_no DESC LIMIT 11
$$;

-- Metadata-only access proposals. No verifier exists and the ID cannot authenticate.
CREATE TABLE private.clients(
    tenant uuid NOT NULL, id uuid DEFAULT gen_random_uuid(), kind text NOT NULL CHECK(kind IN ('key','hook')),
    label text NOT NULL CHECK(label ~ '^[A-Za-z0-9][A-Za-z0-9 -]{0,35}$'), scope text NOT NULL,
    target text NOT NULL, created timestamptz NOT NULL DEFAULT now(), expires timestamptz NOT NULL,
    requester uuid NOT NULL, requester_epoch uuid NOT NULL, reviewer uuid, reviewer_epoch uuid,
    state text NOT NULL DEFAULT 'pending' CHECK(state IN ('pending','approved','paused','revoked')),
    revision int NOT NULL DEFAULT 1, attempts int NOT NULL DEFAULT 0 CHECK(attempts BETWEEN 0 AND 10),
    PRIMARY KEY(tenant,id), FOREIGN KEY(tenant,requester) REFERENCES private.members,
    FOREIGN KEY(tenant,reviewer) REFERENCES private.members, CHECK(requester<>reviewer),
    CHECK((kind='key' AND scope IN ('pipeline:read','totals:read') AND target='none') OR
          (kind='hook' AND scope IN ('enquiry.created','deal.won') AND target IN ('local-receipt','local-rejection')))
);
CREATE TABLE private.console_log(
    tenant uuid NOT NULL, actor uuid NOT NULL, client uuid, sequence_no bigint GENERATED ALWAYS AS IDENTITY,
    recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
    outcome text NOT NULL CHECK(outcome IN ('branding','requested','approved','paused','revoked','simulated receipt',
                                            'simulated rejection','scope allowed','scope denied')),
    PRIMARY KEY(tenant,sequence_no), FOREIGN KEY(tenant,actor) REFERENCES private.members,
    FOREIGN KEY(tenant,client) REFERENCES private.clients
);
-- Definer routines still require a live workspace principal on every row.
ALTER TABLE private.clients ENABLE ROW LEVEL SECURITY;
ALTER TABLE private.clients FORCE ROW LEVEL SECURITY;
ALTER TABLE private.console_log ENABLE ROW LEVEL SECURITY;
ALTER TABLE private.console_log FORCE ROW LEVEL SECURITY;
CREATE POLICY client_visible ON private.clients FOR SELECT TO of_guard USING (EXISTS(
    SELECT FROM crm.principal() p WHERE p.tenant=clients.tenant AND p.capability IN ('workspace_owner','admin')));
CREATE POLICY client_requested ON private.clients FOR INSERT TO of_guard WITH CHECK (EXISTS(
    SELECT FROM crm.principal() p WHERE p.tenant=clients.tenant AND p.subject=clients.requester
      AND p.fresh AND p.capability='workspace_owner' AND clients.state='pending' AND clients.reviewer IS NULL));
CREATE POLICY client_review ON private.clients FOR UPDATE TO of_guard USING (EXISTS(
    SELECT FROM crm.principal() p WHERE p.tenant=clients.tenant AND p.fresh AND p.capability IN ('workspace_owner','admin')))
    WITH CHECK (EXISTS(SELECT FROM crm.principal() p WHERE p.tenant=clients.tenant AND p.fresh
      AND p.capability IN ('workspace_owner','admin')) AND (state='revoked' OR reviewer IS NOT NULL));
CREATE POLICY console_visible ON private.console_log FOR SELECT TO of_guard USING (EXISTS(
    SELECT FROM crm.principal() p WHERE p.tenant=console_log.tenant AND p.capability IN ('workspace_owner','admin')));
CREATE POLICY console_append ON private.console_log FOR INSERT TO of_guard WITH CHECK (EXISTS(
    SELECT FROM crm.principal() p WHERE p.tenant=console_log.tenant AND p.subject=console_log.actor
      AND p.fresh AND p.capability IN ('workspace_owner','admin')));
CREATE FUNCTION private.client_state(c private.clients) RETURNS text LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT CASE WHEN c.state='revoked' THEN 'revoked'
      WHEN c.expires<=now() OR (c.state='pending' AND c.created<=now()-interval '10 minutes') THEN 'expired'
      WHEN NOT EXISTS(SELECT FROM private.members WHERE tenant=c.tenant AND subject=c.requester
          AND active AND epoch=c.requester_epoch AND capability='workspace_owner') OR
        (c.reviewer IS NOT NULL AND NOT EXISTS(SELECT FROM private.members WHERE tenant=c.tenant AND subject=c.reviewer
          AND active AND epoch=c.reviewer_epoch AND capability IN ('workspace_owner','admin'))) THEN 'invalidated'
      ELSE c.state END
$$;
CREATE FUNCTION crm.console_state() RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('brand',jsonb_build_object('agency',t.agency_label,'slug',t.preview_slug,'units',t.agency_units,'revision',t.brand_revision),
        'clients',coalesce((SELECT jsonb_agg(r) FROM (
            SELECT c.id,c.kind,c.label,c.scope,c.target,c.expires,c.requester=p.subject AS mine,
                   c.created+interval '10 minutes' AS deadline,c.revision,c.attempts,private.client_state(c) AS state
            FROM private.clients c WHERE c.tenant=p.tenant ORDER BY c.created DESC,c.id LIMIT 50) r),'[]'),
        'log',coalesce((SELECT jsonb_agg(r) FROM (
            SELECT client,recorded,outcome,sequence_no FROM private.console_log WHERE tenant=p.tenant
            ORDER BY sequence_no DESC LIMIT 100) r),'[]'))
    FROM crm.principal() p JOIN private.tenants t ON t.id=p.tenant WHERE p.capability IN ('workspace_owner','admin')
$$;
CREATE FUNCTION crm.brand_edit(expected int, agency text, slug text, units text[]) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability='workspace_owner';
    IF NOT FOUND THEN RETURN false; END IF;
    IF cardinality(units)>8 OR (agency='' AND cardinality(units)>0) OR
       EXISTS(SELECT FROM unnest(units) u WHERE u !~ '^[a-z0-9][a-z0-9-]{0,30}[a-z0-9]$' OR u=slug) OR
       (SELECT count(DISTINCT u) FROM unnest(units) u)<>cardinality(units) THEN RETURN false; END IF;
    UPDATE private.tenants SET agency_label=agency,preview_slug=slug,agency_units=units,brand_revision=brand_revision+1
        WHERE id=p.tenant AND brand_revision=expected;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.console_log(tenant,actor,outcome) VALUES(p.tenant,p.subject,'branding');
    RETURN true;
END $$;
CREATE FUNCTION crm.request_client(k text, title text, permission text, sink text, days int) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; item uuid;
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability='workspace_owner';
    IF NOT FOUND OR days NOT IN (1,7,30) OR (SELECT count(*) FROM private.clients WHERE tenant=p.tenant)>=50
       OR EXISTS(SELECT FROM private.clients WHERE tenant=p.tenant AND lower(label)=lower(title)
                 AND private.client_state(clients) IN ('pending','approved','paused')) THEN RETURN NULL; END IF;
    INSERT INTO private.clients(tenant,kind,label,scope,target,requester,requester_epoch,expires)
        VALUES(p.tenant,k,title,permission,sink,p.subject,p.epoch,now()+days*interval '24 hours') RETURNING id INTO item;
    INSERT INTO private.console_log(tenant,actor,client,outcome) VALUES(p.tenant,p.subject,item,'requested');
    RETURN item;
END $$;
CREATE FUNCTION crm.client_decision(item uuid, expected int, action text, probe text) RETURNS boolean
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
    IF action='approve' AND status='pending' AND c.requester<>p.subject THEN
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

-- Platform-only operational metadata. No profile, member, contact or credential read.
CREATE FUNCTION crm.platform_summary(t uuid) RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('plan',plan,'limit',contact_limit,'used',contact_count,'suspended',suspended,
        'pending',(SELECT jsonb_agg(r) FROM (SELECT id,plan,ceiling,created+interval '10 minutes' AS expires
          FROM private.policy_changes WHERE tenant=t AND approved IS NULL AND created>now()-interval '10 minutes'
          ORDER BY created DESC LIMIT 10) r),
        'budget',(SELECT jsonb_build_object('currency',currency,'cap',cap_minor,'settled',settled_minor,
          'held',held_minor,'available',least(cap_minor,settled_minor)-held_minor,
          'journal_net',(SELECT coalesce(sum(CASE WHEN kind='hold' THEN amount ELSE -amount END),0)
              FROM private.journal WHERE tenant=t)) FROM private.budgets WHERE tenant=t))
        FROM private.tenants WHERE id=t
$$;
GRANT EXECUTE ON FUNCTION crm.platform_summary(uuid) TO of_operator;
GRANT EXECUTE ON FUNCTION crm.console_state(),crm.brand_edit(int,text,text,text[]),crm.sales_choices(),crm.intake_report(),
    crm.request_client(text,text,text,text,int),crm.client_decision(uuid,int,text,text),
    crm.enquiries(text,text,uuid,text,text,int,text) TO of_api;
COMMIT;

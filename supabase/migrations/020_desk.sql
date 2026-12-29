-- AA: only after the opt-in, disposable activation profile. No scheduler or outbound actions.
BEGIN;
SET LOCAL lock_timeout='2s';
SET LOCAL statement_timeout='10s';
DO $$ BEGIN
    IF current_setting('listen_addresses')<>'' OR inet_server_addr() IS NOT NULL OR
       to_regclass('private.binding') IS NULL THEN RAISE EXCEPTION 'Private activation socket required'; END IF;
END $$;
SET LOCAL ROLE of_guard;
CREATE POLICY desk_zone ON crm.profile FOR SELECT TO of_guard USING (tenant=(SELECT tenant FROM crm.principal()));
CREATE TABLE private.desk_config(
    tenant uuid PRIMARY KEY REFERENCES private.tenants,
    version int NOT NULL DEFAULT 1, lanes text[] NOT NULL CHECK(cardinality(lanes) BETWEEN 3 AND 6),
    fields jsonb NOT NULL, pin text NOT NULL CHECK(pin IN ('contacts','enquiries','team','controls'))
);
CREATE TABLE private.desk_member(
    tenant uuid, subject uuid, disabled text[] NOT NULL DEFAULT '{}' CHECK(disabled <@ ARRAY['schedule','complete','move','assign']),
    views jsonb NOT NULL DEFAULT '[]' CHECK(jsonb_array_length(views)<=6),
    PRIMARY KEY(tenant,subject), FOREIGN KEY(tenant,subject) REFERENCES private.members
);
-- One current next action per enquiry. History never contains contact labels, interest or arbitrary notes.
CREATE TABLE private.desk_action(
    tenant uuid, item uuid, version int NOT NULL, lane int NOT NULL DEFAULT 0 CHECK(lane BETWEEN 0 AND 5),
    task text CHECK(task IN ('Call','Email','Review','Prepare quote','Check documents')),
    due date, urgent boolean NOT NULL DEFAULT false, done timestamptz,
    PRIMARY KEY(tenant,item), FOREIGN KEY(tenant,item) REFERENCES private.enquiries,
    CHECK((due IS NULL)=(task IS NULL))
);
CREATE TABLE private.desk_history(
    tenant uuid, actor uuid, item uuid, target uuid, action text NOT NULL, recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
    task text, due date, lane int, version int NOT NULL,
    FOREIGN KEY(tenant,actor) REFERENCES private.members, FOREIGN KEY(tenant,target) REFERENCES private.members,
    FOREIGN KEY(tenant,item) REFERENCES private.enquiries
);
CREATE INDEX desk_history_item ON private.desk_history(tenant,item,version DESC);
DO $$ DECLARE rel text; BEGIN
    FOREACH rel IN ARRAY ARRAY['desk_config','desk_member','desk_action','desk_history'] LOOP
        EXECUTE format('ALTER TABLE private.%I ENABLE ROW LEVEL SECURITY',rel);
        EXECUTE format('ALTER TABLE private.%I FORCE ROW LEVEL SECURITY',rel);
        EXECUTE format('CREATE POLICY scoped_read ON private.%I FOR SELECT TO of_guard USING(tenant=(SELECT tenant FROM crm.principal()))',rel);
        EXECUTE format('CREATE POLICY scoped_insert ON private.%I FOR INSERT TO of_guard WITH CHECK(tenant=(SELECT tenant FROM crm.principal() WHERE fresh))',rel);
        IF rel<>'desk_history' THEN
            EXECUTE format('CREATE POLICY scoped_update ON private.%I FOR UPDATE TO of_guard USING(tenant=(SELECT tenant FROM crm.principal() WHERE fresh))',rel);
        END IF;
    END LOOP;
END $$;
CREATE FUNCTION private.desk_rights(t uuid,person uuid) RETURNS text[] LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT ARRAY(SELECT k FROM private.members m CROSS JOIN unnest(ARRAY['schedule','complete','move','assign']) k
      WHERE m.tenant=t AND m.subject=person AND m.active AND m.capability IN ('workspace_owner','admin','supervisor','sales_agent')
        AND (k<>'assign' OR m.capability<>'sales_agent') AND (m.capability='workspace_owner' OR NOT EXISTS(
            SELECT FROM private.desk_member d WHERE d.tenant=t AND d.subject=person AND k=ANY(d.disabled))))
$$;
CREATE FUNCTION crm.desk_meta() RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('version',coalesce(c.version,0),'lanes',coalesce(c.lanes,ARRAY['Intake','Contacted','Decision']),
      'fields',CASE WHEN p.capability IN ('workspace_owner','admin') THEN coalesce(c.fields,'{}') ELSE '{}'::jsonb END,
      'pin',coalesce(c.pin,'contacts'),'rights',private.desk_rights(p.tenant,p.subject),
      'views',coalesce(d.views,'[]'),'today',(now() AT TIME ZONE w.zone)::date,
      'members',CASE WHEN p.capability='workspace_owner' AND p.fresh THEN coalesce((
        SELECT jsonb_agg(jsonb_build_object('id',m.subject,'role',m.capability,'rights',private.desk_rights(m.tenant,m.subject),
            'epoch',m.epoch) ORDER BY m.subject)
          FROM private.members m WHERE m.tenant=p.tenant AND m.active AND m.capability IN ('admin','supervisor','sales_agent')),'[]') END)
    FROM crm.principal() p JOIN crm.profile w USING(tenant) LEFT JOIN private.desk_config c USING(tenant)
    LEFT JOIN private.desk_member d ON d.tenant=p.tenant AND d.subject=p.subject
    WHERE p.capability IN ('workspace_owner','admin','sales_agent','supervisor')
$$;

-- Existing enquiry and contact RLS is the source both for drill-downs and their counts.
CREATE FUNCTION crm.desk_queue(bucket text,selected_lane int,only_high boolean,person uuid,skip_rows int)
RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
WITH me AS (SELECT p.*,(now() AT TIME ZONE w.zone)::date today FROM crm.principal() p JOIN crm.profile w USING(tenant)
    WHERE p.capability IN ('workspace_owner','admin','sales_agent','supervisor')),
all_rows AS MATERIALIZED (
    SELECT e.id,e.reference,c.label,e.interest,e.revision,e.stage,e.assigned,e.assigned=p.subject mine,
      m.active AND m.epoch=e.assigned_epoch valid,e.sequence_no,e.deal,
      coalesce(a.version,0) version,coalesce(a.lane,0) lane,a.task,a.due,a.done,CASE WHEN a.task IS NULL THEN e.priority='high' ELSE a.urgent END urgent,
      CASE WHEN a.done IS NOT NULL THEN 'done' WHEN a.due IS NULL THEN 'unscheduled'
           WHEN a.due<p.today THEN 'overdue' WHEN a.due=p.today THEN 'today' ELSE 'upcoming' END bucket
    FROM me p JOIN private.enquiries e ON e.tenant=p.tenant
    JOIN private.contacts c ON c.tenant=e.tenant AND c.reference=e.reference AND c.lifecycle='active'
    JOIN private.members m ON m.tenant=e.tenant AND m.subject=e.assigned
    LEFT JOIN private.desk_action a ON a.tenant=e.tenant AND a.item=e.id
    ),
filtered AS MATERIALIZED (SELECT * FROM all_rows r WHERE (stage<>'closed' OR task IS NOT NULL) AND ($2 IS NULL OR r.lane=$2) AND (NOT $3 OR urgent)
    AND ($4 IS NULL OR assigned=$4)),
chosen AS MATERIALIZED (SELECT * FROM filtered r WHERE $1='all' OR r.bucket=$1 OR ($1='open' AND r.bucket<>'done')),
page AS (SELECT * FROM chosen ORDER BY done NULLS FIRST,due NULLS LAST,urgent DESC,sequence_no DESC LIMIT 8 OFFSET $5)
SELECT jsonb_build_object('total',(SELECT count(*) FROM chosen),
    'counts',(SELECT jsonb_object_agg(k,n) FROM (SELECT r.bucket k,count(*) n FROM filtered r GROUP BY r.bucket) x),
    'team',CASE WHEN p.capability<>'sales_agent' AND EXISTS(SELECT FROM private.binding b WHERE b.tenant=p.tenant AND b.policy->'modules' ? 'Reports')
       THEN (SELECT jsonb_agg(to_jsonb(g) ORDER BY g.late DESC,g.assigned) FROM (
         SELECT assigned,assigned=p.subject mine,count(*) FILTER(WHERE r.bucket<>'done' AND (stage<>'closed' OR task IS NOT NULL)) pending,count(*) FILTER(WHERE r.bucket='overdue') late,
           count(*) FILTER(WHERE r.bucket='done') completed,count(*) FILTER(WHERE deal='won') won
         FROM all_rows r GROUP BY assigned) g) END,
    'rows',coalesce((SELECT jsonb_agg(to_jsonb(r)-'sequence_no'||jsonb_build_object('history',(
        SELECT jsonb_agg(to_jsonb(z) ORDER BY z.version DESC) FROM (SELECT action,task,due,recorded,version
        FROM private.desk_history h WHERE h.tenant=p.tenant AND h.item=r.id ORDER BY version DESC LIMIT 5) z))
        ORDER BY done NULLS FIRST,due NULLS LAST,urgent DESC,sequence_no DESC) FROM page r),'[]')) FROM me p
$$;

CREATE FUNCTION crm.desk_change(b jsonb) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; meta jsonb; op text:=b->>'op'; target uuid:=(b->>'member')::uuid; key_id uuid:=(b->>'id')::uuid;
    cfg int; lanes text[]; entry private.desk_action; previous int; due_day date; disabled_keys text[];
BEGIN
    SELECT * INTO p FROM private.actor() WHERE capability IN ('workspace_owner','admin','sales_agent','supervisor');
    IF NOT FOUND OR private.mode(p.tenant) NOT IN ('trial','current') THEN RETURN false; END IF;
    meta:=crm.desk_meta(); cfg:=(meta->>'version')::int;
    IF cfg IS DISTINCT FROM (b->>'config')::int THEN RETURN false; END IF;
    IF op='configure' OR op='access' THEN
        IF p.capability<>'workspace_owner' THEN RETURN false; END IF;
        IF op='access' THEN
            IF NOT EXISTS(SELECT FROM private.members m WHERE m.tenant=p.tenant AND m.subject=target AND m.active
                AND m.epoch=(b->>'epoch')::uuid AND m.capability IN ('sales_agent','supervisor','admin')) THEN RETURN false; END IF;
            disabled_keys:=ARRAY(SELECT jsonb_array_elements_text(b->'disabled'));
            INSERT INTO private.desk_member(tenant,subject,disabled) VALUES(p.tenant,target,disabled_keys)
                ON CONFLICT(tenant,subject) DO UPDATE SET disabled=excluded.disabled;
            UPDATE private.sessions SET revoked=true WHERE tenant=p.tenant AND subject=target;
            b:=meta;
        END IF;
        lanes:=ARRAY(SELECT jsonb_array_elements_text(b->'lanes'));
        IF cardinality(lanes)<jsonb_array_length(meta->'lanes') THEN RETURN false; END IF;
        INSERT INTO private.desk_config VALUES(p.tenant,cfg+1,lanes,b->'fields',b->>'pin')
            ON CONFLICT(tenant) DO UPDATE SET version=excluded.version,lanes=excluded.lanes,fields=excluded.fields,pin=excluded.pin;
    ELSIF op='views' THEN
        IF EXISTS(SELECT FROM jsonb_array_elements(b->'views') v WHERE (v->>'lane')::int>=jsonb_array_length(meta->'lanes')) THEN RETURN false; END IF;
        IF (b->'previous') IS DISTINCT FROM (meta->'views') THEN RETURN false; END IF;
        INSERT INTO private.desk_member(tenant,subject,views) VALUES(p.tenant,p.subject,b->'views')
            ON CONFLICT(tenant,subject) DO UPDATE SET views=excluded.views;
    ELSE
        IF NOT (meta->'rights' ? op) OR op NOT IN ('schedule','move','complete') THEN RETURN false; END IF;
        PERFORM FROM private.enquiries e JOIN private.contacts c USING(tenant,reference)
            WHERE e.tenant=p.tenant AND e.id=key_id AND c.lifecycle='active' AND e.revision=(b->>'revision')::int
              AND (op='complete' OR e.stage<>'closed');
        IF NOT FOUND THEN RETURN false; END IF;
        SELECT * INTO entry FROM private.desk_action WHERE tenant=p.tenant AND item=key_id FOR UPDATE;
        previous:=coalesce(entry.version,0);
        IF previous IS DISTINCT FROM (b->>'version')::int THEN RETURN false; END IF;
        IF op='schedule' THEN
            due_day:=(b->>'due')::date;
            IF due_day NOT BETWEEN (meta->>'today')::date-365 AND (meta->>'today')::date+730 THEN RETURN false; END IF;
            entry.task:=b->>'task'; entry.due:=due_day; entry.urgent:=(b->>'urgent')::boolean; entry.done:=NULL;
        ELSIF op='complete' THEN
            IF entry.task IS NULL OR entry.done IS NOT NULL THEN RETURN false; END IF;
            entry.done:=clock_timestamp();
        ELSE
            IF (b->>'lane')::int>=jsonb_array_length(meta->'lanes') THEN RETURN false; END IF;
            entry.lane:=(b->>'lane')::int;
        END IF;
        INSERT INTO private.desk_action VALUES(p.tenant,key_id,previous+1,coalesce(entry.lane,0),entry.task,
            entry.due,coalesce(entry.urgent,false),entry.done) ON CONFLICT(tenant,item) DO UPDATE SET
            version=excluded.version,lane=excluded.lane,task=excluded.task,due=excluded.due,urgent=excluded.urgent,done=excluded.done;
    END IF;
    INSERT INTO private.desk_history(tenant,actor,item,target,action,task,due,lane,version)
        VALUES(p.tenant,p.subject,key_id,target,op,entry.task,entry.due,entry.lane,coalesce(previous,cfg)+1);
    RETURN true;
END $$;

-- Also cover the pre-existing deal reassignment endpoint, not just dashboard controls.
CREATE FUNCTION private.desk_assignment() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF NOT EXISTS(SELECT FROM crm.principal() p WHERE p.tenant=NEW.tenant AND p.fresh AND
        ((TG_OP='INSERT' AND NEW.assigned=p.subject) OR 'assign'=ANY(private.desk_rights(p.tenant,p.subject)))) THEN RAISE EXCEPTION USING ERRCODE='P4101'; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER enforce_desk_assignment BEFORE INSERT OR UPDATE OF assigned ON private.enquiries
    FOR EACH ROW EXECUTE FUNCTION private.desk_assignment();
CREATE FUNCTION private.desk_fields() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE field record;
BEGIN
    FOR field IN SELECT f.value kind,v.value content FROM private.desk_config c,
        jsonb_each_text(c.fields) f,jsonb_each_text(NEW.fields) v WHERE c.tenant=NEW.tenant AND lower(f.key)=lower(v.key)
    LOOP
        IF field.kind='number' AND field.content !~ '^[0-9]{1,12}([.][0-9]{1,2})?$' THEN RAISE EXCEPTION USING ERRCODE='P4101'; END IF;
        IF field.kind='date' AND (field.content !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' OR field.content::date IS NULL) THEN
            RAISE EXCEPTION USING ERRCODE='P4101'; END IF;
    END LOOP;
    RETURN NEW;
EXCEPTION WHEN data_exception THEN RAISE EXCEPTION USING ERRCODE='P4101';
END $$;
CREATE TRIGGER validate_desk_fields BEFORE UPDATE OF fields ON private.contacts FOR EACH ROW EXECUTE FUNCTION private.desk_fields();
GRANT EXECUTE ON FUNCTION crm.desk_meta(),crm.desk_queue(text,int,boolean,uuid,int),crm.desk_change(jsonb) TO of_api;
COMMIT;

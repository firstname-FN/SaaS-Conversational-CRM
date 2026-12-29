-- Disposable operator rehearsal only. Deliberately excluded from managed assembly.
BEGIN;
SET LOCAL lock_timeout='2s';
SET LOCAL statement_timeout='10s';
DO $$ BEGIN
    IF current_setting('listen_addresses')<>'' OR inet_server_addr() IS NOT NULL THEN
        RAISE EXCEPTION 'Private socket only';
    END IF;
END $$;
CREATE ROLE of_case_auth LOGIN NOINHERIT CONNECTION LIMIT 2;
CREATE ROLE of_case_api LOGIN NOINHERIT CONNECTION LIMIT 4;
CREATE SCHEMA casework AUTHORIZATION of_guard;
SET LOCAL ROLE of_guard;
REVOKE ALL ON SCHEMA casework FROM PUBLIC;

-- No browser directory or provisioning path. Each fixture authorization names
-- exactly one requester, two independent reviewers and one synthetic tenant.
CREATE TABLE private.case_staff (
    actor uuid PRIMARY KEY, badge text NOT NULL UNIQUE CHECK(badge ~ '^OP-[0-9]{4}$'),
    enabled boolean NOT NULL DEFAULT true, epoch uuid NOT NULL DEFAULT gen_random_uuid()
);
CREATE TRIGGER case_staff_epoch BEFORE UPDATE OF enabled ON private.case_staff
    FOR EACH ROW EXECUTE FUNCTION private.rotate_epoch();
CREATE TABLE private.case_file (
    id uuid PRIMARY KEY, tenant uuid NOT NULL REFERENCES private.tenants,
    workspace_alias text NOT NULL CHECK(workspace_alias ~ '^[A-Za-z0-9 -]{1,40}$'),
    code text NOT NULL UNIQUE CHECK(code ~ '^Q-[0-9]{6}$'),
    requester uuid NOT NULL REFERENCES private.case_staff,
    reviewer_a uuid NOT NULL REFERENCES private.case_staff,
    reviewer_b uuid NOT NULL REFERENCES private.case_staff,
    CHECK(requester<>reviewer_a AND requester<>reviewer_b AND reviewer_a<>reviewer_b),
    phase text NOT NULL DEFAULT 'draft' CHECK(phase IN ('draft','pending','active','ended','denied','expired','revoked')),
    generation uuid NOT NULL DEFAULT gen_random_uuid(),
    revision int NOT NULL DEFAULT 1, first_vote uuid, owner_view uuid,
    deadline timestamptz NOT NULL DEFAULT clock_timestamp()+interval '30 minutes',
    CHECK(first_vote IS NULL OR first_vote IN (reviewer_a,reviewer_b)),
    CHECK(phase NOT IN ('pending','active') OR owner_view IS NOT NULL),
    CHECK(phase<>'active' OR first_vote IS NOT NULL)
);
CREATE FUNCTION private.fixed_case() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    RAISE EXCEPTION 'Create a new case for scope changes';
END $$;
CREATE TRIGGER freeze_scope BEFORE UPDATE OF id,tenant,workspace_alias,code,requester,reviewer_a,reviewer_b
    ON private.case_file FOR EACH ROW EXECUTE FUNCTION private.fixed_case();
CREATE INDEX case_due ON private.case_file(deadline) WHERE phase IN ('draft','pending','active');
CREATE TABLE private.case_session (
    verifier bytea PRIMARY KEY CHECK(octet_length(verifier)=32),
    nonce uuid NOT NULL UNIQUE, view_id uuid NOT NULL UNIQUE DEFAULT gen_random_uuid(),
    ticket uuid NOT NULL REFERENCES private.case_file, actor uuid NOT NULL REFERENCES private.case_staff,
    proof timestamptz NOT NULL, staff_epoch uuid NOT NULL, case_generation uuid NOT NULL
);
CREATE TABLE private.case_audit (
    seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket uuid NOT NULL REFERENCES private.case_file, actor uuid REFERENCES private.case_staff,
    event text NOT NULL CHECK(event IN ('requested','approved','activated','denied','ended','expired','revoked','read','refused')),
    revision integer NOT NULL, recorded timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX case_history ON private.case_audit(ticket,seq);
-- Only fixed definer functions have table rights. No application update/delete
-- policy exists on the session, staff or history tables.
DO $$ DECLARE rel text;
BEGIN
    FOREACH rel IN ARRAY ARRAY['case_staff','case_file','case_session','case_audit'] LOOP
        EXECUTE format('ALTER TABLE private.%I ENABLE ROW LEVEL SECURITY',rel);
        EXECUTE format('ALTER TABLE private.%I FORCE ROW LEVEL SECURITY',rel);
        EXECUTE format('CREATE POLICY guarded_read ON private.%I FOR SELECT TO of_guard USING (true)',rel);
    END LOOP;
END $$;
CREATE POLICY bind_session ON private.case_session FOR INSERT TO of_guard WITH CHECK(session_user='of_case_auth');
CREATE POLICY update_case ON private.case_file FOR UPDATE TO of_guard USING(true) WITH CHECK(true);
CREATE POLICY append_history ON private.case_audit FOR INSERT TO of_guard WITH CHECK(true);
-- Restrict even the aggregate query to the current case and tenant. Neither
-- case login has usage on private, access to crm, or membership in of_operator.
CREATE POLICY case_projection ON private.work FOR SELECT TO of_guard USING (
    session_user='of_case_api' AND tenant::text=current_setting('casework.tenant',true));

CREATE FUNCTION private.revoke_cases() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE t uuid; person uuid;
BEGIN
    IF TG_TABLE_NAME='tenants' THEN t:=NEW.id; ELSE person:=NEW.actor; END IF;
    WITH changed AS (
        UPDATE private.case_file SET phase='revoked',revision=revision+1
        WHERE phase IN ('draft','pending','active') AND (tenant=t OR person IN (requester,reviewer_a,reviewer_b))
        RETURNING id,revision
    ) INSERT INTO private.case_audit(ticket,event,revision) SELECT id,'revoked',revision FROM changed;
    -- Never reactivate restored sessions, even on a previously closed case.
    IF t IS NOT NULL THEN
        UPDATE private.case_file SET generation=gen_random_uuid() WHERE tenant=t;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER case_suspension AFTER UPDATE OF suspended ON private.tenants FOR EACH ROW
    WHEN(NEW.suspended) EXECUTE FUNCTION private.revoke_cases();
CREATE TRIGGER case_removal AFTER UPDATE OF enabled ON private.case_staff FOR EACH ROW
    WHEN(NOT NEW.enabled) EXECUTE FUNCTION private.revoke_cases();

CREATE FUNCTION casework.bind_case(t uuid, item uuid, person uuid, assertion uuid, digest bytea, verified timestamptz)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    INSERT INTO private.case_session(verifier,nonce,ticket,actor,proof,staff_epoch,case_generation)
        SELECT digest,assertion,c.id,person,verified,s.epoch,c.generation FROM private.case_file c
        JOIN private.tenants w ON w.id=c.tenant JOIN private.case_staff s ON s.actor=person
        WHERE c.id=item AND c.tenant=t AND NOT w.suspended AND s.enabled
          AND person IN (c.requester,c.reviewer_a,c.reviewer_b)
          AND verified BETWEEN clock_timestamp()-interval '2 minutes' AND clock_timestamp()
        ON CONFLICT DO NOTHING;
    RETURN FOUND;
END $$;

-- Background materialization is not the authorization clock. Every action
-- checks expiry again after obtaining the case lock, even after a restart.
CREATE FUNCTION casework.expire_cases() RETURNS integer LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE count_expired int;
BEGIN
    WITH due AS (
        SELECT id FROM private.case_file WHERE phase IN ('draft','pending','active') AND deadline<=clock_timestamp()
        ORDER BY deadline LIMIT 50 FOR UPDATE SKIP LOCKED
    ), changed AS (
        UPDATE private.case_file c SET phase='expired',revision=revision+1 FROM due WHERE c.id=due.id
        RETURNING c.id,c.revision
    ) INSERT INTO private.case_audit(ticket,event,revision) SELECT id,'expired',revision FROM changed;
    GET DIAGNOSTICS count_expired=ROW_COUNT;
    RETURN count_expired;
END $$;

CREATE FUNCTION casework.act(digest bytea, expected_view uuid, expected_revision int, command text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE s private.case_session; c private.case_file; badge text; workspace text; owner_badge text;
    at_time timestamptz; action text; owner boolean; can_vote boolean; metrics jsonb; history jsonb;
BEGIN
    SELECT * INTO s FROM private.case_session WHERE verifier=digest;
    IF NOT FOUND THEN RETURN NULL; END IF;
    SELECT * INTO c FROM private.case_file WHERE id=s.ticket FOR UPDATE;
    at_time:=clock_timestamp();
    IF c.phase IN ('draft','pending','active') AND c.deadline<=at_time THEN
        UPDATE private.case_file SET phase='expired',revision=revision+1 WHERE id=c.id RETURNING * INTO c;
        INSERT INTO private.case_audit(ticket,event,revision) VALUES(c.id,'expired',c.revision);
    END IF;
    SELECT a.badge,c.workspace_alias,o.badge INTO badge,workspace,owner_badge FROM private.case_staff a
        JOIN private.case_staff o ON o.actor=c.requester JOIN private.tenants t ON t.id=c.tenant
        WHERE a.actor=s.actor AND a.enabled AND a.epoch=s.staff_epoch AND NOT t.suspended
          AND c.generation=s.case_generation AND s.actor IN (c.requester,c.reviewer_a,c.reviewer_b);
    IF NOT FOUND OR s.proof+interval '30 minutes'<=at_time THEN RETURN NULL; END IF;
    owner:=s.actor=c.requester;
    can_vote:=NOT owner AND s.actor IN (c.reviewer_a,c.reviewer_b) AND c.first_vote IS DISTINCT FROM s.actor;
    IF command IS DISTINCT FROM 'state' THEN
        IF s.view_id IS DISTINCT FROM expected_view OR c.revision IS DISTINCT FROM expected_revision THEN
            action:='refused';
        ELSIF command='end' AND (c.phase IN ('pending','active') OR (owner AND c.phase='draft')) THEN
            action:='ended';
        ELSIF command='read' AND owner AND c.phase='active' AND c.owner_view=s.view_id THEN
            PERFORM set_config('casework.tenant',c.tenant::text,true);
            SELECT jsonb_build_object('waiting',count(*) FILTER(WHERE state='pending'),
                'leased',count(*) FILTER(WHERE state='leased'),'dead',count(*) FILTER(WHERE state='dead'),
                'oldest',coalesce(greatest(0,extract(epoch FROM clock_timestamp()-min(created)
                    FILTER(WHERE state IN ('pending','leased')))::int),0)) INTO metrics
            FROM private.work WHERE tenant=c.tenant AND state IN ('pending','leased','dead');
            IF clock_timestamp()>=c.deadline THEN metrics:=NULL; action:='refused'; ELSE action:='read'; END IF;
        ELSIF s.proof+interval '5 minutes'<=at_time THEN action:='refused';
        ELSIF command='request' AND owner AND c.phase='draft' THEN
            c.phase:='pending'; c.owner_view:=s.view_id; c.deadline:=at_time+interval '5 minutes'; action:='requested';
        ELSIF command='deny' AND can_vote AND c.phase='pending' THEN action:='denied';
        ELSIF command='approve' AND can_vote AND c.phase='pending' THEN
            IF c.first_vote IS NULL THEN c.first_vote:=s.actor; action:='approved';
            ELSE c.phase:='active'; c.deadline:=at_time+interval '15 minutes'; action:='activated'; END IF;
        ELSE action:='refused'; END IF;
        IF action NOT IN ('read','refused') THEN
            IF action IN ('ended','denied') THEN c.phase:=action; END IF;
            UPDATE private.case_file SET phase=c.phase,owner_view=c.owner_view,first_vote=c.first_vote,
                deadline=c.deadline,revision=revision+1 WHERE id=c.id RETURNING * INTO c;
        END IF;
        INSERT INTO private.case_audit(ticket,actor,event,revision) VALUES(c.id,s.actor,action,c.revision);
        IF action='refused' THEN RETURN '{"conflict":true}'::jsonb; END IF;
    END IF;
    SELECT jsonb_agg(r ORDER BY r.seq DESC) INTO history FROM (
        SELECT h.seq,h.event,h.recorded,a.badge FROM private.case_audit h LEFT JOIN private.case_staff a ON a.actor=h.actor
        WHERE h.ticket=c.id ORDER BY h.seq DESC LIMIT 20) r;
    RETURN jsonb_build_object('code',c.code,'workspace',workspace,'actor',badge,'requester',owner_badge,
        'phase',c.phase,'revision',c.revision,'view',s.view_id,'deadline',c.deadline,'now',clock_timestamp(),
        'sessionEnd',s.proof+interval '30 minutes','fresh',s.proof+interval '5 minutes'>at_time,'canVote',can_vote AND c.phase='pending' AND c.first_vote IS DISTINCT FROM s.actor,
        'canRead',owner AND c.phase='active' AND c.owner_view=s.view_id,
        'votes',(SELECT count(*) FROM private.case_audit WHERE ticket=c.id AND event IN ('approved','activated')),
        'history',coalesce(history,'[]'::jsonb),'metrics',metrics);
END $$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA casework FROM PUBLIC;
GRANT USAGE ON SCHEMA casework TO of_case_auth,of_case_api;
GRANT EXECUTE ON FUNCTION casework.bind_case(uuid,uuid,uuid,uuid,bytea,timestamptz) TO of_case_auth;
GRANT EXECUTE ON FUNCTION casework.act(bytea,uuid,int,text),casework.expire_cases() TO of_case_api;
COMMIT;

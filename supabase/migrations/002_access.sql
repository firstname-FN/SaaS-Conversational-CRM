-- Phase 1 local continuation. Apply after 001 only in the disposable test cluster.
BEGIN;
SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '10s';
SET LOCAL ROLE of_guard;
ALTER TABLE private.events DROP CONSTRAINT events_event_check;
ALTER TABLE private.events ADD CONSTRAINT events_event_check CHECK (event IN (
    'session.started','session.ended','profile.updated','workspace.created','team.invited',
    'team.joined','team.removed','team.cancelled','passkey.added','passkey.removed','session.revoked'));
ALTER TABLE private.events ADD COLUMN target uuid;
CREATE INDEX event_actor_time ON private.events(tenant,subject,happened_at DESC);
CREATE TABLE private.invites (
    tenant uuid NOT NULL, recipient uuid NOT NULL, inviter uuid NOT NULL,
    capability private.member_role NOT NULL CHECK(capability <> 'workspace_owner'),
    expires timestamptz NOT NULL DEFAULT now()+interval '24 hours',
    PRIMARY KEY (tenant,recipient), CHECK (recipient<>inviter),
    FOREIGN KEY (tenant,inviter) REFERENCES private.members
);
CREATE TABLE private.passkeys (
    credential bytea PRIMARY KEY, material bytea NOT NULL, counter bigint NOT NULL,
    handle uuid UNIQUE NOT NULL, tenant uuid NOT NULL, subject uuid NOT NULL, epoch uuid NOT NULL,
    added timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (tenant,subject) REFERENCES private.members
);
CREATE INDEX passkey_owner ON private.passkeys(tenant,subject);
CREATE TABLE private.ceremonies (
    binding bytea PRIMARY KEY, challenge text NOT NULL, registration uuid, owner_view uuid,
    expires timestamptz NOT NULL DEFAULT now()+interval '2 minutes'
);
CREATE TABLE private.admission (
    purpose text PRIMARY KEY, bucket timestamptz NOT NULL, attempts int NOT NULL
);
-- Shared admission for the identity endpoints. Bounded rows, no client-provided identifiers.
CREATE FUNCTION crm.admit(action text) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE slot timestamptz := date_trunc('minute',clock_timestamp()); used int;
BEGIN
    IF action NOT IN ('start','finish','exchange') THEN RETURN false; END IF;
    INSERT INTO private.admission VALUES(action,slot,1)
      ON CONFLICT(purpose) DO UPDATE SET bucket=slot,
         attempts=CASE WHEN private.admission.bucket=slot THEN least(private.admission.attempts+1,61) ELSE 1 END
      RETURNING attempts INTO used;
    RETURN used<=60;
END $$;

-- The adapter, not a browser field, supplies the signed tenant and subject.
CREATE POLICY provision ON crm.profile FOR INSERT TO of_guard WITH CHECK (true);
CREATE FUNCTION crm.provision(t uuid,s uuid,label text,color text,tz text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    INSERT INTO private.tenants(id) VALUES(t) ON CONFLICT DO NOTHING;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.members(tenant,subject,capability) VALUES(t,s,'workspace_owner');
    INSERT INTO crm.profile(tenant,name,accent,zone) VALUES(t,label,color,tz);
    INSERT INTO private.events(tenant,subject,event) VALUES(t,s,'workspace.created');
    RETURN true;
END $$;

CREATE FUNCTION private.keep_owner() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF OLD.capability='workspace_owner' AND OLD.active AND
       (TG_OP='DELETE' OR NOT NEW.active OR NEW.capability<>'workspace_owner' OR NEW.tenant<>OLD.tenant) THEN
        PERFORM 1 FROM private.tenants WHERE id=OLD.tenant FOR UPDATE;
        IF NOT EXISTS (SELECT FROM private.members WHERE tenant=OLD.tenant AND subject<>OLD.subject
                        AND active AND capability='workspace_owner') THEN
            RAISE EXCEPTION 'Owner required' USING ERRCODE='23514';
        END IF;
    END IF;
    IF TG_OP='DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER keep_owner BEFORE DELETE OR UPDATE ON private.members FOR EACH ROW EXECUTE FUNCTION private.keep_owner();

CREATE FUNCTION crm.manage(action text,person uuid,access_role text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; note text;
BEGIN
    SELECT * INTO p FROM crm.principal() WHERE fresh AND capability IN ('workspace_owner','admin');
    IF NOT FOUND OR person=p.subject THEN RETURN false; END IF;
    PERFORM 1 FROM private.tenants WHERE id=p.tenant AND NOT suspended FOR UPDATE;
    IF NOT FOUND THEN RETURN false; END IF;
    IF action='invite' AND access_role IN ('readonly','sales_agent','content_manager','supervisor') THEN
        IF EXISTS(SELECT FROM private.members WHERE tenant=p.tenant AND subject=person AND active) THEN RETURN false; END IF;
        INSERT INTO private.invites(tenant,recipient,inviter,capability)
          VALUES(p.tenant,person,p.subject,access_role::private.member_role)
          ON CONFLICT (tenant,recipient) DO UPDATE SET inviter=excluded.inviter,
              capability=excluded.capability,expires=excluded.expires WHERE private.invites.expires<=now();
        IF NOT FOUND THEN RETURN false; END IF;
        note:='team.invited';
    ELSIF action='cancel' THEN
        DELETE FROM private.invites WHERE tenant=p.tenant AND recipient=person;
        IF NOT FOUND THEN RETURN false; END IF;
        note:='team.cancelled';
    ELSIF action='remove' AND p.capability='workspace_owner' THEN
        UPDATE private.members SET active=false WHERE tenant=p.tenant AND subject=person AND active
          AND capability NOT IN ('workspace_owner','admin');
        IF NOT FOUND THEN RETURN false; END IF;
        UPDATE private.sessions SET revoked=true WHERE tenant=p.tenant AND subject=person AND NOT revoked;
        DELETE FROM private.invites WHERE tenant=p.tenant AND inviter=person;
        note:='team.removed';
    ELSE RETURN false; END IF;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,note,person);
    RETURN true;
END $$;

CREATE FUNCTION crm.accept_invite(t uuid,s uuid) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE r private.member_role;
BEGIN
    PERFORM 1 FROM private.tenants WHERE id=t AND NOT suspended FOR UPDATE;
    IF NOT FOUND THEN RETURN false; END IF;
    DELETE FROM private.invites i USING private.members m WHERE i.tenant=t AND i.recipient=s AND i.expires>now()
      AND m.tenant=t AND m.subject=i.inviter AND m.active AND m.capability IN ('workspace_owner','admin')
      RETURNING i.capability INTO r;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.members(tenant,subject,capability) VALUES(t,s,r) ON CONFLICT(tenant,subject)
      DO UPDATE SET active=true,capability=r WHERE NOT private.members.active;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.events(tenant,subject,event) VALUES(t,s,'team.joined');
    RETURN true;
END $$;

-- Independent keyset pages. The 26th row only signals that another page exists.
CREATE FUNCTION crm.team(invitations boolean, after_person uuid)
RETURNS TABLE(person uuid,role_name text,expires_at timestamptz)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT m.subject,m.capability::text,NULL::timestamptz FROM private.members m JOIN crm.principal() p USING(tenant)
      WHERE NOT invitations AND m.active AND p.capability IN ('workspace_owner','admin')
        AND (after_person IS NULL OR m.subject > after_person)
    UNION ALL SELECT i.recipient,i.capability::text,i.expires FROM private.invites i JOIN crm.principal() p USING(tenant)
      WHERE invitations AND i.expires>now() AND p.capability IN ('workspace_owner','admin')
        AND (after_person IS NULL OR i.recipient > after_person)
    ORDER BY 1 LIMIT 26
$$;
CREATE FUNCTION crm.devices() RETURNS TABLE(ref uuid,kind text,created timestamptz)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT s.view_id,'session'::text,s.verified_at FROM private.sessions s JOIN crm.principal() p USING(tenant,subject)
      JOIN private.members m USING (tenant,subject) WHERE s.epoch=m.epoch AND NOT s.revoked
      AND s.expires_at>now() AND s.last_used>now()-interval '15 minutes'
    UNION ALL SELECT k.handle,'passkey'::text,k.added FROM private.passkeys k JOIN crm.principal() p USING(tenant,subject)
      JOIN private.members m USING(tenant,subject) WHERE k.epoch=m.epoch ORDER BY 3 DESC LIMIT 100
$$;
CREATE FUNCTION crm.revoke_device(kind text,ref uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record; note text;
BEGIN
    SELECT * INTO p FROM crm.principal() WHERE fresh;
    IF NOT FOUND THEN RETURN false; END IF;
    IF kind='session' AND ref<>p.view_id THEN
        UPDATE private.sessions SET revoked=true WHERE tenant=p.tenant AND subject=p.subject AND view_id=ref AND NOT revoked;
        IF NOT FOUND THEN RETURN false; END IF;
        note:='session.revoked';
    ELSIF kind='passkey' THEN
        DELETE FROM private.passkeys WHERE tenant=p.tenant AND subject=p.subject AND handle=ref;
        IF NOT FOUND THEN RETURN false; END IF;
        UPDATE private.sessions SET revoked=true WHERE tenant=p.tenant AND subject=p.subject AND view_id<>p.view_id;
        note:='passkey.removed';
    ELSE RETURN false; END IF;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,note,ref);
    RETURN true;
END $$;

CREATE FUNCTION crm.summary() RETURNS TABLE(day date,signins bigint,changes bigint)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT (e.happened_at AT TIME ZONE 'UTC')::date,count(*) FILTER(WHERE e.event='session.started'),
           count(*) FILTER(WHERE e.event='profile.updated')
    FROM private.events e JOIN crm.principal() p USING(tenant)
    WHERE (p.capability IN ('workspace_owner','admin') OR e.subject=p.subject)
      AND e.happened_at >= (date_trunc('day',now() AT TIME ZONE 'UTC')-interval '6 days') AT TIME ZONE 'UTC'
    GROUP BY 1 ORDER BY 1
$$;

CREATE FUNCTION crm.challenge(binding_hash bytea,value text,registration uuid,owner_view uuid) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
BEGIN
    DELETE FROM private.ceremonies WHERE expires<=now();
    INSERT INTO private.ceremonies(binding,challenge,registration,owner_view) VALUES(binding_hash,value,registration,owner_view);
END $$;
CREATE FUNCTION crm.consume(binding_hash bytea) RETURNS TABLE(value text,registration uuid,owner_view uuid)
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
    DELETE FROM private.ceremonies c WHERE c.binding=binding_hash AND c.expires>now() RETURNING c.challenge,c.registration,c.owner_view
$$;
CREATE FUNCTION crm.enroll(ref uuid,cred bytea,pub bytea,n bigint) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE p record;
BEGIN
    SELECT * INTO p FROM crm.principal() WHERE fresh;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.passkeys SELECT cred,pub,n,ref,m.tenant,m.subject,m.epoch,now() FROM private.members m
      WHERE m.tenant=p.tenant AND m.subject=p.subject AND m.active AND
        (SELECT count(*) FROM private.passkeys k WHERE k.tenant=m.tenant AND k.subject=m.subject AND k.epoch=m.epoch)<8
      ON CONFLICT DO NOTHING;
    IF NOT FOUND THEN RETURN false; END IF;
    INSERT INTO private.events(tenant,subject,event,target) VALUES(p.tenant,p.subject,'passkey.added',ref);
    RETURN true;
END $$;
CREATE FUNCTION crm.key_info(cred bytea) RETURNS TABLE(pub bytea,ref uuid,previous bigint)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT k.material,k.handle,k.counter FROM private.passkeys k JOIN private.members m USING(tenant,subject,epoch)
      WHERE k.credential=cred AND m.active
$$;
CREATE FUNCTION crm.passkey_session(cred bytea,ref uuid,signs bigint,key_hash bytea) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE k private.passkeys%ROWTYPE;
BEGIN
    UPDATE private.passkeys SET counter=signs WHERE credential=cred AND handle=ref
      AND (signs>counter OR (signs=0 AND counter=0)) RETURNING * INTO k;
    IF NOT FOUND THEN RETURN false; END IF;
    PERFORM 1 FROM private.members m WHERE m.subject=k.subject AND m.tenant=k.tenant AND m.active AND m.epoch=k.epoch FOR SHARE;
    IF NOT FOUND THEN RETURN false; END IF;
    RETURN crm.issue(k.tenant,k.subject,gen_random_uuid(),key_hash,now(),now()+interval '55 minutes');
END $$;
GRANT EXECUTE ON FUNCTION crm.provision(uuid,uuid,text,text,text), crm.accept_invite(uuid,uuid),
    crm.challenge(bytea,text,uuid,uuid),crm.consume(bytea),crm.key_info(bytea),crm.admit(text),
    crm.passkey_session(bytea,uuid,bigint,bytea) TO of_identity;
GRANT EXECUTE ON FUNCTION crm.manage(text,uuid,text),crm.devices(),crm.summary(),crm.team(boolean,uuid),
    crm.revoke_device(text,uuid),crm.enroll(uuid,bytea,bytea,bigint) TO of_api;
-- Restore operator only, before starting application traffic. No trust in restored grants.
CREATE FUNCTION private.quarantine_restore() RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    UPDATE private.sessions SET revoked=true WHERE NOT revoked;
    DELETE FROM private.ceremonies;
    DELETE FROM private.invites;
    UPDATE private.tenants SET suspended=true;
    -- Rotate all epochs, including previously suspended tenants, before any reactivation.
    UPDATE private.members SET epoch=gen_random_uuid();
END $$;
COMMIT;

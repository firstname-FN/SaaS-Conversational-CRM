"""Synthetic two-tenant suite for run_local.py. No service credentials or remote connections."""
import asyncio
from dataclasses import replace
from pathlib import Path
import sys
import time
import unittest
from uuid import uuid4

import asyncpg
import httpx
import jwt
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.keywrap import aes_key_wrap, aes_key_unwrap

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'services/api'))
from foundation import Trust, create
from vault import Context, Envelope, ManagedBroker, rotate


class LocalTests(unittest.IsolatedAsyncioTestCase):
    def test_vault(self):
        import secrets
        class MemoryBroker:
            key = secrets.token_bytes(32)

            def wrap(self, context, key):
                return aes_key_wrap(self.key, key)

            def unwrap(self, context, wrapped):
                return aes_key_unwrap(self.key, wrapped)

        broker = MemoryBroker()
        context = Context(uuid4(), uuid4(), 'isolated-test', 1)
        value = secrets.token_bytes(24)
        record = Envelope.seal(broker, context, value)
        self.assertTrue(record.open(broker, context) == value)
        for field, other in [('tenant', uuid4()), ('connection', uuid4()), ('purpose','other'), ('version',2)]:
            with self.assertRaises(InvalidTag):
                record.open(broker, replace(context, **{field: other}))

    def test_managed_rotation_contract(self):
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        import secrets

        class IsolatedKMS:
            def __init__(self):
                self.key = AESGCM(AESGCM.generate_key(bit_length=256))

            def encrypt(self, KeyId, Plaintext, EncryptionContext):
                nonce = secrets.token_bytes(12)
                blob = self.key.encrypt(nonce, Plaintext, EncryptionContext['binding'].encode())
                return {'KeyId':KeyId,'CiphertextBlob':nonce+blob}

            def decrypt(self, KeyId, CiphertextBlob, EncryptionContext):
                data = self.key.decrypt(CiphertextBlob[:12],CiphertextBlob[12:],EncryptionContext['binding'].encode())
                return {'KeyId':KeyId,'Plaintext':data}

        ctx = Context(uuid4(),uuid4(),'synthetic',1)
        old,new = (ManagedBroker(IsolatedKMS(),name,ctx.tenant,ctx.purpose) for name in ['prior','next'])
        data = secrets.token_bytes(32)
        original = Envelope.seal(old,ctx,data)
        updated = rotate(original,old,new,ctx)
        self.assertTrue(updated.open(new,replace(ctx,version=2)) == data)
        with self.assertRaises(PermissionError):
            rotate(original,old,replace(new,tenant=uuid4()),ctx)
        self.assertTrue(original.open(old,ctx) == data)
        with self.assertRaises(InvalidTag):
            updated.open(new,ctx)

    async def check_restore(self, db):
        # No application traffic before invalidating restored sessions.
        self.assertGreater(await db.fetchval('SELECT count(*) FROM private.ceremonies'),0)
        self.assertGreater(await db.fetchval('SELECT count(*) FROM private.invites'),0)
        await db.execute('SELECT private.quarantine_restore()')
        self.assertEqual(await db.fetchval('SELECT count(*) FROM private.tenants WHERE NOT suspended'),0)
        self.assertEqual(await db.fetchval('SELECT count(*) FROM private.ceremonies'),0)
        self.assertEqual(await db.fetchval('SELECT count(*) FROM private.invites'),0)
        self.assertEqual(await db.fetchval('SELECT count(*) FROM private.passkeys JOIN private.members USING(tenant,subject,epoch)'),0)
        self.assertEqual(await db.fetchval('SELECT count(*) FROM private.sessions WHERE NOT revoked'), 0)
        self.assertEqual(await db.fetchval('SELECT count(*) FROM crm.profile'), 2)
        self.assertEqual(await db.fetchval("SELECT count(*) FROM private.events WHERE event='profile.updated'"), 2)

    async def check_holds(self, db, socket, tenant):
        # Internal accounting only: two competing holds, one eligible; retry is idempotent.
        await db.execute('UPDATE private.tenants SET suspended=false')
        await db.execute("INSERT INTO private.budgets(tenant,currency,cap_minor,settled_minor) VALUES($1,'INR',100,130)", tenant)
        async def hold(op, value, unit='INR'):
            conn = await asyncpg.connect(host=socket, database='postgres', ssl=False)
            try:
                await conn.execute('SET ROLE of_guard')
                return await conn.fetchval('SELECT private.reserve($1,$2,$3,$4)',tenant,op,unit,value)
            finally:
                await conn.close()
        ops = [uuid4(),uuid4()]
        results = await asyncio.gather(*(hold(op,60) for op in ops))
        self.assertEqual(sum(results),1)
        op = ops[results.index(True)]
        self.assertTrue(await hold(op,60))
        self.assertFalse(await hold(op,30))
        self.assertFalse(await hold(op,60,'USD'))
        self.assertEqual(await db.fetchval('SELECT held_minor FROM private.budgets'),60)

    async def test_foundation(self):
        socket, mode = sys.argv[1:]
        self.assertTrue(socket.startswith('/tmp/of-pg-'))
        db = await asyncpg.connect(host=socket, database='postgres', ssl=False)
        self.addAsyncCleanup(db.close)
        self.assertEqual(await db.fetchval('SHOW listen_addresses'), '')
        if mode == 'restored':
            return await self.check_restore(db)
        sql = (ROOT / 'supabase/migrations/001_foundation.sql').read_text()
        await db.execute(sql.replace('COMMIT;', 'ROLLBACK;'))
        self.assertIsNone(await db.fetchval("SELECT to_regnamespace('crm')"))
        await db.execute(sql)
        extra = (ROOT / 'supabase/migrations/002_access.sql').read_text()
        await db.execute(extra.replace('COMMIT;', 'ROLLBACK;'))
        self.assertIsNone(await db.fetchval("SELECT to_regclass('private.invites')"))
        await db.execute(extra)
        crm = (ROOT / 'supabase/migrations/003_enquiries.sql').read_text()
        await db.execute(crm.replace('COMMIT;', 'ROLLBACK;'))
        self.assertIsNone(await db.fetchval("SELECT to_regclass('private.enquiries')"))
        await db.execute(crm)
        product = (ROOT / 'supabase/migrations/004_product.sql').read_text()
        await db.execute(product.replace('COMMIT;', 'ROLLBACK;'))
        self.assertIsNone(await db.fetchval("SELECT to_regclass('private.journal')"))
        await db.execute(product)
        workspace_sql = (ROOT / 'supabase/migrations/005_workspace.sql').read_text()
        await db.execute(workspace_sql.replace('COMMIT;', 'ROLLBACK;'))
        self.assertIsNone(await db.fetchval("SELECT to_regclass('private.clients')"))
        await db.execute(workspace_sql)
        events = (ROOT / 'supabase/migrations/006_events.sql').read_text()
        await db.execute(events.replace('COMMIT;', 'ROLLBACK;'))
        self.assertIsNone(await db.fetchval("SELECT to_regclass('private.work')"))
        await db.execute(events)
        cases = (ROOT / 'supabase/migrations/007_cases.sql').read_text()
        await db.execute(cases.replace('COMMIT;', 'ROLLBACK;'))
        self.assertIsNone(await db.fetchval("SELECT to_regnamespace('casework')"))
        await db.execute(cases)
        color = (ROOT / 'supabase/migrations/008_profile_color.sql').read_text()
        await db.execute(color.replace('COMMIT;', 'ROLLBACK;'))
        self.assertTrue(await db.fetchval("""SELECT EXISTS(SELECT FROM pg_constraint
            WHERE conrelid='crm.profile'::regclass AND conname='profile_accent_check')"""))
        await db.execute(color)
        retirement = (ROOT / 'supabase/migrations/009_key_retirement.sql').read_text()
        # Rehearse upgrades with existing audit rows, including tenant-local ID collisions.
        rehearsal = db.transaction()
        await rehearsal.start()
        try:
            item = uuid4()
            for tenant in (uuid4(), uuid4()):
                actor = uuid4()
                await db.execute('INSERT INTO private.tenants(id) VALUES ($1)', tenant)
                await db.execute("INSERT INTO private.members(tenant,subject,capability) VALUES ($1,$2,'workspace_owner')", tenant, actor)
                await db.execute("""INSERT INTO private.clients(tenant,id,kind,label,scope,target,expires,requester,requester_epoch)
                    SELECT tenant,$2,'key','Existing','totals:read','none',now()+interval '1 day',subject,epoch
                    FROM private.members WHERE tenant=$1""",tenant,item)
                await db.execute("INSERT INTO private.console_log(tenant,actor,client,outcome) VALUES ($1,$2,$3,'requested')",tenant,actor,item)
            await db.execute(retirement.replace('BEGIN;', '').replace('COMMIT;', 'RESET ROLE;'))
            self.assertEqual(await db.fetchval("""SELECT count(*) FROM private.console_log l
                JOIN private.client_refs r ON r.tenant=l.tenant AND r.id=l.client"""), 2)
            self.assertFalse(await db.fetchval("SELECT EXISTS(SELECT FROM pg_policies WHERE policyname='migrate_refs')"))
        finally:
            await rehearsal.rollback()
        self.assertIsNone(await db.fetchval("SELECT to_regclass('private.client_refs')"))
        await db.execute(retirement)
        reviewers = (ROOT / 'supabase/migrations/010_reviewers.sql').read_text()
        await db.execute(reviewers.replace('COMMIT;', 'ROLLBACK;'))
        self.assertIsNone(await db.fetchval("SELECT to_regprocedure('crm.request_export(text[],uuid)')"))
        await db.execute(reviewers)
        ticket = (ROOT / 'supabase/migrations/011_owner_ticket.sql').read_text()
        await db.execute(ticket.replace('COMMIT;', 'ROLLBACK;'))
        self.assertIsNone(await db.fetchval("SELECT to_regclass('private.owner_ticket')"))
        await db.execute(ticket)
        direct = (ROOT / 'supabase/migrations/012_owner_actions.sql').read_text()
        await db.execute(direct.replace('COMMIT;', 'ROLLBACK;'))
        self.assertIsNone(await db.fetchval("SELECT to_regprocedure('crm.prepare_export(text[])')"))
        await db.execute(direct)
        platform_sql = (ROOT / 'supabase/migrations/013_platform.sql').read_text()
        await db.execute(platform_sql.replace('COMMIT;', 'ROLLBACK;'))
        self.assertIsNone(await db.fetchval("SELECT to_regnamespace('platform')"))
        await db.execute(platform_sql)
        business = (ROOT / 'supabase/migrations/014_business.sql').read_text()
        await db.execute(business.replace('COMMIT;', 'ROLLBACK;'))
        self.assertIsNone(await db.fetchval("SELECT to_regclass('platform.coupon')"))
        await db.execute(business)
        support = (ROOT / 'supabase/migrations/015_support.sql').read_text()
        await db.execute(support.replace('COMMIT;', 'ROLLBACK;'))
        self.assertIsNone(await db.fetchval("SELECT to_regclass('platform.support_case')"))
        await db.execute(support)
        billing = (ROOT / 'supabase/migrations/016_billing.sql').read_text()
        await db.execute(billing.replace('COMMIT;', 'ROLLBACK;'))
        self.assertIsNone(await db.fetchval("SELECT to_regclass('platform.invoice')"))
        await db.execute(billing)
        reporting = (ROOT / 'supabase/migrations/017_reporting.sql').read_text()
        await db.execute(reporting.replace('COMMIT;', 'ROLLBACK;'))
        self.assertIsNone(await db.fetchval("SELECT to_regclass('platform.phase_log')"))
        await db.execute(reporting)
        integration = (ROOT / 'supabase/migrations/018_integration.sql').read_text()
        await db.execute(integration.replace('COMMIT;', 'ROLLBACK;'))
        self.assertIsNone(await db.fetchval("SELECT to_regprocedure('platform.support_eligible(uuid)')"))
        await db.execute(integration)
        self.assertFalse(await db.fetchval("SELECT has_function_privilege('of_api','continuity.owner_support_internal(text,uuid,text,text)','EXECUTE')"))
        self.assertIsNone(await db.fetchval("SELECT to_regprocedure('crm.request_export(text[],uuid)')"))
        self.assertIsNone(await db.fetchval("SELECT to_regprocedure('crm.request_client(text,text,text,text,int,uuid)')"))
        self.assertIsNone(await db.fetchval("SELECT to_regprocedure('crm.request_export(text[])')"))
        self.assertIsNone(await db.fetchval("SELECT to_regprocedure('crm.request_client(text,text,text,text,int)')"))
        roles = ['workspace_owner','admin','supervisor','sales_agent','content_manager','readonly']
        subjects = [uuid4() for _ in roles]
        tenants = [uuid4(), uuid4()]
        for i, tenant in enumerate(tenants):
            await db.execute('INSERT INTO private.tenants(id) VALUES ($1)', tenant)
            await db.execute("INSERT INTO crm.profile(tenant,name,accent,zone) VALUES ($1,$2,'ocean','UTC')",
                             tenant, f'Tenant {i}')
            for subject, role in zip(subjects, roles):
                await db.execute('INSERT INTO private.members(tenant,subject,capability) VALUES ($1,$2,$3)',
                                 tenant, subject, role)
        key = Ed25519PrivateKey.generate()
        origin = 'https://workspace.test'
        trust = Trust(origin, 'local-test', key.public_key(), Path(socket))
        app = create(trust)
        headers = {'Origin':origin, 'X-Omni-Request':'1','Content-Type':'application/json'}
        async with app.app.router.lifespan_context(app.app), httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url=origin, headers=headers) as client:
            async def login(tenant, subject, **changes):
                now = int(time.time())
                claims = dict(iss=trust.issuer, aud='omniflow-session', iat=now, auth_time=now,
                              exp=now+60, jti=str(uuid4()), amr=['mfa'], email_verified=True,
                              workspace=str(tenant), sub=str(subject))
                claims.update(changes)
                assertion = jwt.encode(claims, key, algorithm='EdDSA')
                return (await client.post('/api/session', headers={'authorization':'Bearer '+assertion})).status_code

            path = '/api/workspace'
            self.assertEqual((await client.get(path)).status_code, 401)
            for changes in [{'amr':[]}, {'email_verified':False}, {'iss':'wrong'}, {'aud':'other'},
                            {'exp':1}, {'workspace':str(uuid4())}, {'sub':str(uuid4())}]:
                self.assertEqual(await login(tenants[0],subjects[0],**changes),401)
            self.assertEqual((await client.put(path,content='x'*4097)).status_code,413)
            self.assertEqual((await client.put(path,headers={'Origin':'https://other.test'})).status_code,403)
            self.assertEqual((await client.put(path,json={'tenant':str(tenants[1])})).status_code,422)
            for i, tenant in enumerate(tenants):
                for j, subject in enumerate(subjects):
                    client.cookies.clear()
                    nonce = str(uuid4())
                    self.assertEqual(await login(tenant,subject,jti=nonce),204)
                    if i == j == 0:
                        self.assertEqual(await login(tenant,subject,jti=nonce),401)
                    response = await client.get(path)
                    self.assertEqual(response.status_code,200)
                    self.assertEqual(response.headers['cache-control'],'no-store')
                    row = response.json()
                    self.assertEqual(row['capability'],roles[j])
                    self.assertTrue(row['name'].startswith(f'Tenant {i}'))
                    body = dict(name=f'Tenant {i} version {j}',zone='UTC',accent='iris',version=row['version'])
                    if j == 0:
                        self.assertEqual((await client.put(path,json=body)).status_code,409)
                    client.headers['X-Omni-Context'] = row['view_id']
                    if j == 0:
                        results = await asyncio.gather(*(client.put(path,json=body) for _ in range(2)))
                        self.assertEqual(sorted(r.status_code for r in results), [200,409])
                        await db.execute("UPDATE private.sessions SET verified_at=now()-interval '6 minutes' WHERE tenant=$1 AND subject=$2",tenant,subject)
                    self.assertEqual((await client.put(path,json=body)).status_code,403)
                    if j == 2:
                        await db.execute('UPDATE private.members SET active=false WHERE tenant=$1 AND subject=$2',tenant,subject)
                        self.assertEqual((await client.get(path)).status_code,401)
                    if j == 5:
                        await db.execute('UPDATE private.tenants SET suspended=true WHERE id=$1',tenant)
                        await db.execute('UPDATE private.tenants SET suspended=false WHERE id=$1',tenant)
                        self.assertEqual((await client.get(path)).status_code,401)
                    if j == 4:
                        self.assertEqual((await client.delete('/api/session')).status_code,204)
                        self.assertEqual((await client.get(path)).status_code,401)
            self.assertEqual(await login(tenants[0],subjects[0]),429)
            self.assertEqual((await client.delete("/api/session")).status_code,204)
            async with app.app.state.runtime.acquire() as restricted:
                self.assertEqual(await restricted.fetchval('SELECT current_user'), 'of_api')
                self.assertEqual(await restricted.fetchval('SELECT count(*) FROM crm.profile'), 0)
                for table in ['private.members','private.events','private.sessions','private.holds','private.budgets','private.contacts','private.enquiries']:
                    with self.assertRaises(asyncpg.InsufficientPrivilegeError):
                        await restricted.execute('SELECT 1 FROM '+table)
                with self.assertRaises(asyncpg.InsufficientPrivilegeError):
                    await restricted.execute('DELETE FROM crm.profile')

        await self.check_holds(db, socket, tenants[0])

        # Inert synthetic metadata to ensure cold recovery quarantines every access path.
        await db.execute('INSERT INTO private.invites(tenant,recipient,inviter,capability) VALUES($1,$2,$3,$4)',
                         tenants[0],uuid4(),subjects[0],'readonly')
        await db.execute("INSERT INTO private.ceremonies(binding,challenge) VALUES('test','test')")
        await db.execute("INSERT INTO private.passkeys SELECT 'test','test',0,gen_random_uuid(),tenant,subject,epoch,now() FROM private.members LIMIT 1")


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]], verbosity=2)

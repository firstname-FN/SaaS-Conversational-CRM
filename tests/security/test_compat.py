"""Standalone, synthetic-only compatibility tests. Never accepts a database address."""
import asyncio
from contextlib import contextmanager
from dataclasses import replace
import getpass
import hashlib
import os
from pathlib import Path
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import unittest
from uuid import uuid4

import asyncpg
import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import ec, ed25519

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'services/api'), str(ROOT / 'supabase/managed')]
from assemble import assemble
from foundation import create
from identity import Grant, IdentityBridge
from managed import Settings, ManagedTrust, connect, ROLES, Usage, LIMITS


def config(**changes):
    template = Settings.load(ROOT / 'ops/sandbox.example.toml')
    return Settings.model_validate({**template.model_dump(), 'db_host':'127.0.0.1',
                                    'assertion_issuer':'https://bridge.test',
                                    'provider_issuer':'https://provider.test/auth/v1',
                                    'origin':'https://workspace.test', **changes})


class SyntheticIdentity:
    def __init__(self):
        self.cfg = config()
        self.provider = ec.generate_private_key(ec.SECP256R1())
        self.signer = ed25519.Ed25519PrivateKey.generate()
        self.subject, self.session = uuid4(), uuid4()
        self.tenant, self.member, self.operation = uuid4(), uuid4(), uuid4()
        self.keys = {'current': self.provider.public_key()}
        self.bridge = IdentityBridge(self.cfg, self.keys, self.signer, self.authorize)
        self.now = int(time.time())

    async def authorize(self, proof, purpose):
        if proof.subject != self.subject or proof.session != self.session:
            return None
        return Grant(proof, purpose, self.operation, self.member, self.tenant, self.now+60, True, True)

    def proof(self, **changes):
        claims = dict(iss=self.cfg.provider_issuer, sub=str(self.subject), session_id=str(self.session),
                      aud='authenticated', role='authenticated', aal='aal2', is_anonymous=False,
                      amr=[{'method':'totp', 'timestamp':self.now-10}], iat=self.now, exp=self.now+300)
        return jwt.encode({**claims, **changes}, self.provider, algorithm='ES256', headers={'kid':'current'})


class IdentityTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.actor = SyntheticIdentity()

    async def test_claim_mapping_and_rotation(self):
        token = self.actor.proof(workspace=str(uuid4()))
        for purpose in ('session', 'provision', 'join'):
            signed = await self.actor.bridge.issue(token, purpose)
            claims = jwt.decode(signed, self.actor.signer.public_key(), algorithms=['EdDSA'],
                                issuer=self.actor.cfg.assertion_issuer, audience='omniflow-'+purpose)
            self.assertEqual(claims['sub'], str(self.actor.member))
            self.assertEqual(claims['workspace'], str(self.actor.tenant))
            self.assertEqual(claims['auth_time'], self.actor.now-10)
            self.assertEqual(claims['exp'], self.actor.now+60)
        self.actor.keys.clear()
        with self.assertRaises(PermissionError):
            await self.actor.bridge.issue(token, 'session')

    async def test_provider_denial(self):
        for patch in [dict(aal='aal1'), dict(is_anonymous=True), dict(role='anon'), dict(aud='other'),
                      dict(iss='https://other.test'), dict(sub=str(uuid4())), dict(session_id=str(uuid4())),
                      dict(amr=[]), dict(amr=[{'method':'email','timestamp':self.actor.now}]),
                      dict(amr=[{'method':'totp','timestamp':self.actor.now-121}]),
                      dict(exp=self.actor.now-1), dict(amr=[{'method':'password','timestamp':self.actor.now}])]:
            with self.subTest(fields=list(patch)), self.assertRaises(PermissionError):
                await self.actor.bridge.issue(self.actor.proof(**patch), 'session')

    async def test_directory_required(self):
        for patch in [dict(active=False), dict(email_verified=False), dict(expires=self.actor.now),
                      dict(purpose='provision')]:
            async def denied(proof, purpose):
                return replace(await self.actor.authorize(proof, purpose), **patch)
            with self.assertRaises(PermissionError):
                await replace(self.actor.bridge, resolve=denied).issue(self.actor.proof(), 'session')

    async def test_preview_never_ready(self):
        app = create()
        async with app.app.router.lifespan_context(app.app), httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url='https://workspace.test') as client:
            self.assertEqual((await client.get('/api/health/live')).status_code, 200)
            response = await client.get('/api/health/ready')
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json(), {'ready':False})

    def test_configuration_boundaries(self):
        for patch in [dict(client_budget=3), dict(client_budget=15), dict(pool_max=2), dict(peak_processes=3), dict(transport='transaction'),
                      dict(transport='session'), dict(environment='production'), dict(origin='http://bad.test'),
                      dict(db_host='/tmp'), dict(ssl=False), dict(unknown=True)]:
            with self.subTest(fields=list(patch)), self.assertRaises(ValueError):
                config(**patch)


@contextmanager
def disposable(bins):
    # Separate cluster from run_local's two socket-only rehearsals. TCP accepts only TLS
    # with ephemeral SCRAM bindings for the two restricted roles on IPv4 loopback.
    with tempfile.TemporaryDirectory(prefix='of-tls-') as folder:
        root = Path(folder)
        data = root / 'data'
        def run(*args):
            subprocess.run(args, check=True, cwd=root, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        run(bins / 'initdb', '-D', data, '--auth-local=peer', '--auth-host=reject',
            '--no-locale', '--encoding=UTF8', '--no-sync')
        for name in ('server', 'other'):
            run('openssl', 'req', '-new', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
                '-keyout', name+'.key', '-out', name+'.crt', '-subj', '/CN=isolated.test',
                '-addext', 'subjectAltName=IP:127.0.0.1')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        user = getpass.getuser()
        (data/'pg_ident.conf').write_text(f'suite {user} {user}\nsuite {user} of_migrate\n')
        (data/'pg_hba.conf').write_text('local all all peer map=suite\n'
            'hostssl postgres of_api,of_identity 127.0.0.1/32 scram-sha-256\n')
        with (data/'postgresql.conf').open('a') as out:
            out.write(f"""
listen_addresses='127.0.0.1'
port={port}
unix_socket_directories='{root}'
unix_socket_permissions=0700
ssl=on
ssl_cert_file='{root}/server.crt'
ssl_key_file='{root}/server.key'
password_encryption='scram-sha-256'
log_min_error_statement=panic
""")
        ctl = [bins/'pg_ctl', '-D', data, '-w', '-t', '15']
        run(*ctl, '-l', root/'log', 'start')
        running = True

        def fingerprints(folder):
            # Local integrity check only, not a substitute for a signed backup.
            result = {}
            for path in folder.rglob('*'):
                if path.is_symlink():
                    raise ValueError('Unexpected link in disposable copy')
                if path.is_file():
                    with path.open('rb') as stream:
                        result[path.relative_to(folder)] = hashlib.file_digest(stream, 'sha256').digest()
            return result

        def restore(after_checkpoint):
            nonlocal running
            run(*ctl, '-m', 'fast', 'stop')
            running = False
            point = time.monotonic()
            expected = fingerprints(data)
            backup = shutil.copytree(data, root/'backup')
            if fingerprints(backup) != expected:
                raise ValueError('Backup verification failed')
            # Restart the original only, commit one known write outside the
            # snapshot, then simulate loss. Never start an unverified copy.
            run(*ctl, '-l', root/'source.log', 'start')
            running = True
            after_checkpoint()
            incident = time.monotonic()
            run(*ctl, '-m', 'fast', 'stop')
            running = False
            copy = shutil.copytree(backup, root/'restored')
            if fingerprints(copy) != expected:
                raise ValueError('Restore verification failed')
            with (copy/'postgresql.conf').open('a') as out:
                out.write("\nlisten_addresses=''\n")
            ctl[2] = copy
            run(*ctl, '-l', root/'restore.log', 'start')
            running = True
            return incident-point, incident

        try:
            yield root, port, restore
        finally:
            if running:
                run(*ctl, '-m', 'fast', 'stop')


async def rehearse(root, port):
    async def admin(user):
        return await asyncpg.connect(host=str(root), port=port, user=user, database='postgres', ssl=False)
    setup = await admin(getpass.getuser())
    passwords = {role: secrets.token_hex(24) for role in ROLES}
    try:
        if await setup.fetchval('SHOW listen_addresses') != '127.0.0.1':
            raise RuntimeError('Unexpected rehearsal target')
        await setup.execute('''CREATE ROLE of_guard NOLOGIN;
            CREATE ROLE of_operator NOLOGIN NOINHERIT;
            CREATE ROLE of_worker NOLOGIN NOINHERIT;
            CREATE ROLE of_migrate LOGIN NOINHERIT;
            GRANT of_guard TO of_migrate;
            GRANT CREATE ON DATABASE postgres TO of_guard;''')
        for role in ROLES:
            await setup.execute(f"CREATE ROLE {role} LOGIN NOINHERIT CONNECTION LIMIT 2 PASSWORD '{passwords[role]}'")
        operator = await admin('of_migrate')
        try:
            await operator.execute(assemble(rehearsal=True))
            if await operator.fetchval("SELECT to_regnamespace('crm') IS NOT NULL"):
                raise RuntimeError('Rollback failed')
            await operator.execute(assemble())
            try:
                await operator.execute(assemble())
            except asyncpg.DuplicateSchemaError:
                await operator.execute('ROLLBACK')
            else:
                raise RuntimeError('Namespace collision not refused')
        finally:
            await operator.close()
        await setup.execute('REVOKE CREATE ON DATABASE postgres FROM of_guard; REVOKE of_guard FROM of_migrate')
    finally:
        await setup.close()
    return passwords


class RecoveryTests(unittest.TestCase):
    @unittest.skipUnless(__name__ == '__main__', 'Standalone disposable runner only')
    def test_managed_cold_recovery(self):
        # Separate committed database. Never expose the restored copy over TCP.
        with disposable(Path(sys.argv[1]).resolve()) as (root, port, restore):
            asyncio.run(rehearse(root, port))
            expected = asyncio.run(self.seed(root, port))
            age, start = restore(lambda: asyncio.run(self.canary(root, port)))
            asyncio.run(self.reconcile(root, port, expected))
            elapsed = time.monotonic()-start
            print(f'Checkpoint age: {age:.3f}s; missing post-checkpoint captures: 1; '
                  f'isolated restore and quarantine: {elapsed:.3f}s')
            self.assertLessEqual(age, 900)
            self.assertLessEqual(elapsed, 14400)

    async def canary(self, root, port):
        db = await asyncpg.connect(host=str(root), port=port, database='postgres', ssl=False)
        try:
            async with db.transaction():
                await db.execute("SELECT set_config('omni.session',encode(verifier,'hex'),true) FROM private.sessions")
                self.assertIsNotNone(await db.fetchval(
                    "SELECT crm.capture($1,'LATER','Synthetic','After backup','normal',NULL)",uuid4()))
            self.assertEqual(await db.fetchval('SELECT count(*) FROM private.enquiries'), 2)
            self.assertEqual(await db.fetchval('SELECT count(*) FROM private.work'), 2)
        finally:
            await db.close()

    async def seed(self, root, port):
        db = await asyncpg.connect(host=str(root), port=port, database='postgres', ssl=False)
        try:
            tenant, actor = uuid4(), uuid4()
            self.assertTrue(await db.fetchval("SELECT crm.provision($1,$2,'Test','iris','UTC')",tenant,actor))
            self.assertTrue(await db.fetchval("SELECT crm.issue($1,$2,$3,$4,now(),now()+interval '30 minutes')",
                                               tenant, actor, uuid4(), secrets.token_bytes(32)))
            await db.execute("UPDATE private.tenants SET plan='team' WHERE id=$1",tenant)
            viewer, agent, reviewer = uuid4(), uuid4(), uuid4()
            await db.executemany('INSERT INTO private.members(tenant,subject,capability) VALUES($1,$2,$3)',
                                 [(tenant, viewer, 'supervisor'), (tenant, agent, 'sales_agent'), (tenant, reviewer, 'admin')])
            async with db.transaction():
                await db.execute("SELECT set_config('omni.session',encode(verifier,'hex'),true) FROM private.sessions")
                self.assertIsNotNone(await db.fetchval(
                    "SELECT crm.capture($1,'TEST','Synthetic','Recovery','normal',NULL)",uuid4()))
                self.assertTrue(await db.fetchval("SELECT crm.contact_change('TEST',1,'grant',NULL,NULL,$1)",uuid4()))
                self.assertIsNotNone(await db.fetchval("SELECT crm.prepare_export(ARRAY['TEST'])"))
                self.assertTrue(await db.fetchval('SELECT crm.link_scope($1,$2,true)', viewer, agent))
                self.assertTrue(await db.fetchval("SELECT crm.brand_edit(1,'Local','preview',ARRAY['east'])"))
                self.assertIsNotNone(await db.fetchval("SELECT crm.activate_client('hook','Local','deal.won','local-receipt',1)"))
                self.assertTrue(await db.fetchval("SELECT crm.import_contact('HELD','Restricted')"))
                self.assertTrue(await db.fetchval("SELECT crm.contact_change('HELD',1,'restrict',NULL,NULL,NULL)"))
            await db.execute("UPDATE private.contacts SET legal_hold=true WHERE reference='HELD' AND tenant=$1", tenant)
            await db.fetchval("SELECT crm.propose_policy($1,'team',250)",tenant)
            await db.execute("INSERT INTO private.budgets VALUES($1,'INR',100,100,0)",tenant)
            self.assertTrue(await db.fetchval("SELECT private.reserve($1,$2,'INR',30)",tenant,uuid4()))
            await db.execute("INSERT INTO private.invites VALUES($1,$2,$3,'readonly')",tenant,uuid4(),actor)
            await db.execute("INSERT INTO private.ceremonies VALUES($1,'test')", secrets.token_bytes(32))
            epochs = dict(await db.fetch('SELECT subject,epoch FROM private.members'))
            return epochs, await self.records(db)
        finally:
            await db.close()

    async def records(self, db):
        return [await db.fetch('SELECT * FROM '+table+' ORDER BY 1,2') for table in
                ('crm.profile', 'private.events', 'private.holds', 'private.budgets',
                 'private.contacts', 'private.enquiries', 'private.consent_receipts','private.journal',
                 'private.clients', 'private.console_log')]

    async def reconcile(self, root, port, expected):
        db = await asyncpg.connect(host=str(root), port=port, database='postgres', ssl=False)
        try:
            self.assertEqual(await db.fetchval('SHOW listen_addresses'), '')
            self.assertEqual(await db.fetchval('SELECT crm.revision()'), 'managed-v9')
            self.assertEqual(await db.fetchval('SELECT count(*) FROM private.sessions WHERE NOT revoked'), 1)
            self.assertEqual(await db.fetchval('SELECT count(*) FROM private.exports'),1)
            self.assertEqual(await db.fetchval('SELECT count(*) FROM private.policy_changes'),1)
            self.assertEqual(await db.fetchval('SELECT private.client_state(c) FROM private.clients c'), 'active')
            self.assertEqual(await db.fetchval('SELECT count(*) FROM private.scope_links'), 1)
            self.assertFalse(await db.fetchval("SELECT rolcanlogin FROM pg_roles WHERE rolname='of_worker'"))
            self.assertEqual(await db.fetchval('SELECT count(*) FROM private.enquiries'), 1)
            self.assertFalse(await db.fetchval("SELECT EXISTS(SELECT FROM private.contacts WHERE reference='LATER')"))
            self.assertEqual(await db.fetchval('SELECT count(*) FROM private.work'), 1)
            self.assertEqual(await db.fetchval('SELECT state FROM private.work'), 'pending')
            await db.execute('SELECT private.quarantine_restore()')
            self.assertEqual(await db.fetchval('SELECT state FROM private.work'), 'cancelled')
            self.assertEqual(await db.fetchval('SELECT array_agg(result ORDER BY revision) FROM private.work_log'),
                             ['queued','scope changed'])
            self.assertIsNone(await db.fetchrow('SELECT * FROM crm.claim_work()'))
            self.assertEqual(await db.fetchval('SELECT count(*) FROM private.stage_facts'),0)
            self.assertEqual(await db.fetchval('SELECT private.client_state(c) FROM private.clients c'), 'invalidated')
            self.assertEqual(await db.fetchval('SELECT agency_units FROM private.tenants'), ['east'])
            self.assertEqual(await db.fetchval('SELECT count(*) FROM private.scope_links'), 0)
            self.assertTrue(await db.fetchval("SELECT legal_hold AND lifecycle='restricted' FROM private.contacts WHERE reference='HELD'"))
            self.assertEqual(await db.fetchval('SELECT count(*) FROM private.exports'),0)
            self.assertEqual(await db.fetchval('SELECT count(*) FROM private.policy_changes'),0)
            self.assertEqual(await db.fetchval('SELECT revoked FROM private.sessions'), True)
            self.assertTrue(await db.fetchval('SELECT suspended FROM private.tenants'))
            epochs = dict(await db.fetch('SELECT subject,epoch FROM private.members'))
            self.assertEqual(epochs.keys(), expected[0].keys())
            self.assertTrue(all(epochs[member] != old for member, old in expected[0].items()))
            self.assertFalse(await db.fetchval('SELECT EXISTS(SELECT FROM private.invites UNION ALL SELECT FROM private.ceremonies)'))
            self.assertEqual(await self.records(db), expected[1])
        finally:
            await db.close()


class ManagedTests(unittest.IsolatedAsyncioTestCase):
    @classmethod
    def setUpClass(cls):
        if __name__ != '__main__':
            raise unittest.SkipTest('Use the standalone disposable runner')
        cls.root, cls.port, _ = cls.enterClassContext(disposable(Path(sys.argv[1]).resolve()))
        cls.passwords = asyncio.run(rehearse(cls.root, cls.port))

    def setUp(self):
        self.cfg = config(db_port=self.port)
        self.available = True
        self.grants = set()
        self.meter = Usage(int(time.time()), dict.fromkeys(LIMITS, 0))
        self.signer = ed25519.Ed25519PrivateKey.generate()
        self.trust = ManagedTrust(self.cfg, self.signer.public_key(), self.root/'server.crt',
                                  self.binding, self.controls, self.usage, self.authorized)

    async def usage(self):
        return self.meter

    async def authorized(self, tenant, subject, nonce, audience):
        return (tenant, subject, nonce, audience) in self.grants

    async def binding(self, role):
        return self.passwords[role]

    async def controls(self):
        return self.available

    async def test_transport_policy(self):
        pool = replace(self.trust, settings=config(transport='session', project_suffix='example'))
        options = pool.options('of_api')
        self.assertEqual(options['user'], 'of_api.example')
        self.assertEqual(options['ssl'].verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(options['ssl'].check_hostname)
        self.assertEqual(options['statement_cache_size'], 0)
        with self.assertRaises(ValueError):
            replace(self.trust, settings=Settings.load(ROOT/'ops/sandbox.example.toml')).options('of_api')
        with self.assertRaises(RuntimeError):
            async with connect(replace(self.trust, ca_file=self.root/'other.crt')):
                self.fail('Untrusted database certificate')

    async def test_missing_issuer_binding(self):
        async def incomplete(role):
            return self.passwords[role] if role == 'of_api' else ''
        with self.assertRaises(RuntimeError):
            async with connect(replace(self.trust, password_for=incomplete)):
                self.fail('Incomplete pool pair')

    async def test_startup_refuses_unavailable_controls(self):
        self.available = False
        with self.assertRaises(RuntimeError):
            async with connect(self.trust):
                self.fail('Unavailable mandatory controls')

    async def test_lifecycle_and_reuse(self):
        app = create(self.trust)
        async with app.app.router.lifespan_context(app.app), httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url=self.cfg.origin) as client:
            for role, pool in zip(ROLES, (app.app.state.runtime, app.app.state.issuer)):
                self.assertEqual(await pool.fetchval('SELECT current_user'), role)
                self.assertTrue(await pool.fetchval('SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()'))
                self.assertEqual(await pool.fetchval('SELECT crm.revision()'), 'managed-v9')
            self.assertEqual((await client.get('/api/health/ready')).status_code, 200)
            self.available = False
            denied = await client.get('/api/health/ready')
            self.assertEqual(denied.status_code, 503)
            self.assertEqual(denied.json(), {'ready':False})
            self.assertEqual((await client.get('/api/health/live')).status_code, 200)
        self.assertFalse(app.app.state.serving)
        self.assertTrue(pool.is_closing())

    async def test_all_roles_on_managed_schema(self):
        # Install only synthetic membership fixtures via the private local setup socket.
        roles = ('workspace_owner', 'admin', 'supervisor', 'sales_agent', 'content_manager', 'readonly')
        people = [SyntheticIdentity() for _ in roles]
        tenants = [uuid4(), uuid4()]
        setup = await asyncpg.connect(host=str(self.root), port=self.port, database='postgres', ssl=False)
        try:
            for index, tenant in enumerate(tenants):
                await setup.execute('INSERT INTO private.tenants(id) VALUES($1)', tenant)
                await setup.execute("INSERT INTO crm.profile(tenant,name,accent,zone) VALUES($1,$2,'iris','UTC')",
                                    tenant, f'Team {index}')
                await setup.executemany('INSERT INTO private.members(tenant,subject,capability) VALUES($1,$2,$3)',
                                        [(tenant, person.member, role) for person, role in zip(people, roles)])
        finally:
            await setup.close()
        app = create(self.trust)
        headers = {'Origin':self.cfg.origin, 'X-Omni-Request':'1','Content-Type':'application/json'}
        async with app.app.router.lifespan_context(app.app), httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), headers=headers, base_url=self.cfg.origin) as client:
            for index, tenant in enumerate(tenants):
                for person, role in zip(people, roles):
                    person.tenant, person.operation = tenant, uuid4()
                    bridge = replace(person.bridge, signing_key=self.signer)
                    self.grants.add((tenant, person.member, person.operation, 'omniflow-session'))
                    token = await bridge.issue(person.proof(), 'session')
                    auth = {'Authorization':'Bearer '+token}
                    self.assertEqual((await client.post('/api/session', headers=auth, json={})).status_code, 204)
                    view = (await client.get('/api/workspace')).json()
                    self.assertEqual((view['name'], view['capability']), (f'Team {index}', role))
                    manager = role in ('workspace_owner','admin')
                    context = {'X-Omni-Context':view['view_id']}
                    console = await client.post('/api/console/state',headers=context,json={})
                    self.assertEqual(console.status_code, 200 if manager else 403)
                    self.assertEqual('intake' in view, manager or role=='sales_agent')
                    capture = dict(operation=str(uuid4()), reference='SYN', label='Test', interest='Test', priority='normal')
                    item = await client.post('/api/enquiries', headers=context, json=capture)
                    self.assertEqual(item.status_code, 200 if manager else 403)
                    records = await client.post('/api/enquiries/page', headers=context, json={})
                    self.assertEqual(records.status_code, 200 if manager or role=='sales_agent' else 403)
                    if manager:
                        self.assertEqual(len(records.json()['entries']), 1 if role=='workspace_owner' else 2)
                    elif role=='sales_agent':
                        self.assertEqual(records.json()['entries'], [])
                    page = await client.post('/api/team/page', headers=context, json={'kind':'members'})
                    self.assertEqual(page.status_code, 200 if manager else 403)
                    payload = {key:view[key] for key in ('name','accent','zone','version')}
                    payload['accent'] = '#Ad704F'
                    result = await client.put('/api/workspace', headers=context, json=payload)
                    self.assertEqual(result.status_code, 200 if role=='workspace_owner' else 403)
                    self.assertEqual((await client.delete('/api/session')).status_code, 204)
                    self.assertEqual((await client.get('/api/workspace')).status_code, 401)

    def test_thresholds(self):
        for key, limit in LIMITS.items():
            for used, expected in ((limit//2-1, 'allow'), (limit//2, 'review'),
                                   (limit*4//5-1, 'review'), (limit*4//5, 'stop'),
                                   (-1, 'stop'), (False, 'stop')):
                counters = {**self.meter.counters, key:used}
                self.assertEqual(replace(self.meter, counters=counters).decision(), expected, key)
        for skew in (-61, 10):
            self.assertEqual(replace(self.meter, observed=self.meter.observed+skew).decision(), 'stop')
        self.assertEqual(replace(self.meter, counters={}).decision(), 'stop')

    async def test_managed_role_cap_required(self):
        admin = await asyncpg.connect(host=str(self.root), port=self.port, database='postgres', ssl=False)
        try:
            await admin.execute('ALTER ROLE of_identity CONNECTION LIMIT -1')
            with self.assertRaises(RuntimeError):
                async with connect(self.trust):
                    self.fail('Uncapped issuer')
        finally:
            await admin.execute('ALTER ROLE of_identity CONNECTION LIMIT 2')
            await admin.close()

    async def test_unavailable_meter_before_startup(self):
        async def offline():
            raise RuntimeError('Unavailable')
        with self.assertRaises(RuntimeError):
            async with connect(replace(self.trust, usage=offline)):
                self.fail('Missing usage proof')

    async def test_read_only_transition(self):
        app = create(self.trust)
        async with app.app.router.lifespan_context(app.app), httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url=self.cfg.origin) as client:
            # Force the next connection into read-only mode, without touching other databases.
            admin = await asyncpg.connect(host=str(self.root), port=self.port, database='postgres', ssl=False)
            try:
                await admin.execute('ALTER ROLE of_api SET default_transaction_read_only=on')
                await app.app.state.runtime.expire_connections()
                self.assertEqual((await client.get('/api/health/ready')).status_code, 503)
            finally:
                await admin.execute('ALTER ROLE of_api RESET default_transaction_read_only')
                await admin.close()
            self.assertEqual((await client.get('/api/health/ready')).status_code, 200)

    async def test_live_admission(self):
        app = create(self.trust)
        async with app.app.router.lifespan_context(app.app), httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url=self.cfg.origin) as client:
            self.meter.counters['cpu_seconds'] = 7200
            with self.assertLogs('omni.operations', level='WARNING'):
                self.assertEqual((await client.get('/api/status')).status_code, 200)
            self.meter.counters['cpu_seconds'] = 11520
            for path in ('/api/health/ready', '/api/workspace', '/api/status'):
                response = await client.get(path)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.headers['cache-control'], 'no-store')
            self.assertEqual((await client.get('/api/health/live')).status_code, 200)
            self.meter.counters['cpu_seconds'] = 0
            self.available = False
            self.assertEqual((await client.get('/api/workspace')).status_code, 503)
            self.available = True
            self.assertEqual((await client.get('/api/health/ready')).status_code, 200)

    async def test_concurrent_admission(self):
        gate = asyncio.Event()
        occupied = asyncio.Event()
        count = 0

        async def controls():
            nonlocal count
            if occupied.is_set():
                count += 1
                if count == 4:
                    gate.set()
                await release.wait()
            return True

        release = asyncio.Event()
        app = create(replace(self.trust, controls_ready=controls))
        async with app.app.router.lifespan_context(app.app), httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url=self.cfg.origin) as client:
            occupied.set()
            calls = asyncio.gather(*(client.get('/api/status') for _ in range(4)))
            try:
                await asyncio.wait_for(gate.wait(), 1)
                rejected = await client.get('/api/status')
                self.assertEqual(rejected.status_code, 503)
                self.assertEqual(rejected.headers['cache-control'], 'no-store')
            finally:
                start = time.monotonic()
                release.set()
            self.assertEqual([r.status_code for r in await calls], [200]*4)
            self.assertEqual(app.active, 0)
            self.assertEqual((await client.get('/api/health/ready')).status_code, 200)
            self.assertEqual((await client.get('/api/status')).status_code, 200)
            elapsed = time.monotonic()-start
            print(f'Admission recovery: {elapsed:.3f}s')
            self.assertLessEqual(elapsed, 60)

    async def test_overlapping_cold_starts(self):
        async with connect(self.trust) as first, connect(self.trust) as second:
            for pool in (*first, *second):
                self.assertEqual(pool.get_max_size(), 1)
            with self.assertRaises(RuntimeError):
                async with connect(self.trust):
                    self.fail('Third process exceeded role cap')
            results = await asyncio.gather(*(first[0].fetchval('SELECT pg_backend_pid()') for _ in range(4)))
            self.assertEqual(len(set(results)), 1)
        async with connect(self.trust):
            pass

    async def test_interrupted_write(self):
        # Hold an uncommitted synthetic organization through lifespan shutdown.
        tenant = uuid4()
        async with connect(self.trust) as (_, pool):
            db = await pool.acquire(timeout=2)
            await db.execute('BEGIN')
            self.assertTrue(await db.fetchval("SELECT crm.provision($1,$2,'Test','iris','UTC')",tenant,uuid4()))
            start = time.monotonic()
        self.assertLess(time.monotonic()-start, 0.5)
        self.assertTrue(pool.is_closing())
        async with connect(self.trust) as (_, issuer):
            self.assertTrue(await issuer.fetchval("SELECT crm.provision($1,$2,'Test','iris','UTC')",tenant,uuid4()))

    async def test_exchange_control_outage(self):
        async def unavailable(*args):
            raise RuntimeError('offline')
        person = SyntheticIdentity()
        bridge = replace(person.bridge, signing_key=self.signer)
        token = await bridge.issue(person.proof(), 'session')
        app = create(replace(self.trust, authorize_exchange=unavailable))
        headers = {'Origin':self.cfg.origin, 'X-Omni-Request':'1', 'Authorization':'Bearer '+token}
        async with app.app.router.lifespan_context(app.app), httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), headers=headers, base_url=self.cfg.origin) as client:
            response = await client.post('/api/session', json={})
            self.assertEqual(response.json(), {'status':503})
            self.assertNotIn('set-cookie', response.headers)

    async def test_cancel_resets_context(self):
        async with connect(self.trust) as (runtime, _):
            started = asyncio.Event()
            async def interrupted():
                async with runtime.acquire() as db, db.transaction():
                    await db.execute("SELECT set_config('omni.session','synthetic',true)")
                    started.set()
                    await asyncio.Event().wait()
            task = asyncio.create_task(interrupted())
            await asyncio.wait_for(started.wait(), 3)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertFalse(await runtime.fetchval("SELECT current_setting('omni.session',true)"))
            self.assertIsNone(await runtime.fetchrow('SELECT * FROM crm.principal()'))

    async def test_two_tenant_exchange(self):
        app = create(self.trust)
        keys = ec.generate_private_key(ec.SECP256R1())
        headers = {'Origin':self.cfg.origin, 'X-Omni-Request':'1','Content-Type':'application/json'}
        async with app.app.router.lifespan_context(app.app), httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), headers=headers, base_url=self.cfg.origin) as client:
            for name in ('North','South'):
                fixture = SyntheticIdentity()
                fixture.provider = keys
                bridge = IdentityBridge(self.cfg, {'current':keys.public_key()}, self.signer, fixture.authorize)
                signed = await bridge.issue(fixture.proof(), 'provision')
                body = dict(name=name, zone='UTC', accent='iris', version=1)
                auth = {'Authorization':'Bearer '+signed}
                self.assertEqual((await client.post('/api/organizations', headers=auth, json=body)).status_code, 401)
                self.grants.add((fixture.tenant, fixture.member, fixture.operation, 'omniflow-provision'))
                response = await client.post('/api/organizations', headers=auth, json=body)
                self.assertEqual(response.status_code, 204)
                self.assertEqual((await client.post('/api/organizations', headers=auth, json=body)).status_code, 409)
                view = (await client.get('/api/workspace')).json()
                self.assertEqual(view['name'], name)
                self.assertEqual(view['capability'], 'workspace_owner')
                self.assertEqual(await app.app.state.runtime.fetchval('SELECT count(*) FROM crm.profile'), 0)
                client.cookies.clear()


if __name__ == '__main__':
    if len(sys.argv) != 2 or os.geteuid() == 0:
        raise SystemExit('Use an unprivileged account and the reviewed PostgreSQL bin directory')
    for key in list(os.environ):
        if key.startswith('PG'):
            del os.environ[key]
    unittest.main(argv=[sys.argv[0]], verbosity=2)

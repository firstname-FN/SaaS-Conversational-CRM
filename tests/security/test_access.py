"""Access lifecycle, isolated test cluster only. Assertions are synthetic, never printed."""
import asyncio
import json
import sys
import time
import unittest
from unittest.mock import patch
from pathlib import Path
from uuid import UUID, uuid4

import asyncpg
import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'services/api'))
from foundation import Trust, create


class AccessTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        socket = Path(sys.argv[1])
        self.assertTrue(str(socket).startswith('/tmp/of-pg-'))
        self.db = await asyncpg.connect(host=str(socket), database='postgres', ssl=False)
        self.addAsyncCleanup(self.db.close)
        self.assertEqual(await self.db.fetchval('SHOW listen_addresses'), '')
        # Reset only this isolated fixture's exchange counter between unrelated cases.
        await self.db.execute("DELETE FROM private.admission WHERE purpose='exchange'")
        self.signer = Ed25519PrivateKey.generate()
        self.origin = 'https://workspace.test'
        self.tenant, self.owner = uuid4(), uuid4()
        trust = Trust(self.origin, 'local-test', self.signer.public_key(), socket)
        self.app = app = create(trust)
        await self.enterAsyncContext(app.app.router.lifespan_context(app.app))
        self.owner_client, self.other = [await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),base_url=self.origin,
            headers={'Origin':self.origin,'X-Omni-Request':'1','Content-Type':'application/json'}
        )) for _ in range(2)]
        self.profile = dict(name='Isolated team',zone='UTC',accent='iris',version=1)
        self.assertEqual(await self.exchange(self.owner_client,self.owner,'provision'),204)
        self.view = await self.read(self.owner_client)

    async def exchange(self,client,subject,purpose,tenant=None, audience=None):
        now = int(time.time())
        claims = dict(iss='local-test',aud=audience or 'omniflow-'+purpose,iat=now,auth_time=now,
                      exp=now+60,jti=str(uuid4()),amr=['mfa'],email_verified=True,
                      workspace=str(tenant or self.tenant),sub=str(subject))
        route = {'provision':'organizations','join':'invitations/accept','session':'session'}[purpose]
        headers = {'Authorization':'Bearer '+jwt.encode(claims,self.signer,algorithm='EdDSA')}
        return (await client.post('/api/'+route,headers=headers,
                                  json=self.profile if purpose=='provision' else {})).status_code

    async def read(self,client):
        r = await client.get('/api/workspace')
        self.assertEqual(r.status_code,200)
        client.headers['X-Omni-Context'] = r.json()['view_id']
        return r.json()

    async def team(self,person,action='invite',role='readonly',client=None):
        return (await (client or self.owner_client).post('/api/team',json={
            'action':action,'person':str(person),'role':role})).status_code

    async def directory(self, client, kind):
        people = []
        after = None
        while True:
            response = await client.post('/api/team/page', json={'kind': kind, 'after': after})
            self.assertEqual(response.status_code, 200)
            page = response.json()
            rows = page['entries']
            self.assertLessEqual(len(rows), 25)
            for row in rows:
                self.assertEqual(row['expires_at'] is not None, kind == 'invitations')
                if people:
                    self.assertGreater(row['person'], people[-1])
                people.append(row['person'])
            after = page['next']
            if after is None:
                return people
            self.assertEqual(len(rows), 25)
            self.assertEqual(after, people[-1])

    async def test_independent_directory_pages(self):
        members = [uuid4() for _ in range(100)]
        admin = members[0]
        await self.db.execute('''INSERT INTO private.members(tenant,subject,capability)
            SELECT $1, unnest($2::uuid[]), 'readonly' ''', self.tenant, members[:98])
        await self.db.execute("UPDATE private.members SET capability='admin' WHERE tenant=$1 AND subject=$2",
                              self.tenant, admin)
        self.assertEqual(await self.exchange(self.other, admin, 'session'), 204)
        await self.read(self.other)
        pending = sorted(uuid4() for _ in range(27))
        for person in pending:
            self.assertEqual(await self.team(person), 204)
        for count in (99, 100, 101):
            if count > 99:
                await self.db.execute("INSERT INTO private.members(tenant,subject,capability) VALUES($1,$2,'readonly')",
                                      self.tenant, members[count-2])
            for client in (self.owner_client, self.other):
                self.assertEqual(await self.directory(client, 'members'),
                                 sorted(map(str, [self.owner, *members[:count-1]])))
                self.assertEqual(await self.directory(client, 'invitations'), list(map(str, pending)))
        self.assertEqual(await self.team(pending[-1], 'cancel', client=self.other), 403)
        self.assertEqual(await self.team(pending.pop(), 'cancel'), 204)
        self.assertEqual(await self.directory(self.owner_client, 'invitations'), list(map(str, pending)))
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.invites WHERE tenant=$1', self.tenant), 26)

    async def test_directory_view_and_scope(self):
        other_owner = uuid4()
        self.assertEqual(await self.exchange(self.other, other_owner, 'provision', uuid4()), 204)
        await self.read(self.other)
        self.assertEqual(await self.team(uuid4()), 204)
        self.assertEqual(await self.directory(self.other, 'invitations'), [])
        self.assertEqual(await self.directory(self.other, 'members'), [str(other_owner)])
        response = await self.other.post('/api/team/page', json={'kind': 'members'},
                                         headers={'X-Omni-Context': self.view['view_id']})
        self.assertEqual(response.status_code, 409)
        for body in ({'kind':'members','after':'invalid'}, {'kind':'all'}, {'kind':'members','tenant':str(self.tenant)}):
            self.assertEqual((await self.other.post('/api/team/page', json=body)).status_code, 422)

    async def test_directory_reads_preserve_idle_deadline(self):
        last_used = 'SELECT last_used FROM private.sessions WHERE tenant=$1'
        before = await self.db.fetchval(last_used, self.tenant)
        await self.directory(self.owner_client, 'members')
        await self.directory(self.owner_client, 'invitations')
        self.assertEqual(before, await self.db.fetchval(last_used, self.tenant))

    async def test_workspace_revoked_during_read(self):
        # Commit revocation on a separate connection after the role projections
        # have been read but before the response can leave the transaction.
        fetch = asyncpg.Connection.fetch
        async def revoke_after_activity(connection, query, *args, **kwargs):
            rows = await fetch(connection, query, *args, **kwargs)
            if 'crm.activity()' in query:
                await self.db.execute('UPDATE private.sessions SET revoked=true WHERE tenant=$1',self.tenant)
            return rows

        with patch.object(asyncpg.Connection, 'fetch', revoke_after_activity):
            response = await self.owner_client.get('/api/workspace')
        self.assertEqual(response.status_code,401)
        self.assertNotIn('controls',response.json())
        self.assertEqual((await self.owner_client.get('/api/workspace')).status_code,401)
        self.assertEqual(await self.exchange(self.owner_client,self.owner,'session'),204)
        restored = await self.read(self.owner_client)
        self.assertEqual(restored['pipeline'],{})
        self.assertEqual(restored['intake'],[])
        self.assertEqual(restored['agents'],[])
        self.assertEqual(restored['analytics']['contacts'],0)

    async def test_concurrent_profile_readback(self):
        changes = {**self.profile, 'name': 'Updated team'}
        results = await asyncio.gather(*(self.owner_client.put('/api/workspace', json=changes) for _ in range(2)))
        self.assertEqual(sorted(r.status_code for r in results), [200, 409])
        later = await self.read(self.owner_client)
        self.assertEqual(later['version'], self.view['version'] + 1)
        self.assertEqual(later['name'], changes['name'])
        self.assertEqual(sum(row['event'] == 'profile.updated' for row in later['events']), 1)

    async def test_seven_day_summary(self):
        member = uuid4()
        self.assertEqual(await self.team(member), 204)
        self.assertEqual(await self.exchange(self.other, member, 'join'), 204)
        await self.db.execute('DELETE FROM private.events WHERE tenant=$1', self.tenant)
        # Eight UTC days with distinct daily and per-person counts, only seven visible.
        for actor, weight in [(self.owner, 1), (member, 2)]:
            await self.db.execute('''INSERT INTO private.events(tenant,subject,event,happened_at)
                SELECT $1,$2,kind,(date_trunc('day',now() AT TIME ZONE 'UTC') - n*interval '1 day') AT TIME ZONE 'UTC'
                FROM generate_series(0,7) n CROSS JOIN (VALUES ('session.started'),('profile.updated')) e(kind)
                CROSS JOIN LATERAL generate_series(1,$3::int + CASE WHEN kind='session.started' THEN n ELSE 0 END)''',
                self.tenant, actor, weight)
        for client, base, actors in [(self.owner_client, 3, 2), (self.other, 2, 1)]:
            rows = (await self.read(client))['summary']
            self.assertEqual([row['signins'] for row in rows], [base+n*actors for n in range(6, -1, -1)])
            self.assertEqual([row['changes'] for row in rows], [base]*7)

    async def test_custom_accent(self):
        for color in ('#FFF', '#12345678', 'red', '123456', '#12345G', '#FFFFFF;display:none'):
            response = await self.owner_client.put('/api/workspace', json={**self.profile, 'accent':color})
            self.assertEqual(response.status_code, 422)
            with self.assertRaises(asyncpg.CheckViolationError):
                await self.db.execute("INSERT INTO crm.profile(tenant,name,accent,zone) VALUES($1,'Invalid',$2,'UTC')",
                                      self.tenant,color)
        for version, color in enumerate(('#FFda00', '#000000', '#FFFFFF', 'iris'), 1):
            body = {**self.profile, 'accent': color, 'version': version}
            self.assertEqual((await self.owner_client.put('/api/workspace', json=body)).status_code, 200)
            self.assertEqual((await self.read(self.owner_client))['accent'], color)

    async def test_name_policy(self):
        for name in ('   ', 'Family 👨‍👩‍👧', 'a'*61):
            response = await self.owner_client.put('/api/workspace', json={**self.profile, 'name':name})
            self.assertEqual(response.status_code, 422)
        for version, name in enumerate(('  शेगाव  ', '🌊'*60), 1):
            response = await self.owner_client.put('/api/workspace', json={**self.profile, 'version':version, 'name':name})
            self.assertEqual(response.status_code, 200)
            self.assertEqual((await self.read(self.owner_client))['name'], name.strip())

    async def test_provision_and_last_owner(self):
        self.assertEqual(self.view['capability'],'workspace_owner')
        self.assertNotIn('team', self.view)
        self.assertEqual(await self.directory(self.owner_client, 'members'), [str(self.owner)])
        self.assertEqual(await self.exchange(self.other,uuid4(),'provision'),409)
        self.assertEqual(await self.exchange(self.other,uuid4(),'provision',uuid4(),'omniflow-session'),401)
        self.assertEqual(await self.team(self.owner,'remove'),403)
        self.assertEqual(await self.team(uuid4(),role='workspace_owner'),422)
        admin = uuid4()
        self.assertEqual(await self.team(admin,role='admin'),204)
        self.assertEqual(await self.exchange(self.other,admin,'join'),204)
        self.assertEqual((await self.read(self.other))['capability'],'admin')
        self.assertEqual(await self.team(uuid4(),role='admin',client=self.other),403)
        self.assertEqual(await self.team(self.owner,'remove',client=self.other),403)
        self.assertEqual(await self.team(admin,'remove',role='admin'),204)
        self.assertEqual((await self.other.get('/api/workspace')).status_code,401)
        with self.assertRaises(asyncpg.CheckViolationError):
            await self.db.execute('UPDATE private.members SET active=false WHERE tenant=$1',self.tenant)

    async def test_owner_role_assignment(self):
        person = await self.member('readonly',self.other)
        route='/api/team/role'
        body=dict(person=str(person),previous='readonly',role='admin')
        self.assertEqual((await self.other.post(route,json=body)).status_code,403)
        self.assertEqual((await self.owner_client.post(route,json=dict(body,role='workspace_owner'))).status_code,422)
        self.assertEqual((await self.owner_client.post(route,json=body)).status_code,204)
        self.assertEqual((await self.other.get('/api/workspace')).status_code,401)
        self.assertEqual((await self.owner_client.post(route,json=body)).status_code,403)
        self.assertEqual(await self.exchange(self.other,person,'session'),204)
        self.assertEqual((await self.read(self.other))['capability'],'admin')
        self.assertEqual((await self.other.post(route,json=dict(body,person=str(self.owner)))).status_code,403)
        self.assertEqual(await self.team(uuid4(),client=self.other),204)
        self.assertEqual((await self.owner_client.post(route,json=dict(body,previous='admin',role='sales_agent'))).status_code,204)
        self.assertEqual(await self.directory(self.owner_client,'invitations'),[])
        self.assertEqual((await self.other.get('/api/workspace')).status_code,401)

    async def test_invitation_lifecycle(self):
        member = uuid4()
        self.assertEqual(await self.team(member),204)
        self.assertEqual(await self.team(member),403)
        self.assertEqual(await self.exchange(self.other,uuid4(),'join'),403)
        self.assertEqual(await self.exchange(self.other,member,'join',uuid4()),403)
        self.assertEqual(await self.exchange(self.other,member,'join'),204)
        self.assertEqual(await self.exchange(self.other,member,'join'),403)
        view = await self.read(self.other)
        self.assertNotIn('team', view)
        for kind in ('members', 'invitations'):
            response = await self.other.post('/api/team/page', json={'kind':kind})
            self.assertEqual(response.status_code, 403)
        self.assertEqual(view['summary'][0]['signins'],1)
        self.assertEqual((await self.read(self.owner_client))['summary'][0]['signins'],2)
        self.assertEqual(await self.team(uuid4(),client=self.other),403)
        self.assertEqual(await self.team(member,'remove'),204)
        self.assertEqual((await self.other.get('/api/workspace')).status_code,401)
        self.assertEqual(await self.exchange(self.other,member,'session'),401)

    async def test_cancel_expire_and_step_up(self):
        member = uuid4()
        self.assertEqual(await self.team(member),204)
        self.assertEqual(await self.team(member,'cancel'),204)
        self.assertEqual(await self.exchange(self.other,member,'join'),403)
        self.assertEqual(await self.team(member),204)
        await self.db.execute('UPDATE private.invites SET expires=now() WHERE tenant=$1',self.tenant)
        self.assertEqual(await self.exchange(self.other,member,'join'),403)
        await self.db.execute("UPDATE private.sessions SET verified_at=now()-interval '6 minutes' WHERE tenant=$1",self.tenant)
        self.assertEqual(await self.team(uuid4()),403)
        self.assertEqual((await self.owner_client.post('/api/passkeys/register/begin',json={})).status_code,403)

    async def test_shared_budget_and_private_logging(self):
        # Exhaust only the disposable shared ceremony budget; restore it for the next test.
        try:
            await self.db.execute("DELETE FROM private.admission WHERE purpose='start'")
            await self.db.fetchval("SELECT crm.admit('start')")
            await self.db.execute("UPDATE private.admission SET attempts=60 WHERE purpose='start'")
            with self.assertLogs('omni.operations',level='INFO') as logs:
                result=await self.other.post('/api/passkeys/login/begin',json={'note':'omit-this-marker'})
            self.assertEqual(result.status_code,429)
            self.assertNotIn('omit-this-marker',str(logs.output))
            self.assertIn(result.headers['x-request-id'],str(logs.output))
            self.assertEqual((await self.owner_client.delete('/api/session')).status_code,204)
        finally:
            await self.db.execute("DELETE FROM private.admission WHERE purpose='start'")

    async def test_device_scope_and_challenge_consumption(self):
        self.assertEqual(await self.exchange(self.other,self.owner,'session'),204)
        second = await self.read(self.other)
        self.assertEqual(len(second['devices']),2)
        revoke = '/api/devices/revoke'
        for ref,code in [(str(uuid4()),403),(self.view['view_id'],403),(second['view_id'],204)]:
            r=await self.owner_client.post(revoke,json={'kind':'session','ref':ref})
            self.assertEqual(r.status_code,code)
        self.assertEqual((await self.other.get('/api/workspace')).status_code,401)
        path = '/api/passkeys/register/'
        self.assertEqual((await self.other.post(path+'begin',json={})).status_code,401)
        r=await self.owner_client.post(path+'begin',json={})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()['authenticatorSelection']['userVerification'],'required')
        self.assertEqual((await self.owner_client.post(path+'finish',json={})).status_code,401)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.ceremonies'),0)
        r=await self.other.post('/api/passkeys/login/begin',json={})
        self.assertEqual(r.json()['userVerification'],'required')
        self.assertEqual((await self.other.post('/api/passkeys/login/finish',json={})).status_code,401)

    def intent(self, **changes):
        return {**dict(operation=str(uuid4()), reference='TEST-1', label='Synthetic contact',
                       interest='First enquiry', priority='normal'), **changes}

    async def test_enquiry_receipts_and_history(self):
        post = self.owner_client.post
        body = self.intent()
        first, retry = await asyncio.gather(*(post('/api/enquiries',json=body) for _ in range(2)))
        self.assertEqual((first.status_code,retry.status_code),(200,200))
        self.assertEqual(first.json(),retry.json())
        for changed in [dict(body,interest='Mismatch'),self.intent(label='Name conflict')]:
            self.assertEqual((await post('/api/enquiries',json=changed)).status_code,409)
        other = await post('/api/enquiries',json=self.intent(priority='high',interest='Second'))
        self.assertNotEqual(first.json(),other.json())
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.contacts WHERE tenant=$1',self.tenant),1)
        self.assertEqual((await self.read(self.owner_client))['pipeline'], {'new':2})
        change = dict(first.json(),previous='new')
        results = await asyncio.gather(*(post('/api/enquiries/advance',json=change) for _ in range(2)))
        self.assertEqual(sorted(r.status_code for r in results),[204,409])
        change['previous']='qualified'
        self.assertEqual((await post('/api/enquiries/advance',json=change)).status_code,204)
        view = await self.read(self.owner_client)
        self.assertEqual(view['pipeline'],{'new':1,'closed':1})
        self.assertEqual([row['event'] for row in view['events'][:4]],
                         ['enquiry.closed','enquiry.qualified','enquiry.created','enquiry.created'])
        for bad in (self.intent(tenant=str(uuid4())),self.intent(label=' '),self.intent(interest='a\nb'),
                    self.intent(reference='invalid ref'),self.intent(priority='other')):
            self.assertEqual((await post('/api/enquiries',json=bad)).status_code,422)
        self.assertEqual((await post('/api/enquiries',json=body,headers={'X-Omni-Context':str(uuid4())})).status_code,409)
        await self.db.execute("UPDATE private.sessions SET verified_at=now()-interval '6 minutes' WHERE tenant=$1",self.tenant)
        self.assertEqual((await post('/api/enquiries',json=self.intent())).status_code,403)

    async def test_pipeline_assignment_and_isolation(self):
        agent = uuid4()
        self.assertEqual(await self.team(agent,role='sales_agent'),204)
        self.assertEqual(await self.exchange(self.other,agent,'join'),204)
        await self.read(self.other)
        post = self.owner_client.post
        self.assertEqual((await post('/api/enquiries',json=self.intent(assigned=str(uuid4())))).status_code,409)
        owned = (await post('/api/enquiries',json=self.intent(assigned=str(agent)))).json()
        hidden = (await post('/api/enquiries',json=self.intent())).json()
        self.assertEqual((await self.read(self.other))['pipeline'],{'new':1})
        rows = (await self.other.post('/api/enquiries/page',json={})).json()['entries']
        self.assertEqual([r['id'] for r in rows],[owned['id']])
        for item,code in ((hidden,409),(owned,204)):
            r = await self.other.post('/api/enquiries/advance',json=dict(item,previous='new'))
            self.assertEqual(r.status_code,code)
        self.assertEqual(await self.team(agent,'remove'),204)
        self.assertEqual((await self.other.post('/api/enquiries/page',json={})).status_code,401)
        self.assertEqual(await self.team(agent,role='sales_agent'),204)
        self.assertEqual(await self.exchange(self.other,agent,'join'),204)
        self.assertEqual((await self.read(self.other))['pipeline'],{})
        self.assertEqual(await self.exchange(self.other,self.owner,'provision',tenant=uuid4()),204)
        self.assertEqual((await self.read(self.other))['pipeline'],{})
        self.assertEqual((await self.other.post('/api/enquiries/advance',json=dict(hidden,previous='new'))).status_code,409)
        self.assertEqual((await self.other.post('/api/enquiries',json=self.intent(label='Different tenant'))).status_code,200)

    async def test_pipeline_search_and_local_sample(self):
        post = self.owner_client.post
        for n in range(21):
            result = await post('/api/enquiries',json=self.intent(interest=f'Item {n}'))
            self.assertEqual(result.status_code,200)
        ids = set()
        after = None
        for count in (10,10,1):
            page = (await post('/api/enquiries/page',json={'after':after})).json()
            self.assertEqual(len(page['entries']),count)
            ids.update(r['id'] for r in page['entries'])
            after = page['next']
        self.assertEqual(len(ids),21)
        self.assertIsNone(after)
        async def sample():
            start = time.perf_counter()
            response = await post('/api/enquiries/page',json={'term':'item 0','phase':'new'})
            self.assertEqual(response.status_code,200)
            self.assertEqual([r['interest'] for r in response.json()['entries']],['Item 0'])
            return 1000*(time.perf_counter()-start)
        times = []
        for _ in range(5):
            times.extend(await asyncio.gather(*(sample() for _ in range(4))))
        print(f'Local search (20 requests, concurrency 4) p50={sorted(times)[9]:.1f}ms p95={sorted(times)[18]:.1f}ms',file=sys.stderr)

    async def member(self, role, client=None):
        person = uuid4()
        await self.db.execute('INSERT INTO private.members(tenant,subject,capability) VALUES($1,$2,$3)',self.tenant,person,role)
        if client:
            self.assertEqual(await self.exchange(client,person,'session'),204)
            await self.read(client)
        return person

    async def seed_workspace_matrix(self):
        # Same people, same code, different contacts. Exercise the restricted API, not fixture reads.
        people = {role: uuid4() for role in ('admin', 'supervisor', 'sales_agent', 'readonly', 'content_manager')}
        tenants = (self.tenant, uuid4())
        items = []
        for index, tenant in enumerate(tenants):
            owner = self.owner_client
            if index:
                self.assertEqual(await self.exchange(owner, self.owner, 'provision', tenant), 204)
                await self.read(owner)
            await self.db.executemany('INSERT INTO private.members(tenant,subject,capability) VALUES($1,$2,$3)',
                                      [(tenant, person, role) for role, person in people.items()])
            agent = str(people['sales_agent'])
            for role in ('supervisor', 'readonly'):
                link = dict(viewer=str(people[role]), agent=agent, enabled=True)
                self.assertEqual((await owner.post('/api/team/scope', json=link)).status_code, 204)
            capture = self.intent(label=f'Local {index}', assigned=agent, priority='high')
            item = await owner.post('/api/enquiries', json=capture)
            self.assertEqual(item.status_code, 200)
            items.append(item.json())
            self.assertEqual((await owner.post('/api/enquiries', json=self.intent(reference='PRIVATE'))).status_code, 200)

        return tenants, people, items

    async def test_concurrent_role_isolation(self):
        # Twelve independent cookie jars on one four-connection runtime pool.
        tenants, people, items = await self.seed_workspace_matrix()
        clients = []
        for role, person in dict(people, workspace_owner=self.owner).items():
            for index, tenant in enumerate(tenants):
                client = await self.enterAsyncContext(httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=self.app),base_url=self.origin,
                    headers={'Origin':self.origin,'X-Omni-Request':'1','Content-Type':'application/json'}))
                self.assertEqual(await self.exchange(client,person,'session',tenant),204)
                self.assertEqual((await self.read(client))['capability'],role)
                clients.append((client,index,role))

        async def check(client,index,role):
            start = time.perf_counter()
            response = await client.post('/api/enquiries/page',json={})
            duration = time.perf_counter()-start
            if role == 'content_manager':
                self.assertEqual(response.status_code,403)
            else:
                self.assertEqual(response.status_code,200)
                rows = response.json()['entries']
                self.assertEqual(len(rows),2 if role in ('workspace_owner','admin') else 1)
                self.assertEqual(rows[-1]['id'],items[index]['id'])
                self.assertEqual(rows[-1]['label'],'Masked contact' if role=='readonly' else f'Local {index}')
                self.assertNotIn(items[1-index]['id'],[row['id'] for row in rows])
            return duration

        times = []
        for _ in range(5):
            times.extend(await asyncio.gather(*(check(*case) for case in clients)))
            clients.reverse()
        print(f'Mixed-role reads (60 offers including 10 expected denials) p95={sorted(times)[56]*1000:.1f}ms',
              file=sys.stderr)

    async def test_product_workspace_matrix(self):
        tenants, people, items = await self.seed_workspace_matrix()
        for index, tenant in enumerate(tenants):
            for role, person in dict(people, workspace_owner=self.owner).items():
                with self.subTest(workspace=index, role=role):
                    self.assertEqual(await self.exchange(self.other, person, 'session', tenant), 204)
                    view = await self.read(self.other)
                    post = self.other.post
                    manager = role in ('workspace_owner', 'admin')
                    masked = role == 'readonly'
                    crm = role != 'content_manager'
                    self.assertEqual('controls' in view, manager)
                    self.assertEqual((await post('/api/console/state',json={})).status_code,200 if manager else 403)
                    self.assertEqual('intake' in view, crm and not masked)
                    self.assertEqual('agents' in view, manager or role=='supervisor')
                    self.assertEqual('pipeline' in view, crm)
                    self.assertEqual('analytics' in view, crm and not masked)
                    if 'analytics' in view:
                        self.assertEqual(view['analytics']['contacts'], 2 if manager else 1)
                        self.assertEqual(view['analytics']['urgent'], 1)
                    page = await post('/api/enquiries/page', json={})
                    self.assertEqual(page.status_code, 200 if crm else 403)
                    if crm:
                        rows = page.json()['entries']
                        self.assertEqual(len(rows), 2 if manager else 1)
                        self.assertEqual(rows[-1]['id'], items[index]['id'])
                        self.assertEqual(rows[-1]['label'], 'Masked contact' if masked else f'Local {index}')
                        self.assertNotIn(items[1-index]['id'], [row['id'] for row in rows])
                    detail = await post('/api/contacts/detail', json={'reference':'TEST-1'})
                    self.assertEqual(detail.status_code, 200 if manager else 403)
                    if manager:
                        self.assertEqual(detail.json()['label'], f'Local {index}')
                    export = await post('/api/contacts/export', json={'references':['TEST-1']})
                    self.assertEqual(export.status_code, 409 if role == 'workspace_owner' else 403)
                    for n, item in enumerate(items):
                        deal = await post('/api/deals/detail', json=item)
                        self.assertEqual(deal.status_code, (200 if n == index else 409) if crm and not masked else 403)
                    change = dict(items[1-index], previous='new')
                    advance = await post('/api/enquiries/advance', json=change)
                    self.assertEqual(advance.status_code, 409 if manager or role == 'sales_agent' else 403)
                    self.assertEqual((await self.other.delete('/api/session')).status_code, 204)
                    self.assertEqual((await post('/api/contacts/page', json={})).status_code, 401)
        for tenant in tenants:
            self.assertEqual(await self.db.fetchval("SELECT count(*) FROM private.enquiries WHERE tenant=$1 AND stage='new'", tenant), 2)
            self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.exports WHERE tenant=$1', tenant), 0)

    async def test_product_contact_lifecycle(self):
        post = self.owner_client.post
        await self.member('admin',self.other)
        intake = self.intent()
        receipt = (await post('/api/enquiries',json=intake)).json()
        ref = {'reference':'TEST-1'}
        edit = dict(ref,revision=1,label='New label',fields={'region':'West'})
        self.assertEqual((await post('/api/contacts/edit',json=edit)).status_code,204)
        self.assertEqual((await post('/api/contacts/edit',json=edit)).status_code,409)
        self.assertEqual((await post('/api/contacts/edit',json=dict(edit,fields={'bad key':'x'}))).status_code,422)
        self.assertEqual((await post('/api/contacts/page',json={'term':'new label'})).json()['entries'][0]['revision'],2)
        detail = (await post('/api/contacts/detail',json=ref)).json()
        self.assertEqual(detail['fields'],edit['fields'])
        path = '/api/contacts/privacy'
        self.assertEqual((await post(path,json=dict(ref,revision=2,action='grant'))).status_code,422)
        for rev,action in enumerate(('grant','withdraw','restrict'),2):
            body = dict(ref,revision=rev,action=action,evidence=str(uuid4()) if action=='grant' else None)
            self.assertEqual((await post(path,json=body)).status_code,204)
        self.assertEqual((await post('/api/enquiries',json=dict(intake,label='New label'))).status_code,409)
        self.assertEqual((await post('/api/enquiries/advance',json=dict(receipt,previous='new'))).status_code,409)
        erase = dict(ref,revision=5,action='erase')
        self.assertEqual((await self.other.post(path,json=erase)).status_code,409)
        self.assertEqual((await post('/api/enquiries/page',json={})).json()['entries'],[])
        self.assertEqual((await post('/api/deals/detail',json=receipt)).status_code,409)
        self.assertEqual((await post('/api/enquiries',json=self.intent(label='New label'))).status_code,409)
        await self.db.execute('UPDATE private.contacts SET legal_hold=true WHERE tenant=$1',self.tenant)
        self.assertEqual((await self.other.post(path,json=erase)).status_code,409)
        self.assertEqual((await post(path,json=erase)).status_code,409)
        await self.db.execute('UPDATE private.contacts SET legal_hold=false WHERE tenant=$1',self.tenant)
        self.assertEqual((await post(path,json=erase)).status_code,204)
        detail = (await post('/api/contacts/detail',json=ref)).json()
        self.assertEqual((detail['lifecycle'],detail['label'],detail['fields']),('erased','Redacted',{}))
        self.assertEqual([r['decision'] for r in detail['receipts']],['restrict','withdraw','grant'])
        self.assertEqual(await self.db.fetchval('SELECT interest FROM private.enquiries WHERE tenant=$1',self.tenant),'Redacted')

    async def test_product_team_and_masking(self):
        post = self.owner_client.post
        a,b = await self.member('sales_agent'),await self.member('sales_agent')
        item = (await post('/api/enquiries',json=self.intent(assigned=str(a)))).json()
        await post('/api/enquiries',json=self.intent(assigned=str(b),interest='Other'))
        async def link(person,agent,enabled=True):
            data=dict(viewer=str(person),agent=str(agent),enabled=enabled)
            self.assertEqual((await post('/api/team/scope',json=data)).status_code,204)
        reader = await self.member('readonly',self.other)
        await link(reader,a)
        page = '/api/enquiries/page'
        masked = (await self.other.post(page,json={})).json()['entries']
        self.assertEqual(len(masked),1)
        self.assertEqual(masked[0]['label'],'Masked contact')
        self.assertTrue(all(masked[0][key] is None for key in ('assigned','reference','interest')))
        self.assertEqual((await self.other.post(page,json={'term':'First'})).json()['entries'],[])
        self.assertNotIn('analytics',await self.read(self.other))
        self.assertEqual((await self.other.post('/api/deals/detail',json=item)).status_code,403)
        self.assertEqual((await self.other.post('/api/contacts/page',json={})).status_code,403)
        await link(reader,a,False)
        self.assertEqual((await self.other.post(page,json={})).status_code,403)
        sup = await self.member('supervisor',self.other)
        await link(sup,a)
        self.assertEqual((await self.read(self.other))['pipeline'],{'new':1})
        move = dict(item,revision=1,action='assign',agent=str(b))
        path='/api/deals/change'
        self.assertEqual((await self.other.post(path,json=move)).status_code,409)
        await link(sup,b)
        self.assertEqual((await self.other.post(path,json=move)).status_code,204)
        self.assertEqual((await self.other.post(path,json=move)).status_code,409)
        await link(sup,b,False)
        self.assertEqual((await self.other.post(page,json={})).json()['entries'],[])
        self.assertEqual((await post(path,json=dict(move,revision=2,agent=str(a)))).status_code,204)
        await self.db.execute('UPDATE private.members SET active=false WHERE tenant=$1 AND subject=$2',self.tenant,a)
        self.assertEqual((await self.other.post(page,json={})).status_code,403)

    async def test_product_deal_history(self):
        post = self.owner_client.post
        item = (await post('/api/enquiries',json=self.intent())).json()
        path='/api/deals/change'
        body = dict(item,revision=1,action='open',amount_minor=15000)
        self.assertEqual((await post(path,json=body)).status_code,409)
        self.assertEqual((await post('/api/enquiries/advance',json=dict(item,previous='new'))).status_code,204)
        results = await asyncio.gather(*(post(path,json=dict(body,revision=2)) for _ in range(2)))
        self.assertEqual(sorted(r.status_code for r in results),[204,409])
        self.assertEqual((await post('/api/enquiries/advance',json=dict(item,previous='qualified'))).status_code,409)
        self.assertEqual((await self.read(self.owner_client))['analytics']['forecast'],'15000')
        self.assertEqual((await post(path,json=dict(item,revision=3,action='won'))).status_code,409)
        for n,action in enumerate(('proposal','won'),3):
            self.assertEqual((await post(path,json=dict(item,revision=n,action=action))).status_code,204)
        detail = (await post('/api/deals/detail',json=item)).json()
        self.assertEqual([e['action'] for e in detail['history']],
                         ['enquiry.created','enquiry.qualified','deal.open','deal.proposal','deal.won'])
        self.assertEqual((await self.read(self.owner_client))['analytics']['won_value'],'15000')
        for phase,n in [('lost',0),('won',1)]:
            result = await post('/api/enquiries/page',json={'deal':phase})
            self.assertEqual(len(result.json()['entries']),n)
        self.assertEqual(await self.exchange(self.other,self.owner,'provision',tenant=uuid4()),204)
        await self.read(self.other)
        self.assertEqual((await self.other.post('/api/deals/detail',json=item)).status_code,409)
        self.assertEqual((await self.other.post('/api/contacts/detail',json={'reference':'TEST-1'})).status_code,409)

    async def test_product_policy_transfer_and_limits(self):
        post=self.owner_client.post
        batch = '/api/contacts/import'
        rows = [dict(reference='S1',label='First'),dict(reference='S2',label='Second')]
        self.assertEqual((await post(batch,json={'rows':rows})).status_code,409)
        await self.db.execute('CREATE ROLE staff_a LOGIN; CREATE ROLE staff_b LOGIN; GRANT of_operator TO staff_a, staff_b')
        try:
            await self.db.execute('SET SESSION AUTHORIZATION staff_a')
            ticket = await self.db.fetchval("SELECT crm.propose_policy($1,'team',2)",self.tenant)
            apply = "SELECT crm.confirm_policy($1,$2,'team',2)"
            self.assertFalse(await self.db.fetchval(apply,ticket,self.tenant))
            await self.db.execute('RESET SESSION AUTHORIZATION; SET SESSION AUTHORIZATION staff_b')
            self.assertTrue(await self.db.fetchval(apply,ticket,self.tenant))
            self.assertFalse(await self.db.fetchval(apply,ticket,self.tenant))
        finally:
            await self.db.execute('RESET SESSION AUTHORIZATION')
        self.assertEqual((await post(batch,json={'rows':rows+rows[:1]})).status_code,409)
        self.assertEqual((await self.read(self.owner_client))['controls']['used'],0)
        self.assertEqual((await post(batch,json={'rows':rows})).status_code,204)
        self.assertEqual((await post('/api/enquiries',json=self.intent())).status_code,429)
        self.assertEqual((await self.read(self.owner_client))['controls']['used'],2)
        await self.member('admin',self.other)
        export='/api/contacts/export'
        request={'references':['S1']}
        self.assertEqual((await post(export,json=request)).status_code,409)
        self.assertEqual((await self.other.post(export,json=request)).status_code,403)
        consent = dict(reference='S1',action='grant',revision=1,evidence=str(uuid4()))
        self.assertEqual((await post('/api/contacts/privacy',json=consent)).status_code,204)
        path='/api/contacts/decision'
        for withdraw in (False,True):
            ticket=(await post(export,json=request)).json()['ticket']
            approve=dict(action='approve',ticket=ticket)
            collect=dict(action='collect',ticket=ticket)
            self.assertEqual((await post(path,json=approve)).status_code,422)
            self.assertEqual((await self.other.post(path,json=approve)).status_code,422)
            if withdraw:
                self.assertEqual((await post('/api/contacts/privacy',json=dict(reference='S1',revision=2,action='withdraw'))).status_code,204)
            else:
                self.assertEqual((await post(path,json=collect)).json(),rows[:1])
            self.assertEqual((await post(path,json=collect)).status_code,409)

    async def test_product_transfer_rechecks(self):
        post=self.owner_client.post
        await self.db.execute("UPDATE private.tenants SET plan='team',contact_limit=1 WHERE id=$1",self.tenant)
        admin=await self.member('admin',self.other)
        batch = '/api/contacts/import'
        rows = [dict(reference='A',label='First'),dict(reference='B',label='Second')]
        self.assertEqual((await post(batch,json={'rows':rows})).status_code,429)
        self.assertEqual((await self.read(self.owner_client))['controls']['used'],0)
        self.assertEqual((await post(batch,json={'rows':rows[:1]})).status_code,204)
        consent = dict(reference='A',revision=1,evidence=str(uuid4()),action='grant')
        self.assertEqual((await post('/api/contacts/privacy',json=consent)).status_code,204)
        self.assertEqual((await post('/api/contacts/privacy',json=dict(consent,revision=2))).status_code,409)
        path='/api/contacts/decision'
        for attempt in ('expire','remove'):
            ticket=(await post('/api/contacts/export',json={'references':['A']})).json()['ticket']
            self.assertEqual((await self.other.post(path,json=dict(action='cancel',ticket=ticket))).status_code,403)
            if attempt=='expire':
                await self.db.execute('UPDATE private.exports SET expires=now() WHERE tenant=$1',self.tenant)
            elif attempt=='remove':
                await self.db.execute('UPDATE private.members SET active=false WHERE tenant=$1 AND subject=$2',self.tenant,admin)
                self.assertEqual((await post(path,json=dict(action='collect',ticket=ticket))).status_code,200)
                continue
            self.assertEqual((await post(path,json=dict(action='collect',ticket=ticket))).status_code,409)
        edit=dict(reference='A',revision=2,label='Replacement',fields={})
        self.assertEqual((await post('/api/contacts/edit',json=edit)).status_code,204)
        detail=(await post('/api/contacts/detail',json={'reference':'A'})).json()
        self.assertEqual(detail['consent'],'withdrawn')
        await self.db.execute("UPDATE private.sessions SET verified_at=now()-interval '7 minutes' WHERE tenant=$1",self.tenant)
        self.assertEqual((await post('/api/contacts/export',json={'references':['A']})).status_code,403)

    async def test_product_wallet(self):
        op=uuid4()
        await self.db.execute("INSERT INTO private.budgets VALUES($1,'INR',100,90,0)",self.tenant)
        self.assertTrue(await self.db.fetchval("SELECT private.reserve($1,$2,'INR',40)",self.tenant,op))
        wallet=(await self.read(self.owner_client))['controls']['wallet']
        self.assertEqual(wallet['available'],'50')
        await self.member('admin',self.other)
        self.assertIsNone((await self.read(self.other))['controls']['wallet'])
        try:
            await self.db.execute('SET ROLE of_api')
            with self.assertRaises(asyncpg.InsufficientPrivilegeError):
                await self.db.fetchval('SELECT crm.release_hold($1,$2)',self.tenant,op)
            await self.db.execute('RESET ROLE; SET ROLE of_operator')
            for _ in range(2):
                self.assertTrue(await self.db.fetchval('SELECT crm.release_hold($1,$2)',self.tenant,op))
        finally:
            await self.db.execute('RESET ROLE')
        wallet=(await self.read(self.owner_client))['controls']['wallet']
        self.assertEqual(wallet['available'],'90')
        self.assertFalse(await self.db.fetchval("SELECT private.reserve($1,$2,'INR',40)",self.tenant,op))
        self.assertEqual([x['kind'] for x in wallet['entries']],['release','hold'])

    async def test_intake_window_and_contact_history(self):
        post = self.owner_client.post
        agent = await self.member('sales_agent', self.other)
        for code, priority in [('ABC','normal'),('ABC2','high'),('ABC','high')]:
            body = self.intent(reference=code, priority=priority, assigned=str(agent) if priority=='high' else None)
            self.assertEqual((await post('/api/enquiries',json=body)).status_code, 200)
        page = '/api/enquiries/page'
        await self.db.execute("UPDATE private.enquiries SET created_at=now()-interval '8 days' WHERE tenant=$1 AND reference='ABC2'", self.tenant)
        view = await self.read(self.owner_client)
        self.assertEqual(view['agents'], [str(agent)])
        self.assertEqual(sum(r['total'] for r in view['intake']),3)
        self.assertEqual(sum(r['total'] for r in (await self.read(self.other))['intake']),2)
        for filters, count in [({'reference':'ABC'},2),({'priority':'high','days':7},1),({'days':30},3)]:
            self.assertEqual(len((await post(page,json=filters)).json()['entries']),count)
        self.assertEqual((await post(page,json={'days':8})).status_code,422)
        self.assertEqual((await self.other.post(page,json={'reference':'ABC'})).json()['entries'],[])
        self.assertEqual((await post('/api/contacts/privacy',json=dict(reference='ABC',revision=1,action='restrict'))).status_code,204)
        self.assertEqual((await post(page,json={'reference':'ABC'})).json()['entries'],[])
        self.assertEqual(sum(r['total'] for r in (await self.read(self.owner_client))['intake']),1)

    async def test_direct_owner_isolation(self):
        await self.db.execute("UPDATE private.tenants SET plan='team' WHERE id=$1",self.tenant)
        post=self.owner_client.post
        self.assertEqual((await post('/api/contacts/import',json={'rows':[{'reference':'A','label':'Sample'}]})).status_code,204)
        consent=dict(reference='A',revision=1,evidence=str(uuid4()),action='grant')
        self.assertEqual((await post('/api/contacts/privacy',json=consent)).status_code,204)
        export, key='/api/contacts/export','/api/console/request'
        batch=dict(references=['A'])
        grant=dict(kind='hook',label='Only here',scope='deal.won',target='local-receipt',days=1)
        for endpoint,body in [(export,batch),(key,grant)]:
            for override in (dict(reviewer=str(uuid4())),dict(tenant=str(uuid4()))):
                self.assertEqual((await post(endpoint,json={**body,**override})).status_code,422)
        ticket=(await post(export,json=batch)).json()['ticket']
        item=(await post(key,json=grant)).json()['id']
        self.assertEqual((await post('/api/console/state',json={})).json()['clients'][0]['state'],'active')
        self.assertTrue(await self.db.fetchval('SELECT reviewer IS NULL AND assigned IS NULL FROM private.clients WHERE id=$1',UUID(item)))
        for foreign in (False,True):
            if foreign:
                self.assertEqual(await self.exchange(self.other,self.owner,'provision',uuid4()),204)
            else:
                await self.member('admin',self.other)
            self.assertIsNone((await self.read(self.other))['controls']['requests'])
            for action in ('collect','cancel'):
                r=await self.other.post('/api/contacts/decision',json=dict(ticket=ticket,action=action))
                self.assertEqual(r.status_code,409 if foreign else 403)
            for action in ('pause','revoke','test'):
                r=await self.other.post('/api/console/decision',json=dict(id=item,revision=1,action=action))
                self.assertEqual(r.status_code,409 if foreign else 403)
        results=await asyncio.gather(*(post('/api/contacts/decision',json=dict(ticket=ticket,action='collect')) for _ in range(2)))
        self.assertEqual(sorted(r.status_code for r in results),[200,409])

    async def test_ingestion_boundary(self):
        await self.db.execute("UPDATE private.tenants SET plan='team' WHERE id=$1",self.tenant)
        post=self.owner_client.post
        for path in ('/api/contacts/import','/api/enquiries'):
            for content in (b'{"rows":[],"rows":[]}',b'{"label":NaN}',b'\xff',b'['*1200+b']'*1200):
                self.assertEqual((await post(path,content=content)).status_code,422)
        row=dict(reference='SAFE',label='Office & Co')
        for extra in (dict(tenant=str(uuid4())),dict(consent='granted'),dict(label={'value':'x'}),dict(label='a\0b')):
            self.assertEqual((await post('/api/contacts/import',json=dict(rows=[dict(row,**extra)]))).status_code,422)
        self.assertEqual((await self.read(self.owner_client))['controls']['used'],0)
        self.assertEqual((await post('/api/contacts/import',json=dict(rows=[row]))).status_code,204)

    async def test_console_review_and_limits(self):
        post = self.owner_client.post
        admin = await self.member('admin',self.other)
        request, decision, state = ('/api/console/'+path for path in ('request','decision','state'))
        key = dict(kind='key',label='Reporting',scope='totals:read',target='none',days=1)
        self.assertEqual((await self.other.post(request,json=key)).status_code,403)
        for bad in (dict(target='local-receipt'),dict(scope='other'),dict(days=True),dict(url='external'),dict(label='')):
            self.assertEqual((await post(request,json={**key,**bad})).status_code,422)
        result = await post(request,json=key)
        self.assertEqual(result.status_code,200)
        self.assertEqual((await post(request,json=key)).status_code,409)
        item = result.json()
        self.assertEqual((await post(decision,json=dict(item,revision=1,action='approve'))).status_code,422)
        self.assertEqual((await post(decision,json=dict(item,revision=1,action='test'))).status_code,409)
        for n in range(10):
            probe = 'pipeline:read' if n%2 else 'totals:read'
            check = dict(item,revision=n+1,action='test',probe=probe)
            self.assertEqual((await post(decision,json=check)).status_code,204)
        outcomes = [r['outcome'] for r in (await post(state,json={})).json()['log']]
        self.assertEqual(outcomes[:10], ['scope denied','scope allowed']*5)
        self.assertEqual((await post(decision,json=dict(item,revision=11,action='test',probe='totals:read'))).status_code,409)
        self.assertEqual((await post(decision,json=dict(item,revision=11,action='revoke'))).status_code,204)
        self.assertEqual((await post(decision,json=dict(item,revision=12,action='approve'))).status_code,422)
        hook = dict(kind='hook',label='Alerts',scope='deal.won',target='local-rejection',days=7)
        item = (await post(request,json=hook)).json()
        self.assertEqual((await self.other.post(decision,json=dict(item,revision=1,action='approve'))).status_code,422)
        self.assertEqual((await post(decision,json=dict(item,revision=1,action='test'))).status_code,204)
        stored = (await post(state,json={})).json()
        self.assertEqual(stored['log'][0]['outcome'],'simulated rejection')
        self.assertEqual(stored['clients'][1]['state'],'revoked')
        self.assertEqual((await post(decision,json=dict(item,revision=2,action='pause'))).status_code,204)
        self.assertEqual((await post(decision,json=dict(item,revision=3,action='test'))).status_code,409)
        await self.db.execute('UPDATE private.members SET active=false WHERE tenant=$1 AND subject=$2',self.tenant,admin)
        self.assertEqual((await post(state,json={})).json()['clients'][0]['state'],'paused')
        self.assertEqual((await self.other.post(state,json={})).status_code,401)

    async def test_revoked_key_removal(self):
        owner = self.owner_client
        await self.member('admin',self.other)
        endpoint = '/api/console/key'
        key = dict(kind='key',label='Old report',scope='totals:read',target='none',days=1)
        async def request(body):
            result = await owner.post('/api/console/request',json=body)
            self.assertEqual(result.status_code,200)
            return result.json()['id']
        async def remove(item, rev, client=owner):
            return (await client.request('DELETE',endpoint,json=dict(id=item,revision=rev))).status_code
        async def revoke(item, rev):
            result = await owner.post('/api/console/decision',json=dict(id=item,revision=rev,action='revoke'))
            self.assertEqual(result.status_code,204)
        item = await request(key)
        self.assertEqual(await remove(item,1),409)
        self.assertEqual(await remove(item,2),409)
        await revoke(item,1)
        self.assertEqual(await remove(item,1),409)
        self.assertEqual(await remove(item,2,self.other),403)
        self.assertEqual(await self.exchange(self.other,self.owner,'provision',tenant=uuid4()),204)
        await self.read(self.other)
        self.assertEqual(await remove(item,2,self.other),409)
        results = await asyncio.gather(remove(item,2),remove(item,2))
        self.assertEqual(sorted(results),[204,409])
        data = (await owner.post('/api/console/state',json={})).json()
        self.assertEqual(data['clients'],[])
        self.assertNotIn(key['label'],str(data))
        self.assertEqual([e['outcome'] for e in data['log']],['deleted','revoked','activated'])
        self.assertTrue(all(e['client']==item for e in data['log']))
        self.assertFalse(await self.db.fetchval('SELECT EXISTS(SELECT FROM private.clients WHERE id=$1)',UUID(item)))
        hook = await request(dict(kind='hook',label='Sim',scope='deal.won',target='local-receipt',days=1))
        await revoke(hook,1)
        self.assertEqual(await remove(hook,2),409)
        replacement = await request(key)
        self.assertNotEqual(replacement,item)
        await revoke(replacement,1)
        await self.db.execute("UPDATE private.sessions SET verified_at=now()-interval '6 minutes' WHERE tenant=$1",self.tenant)
        self.assertEqual(await remove(replacement,2),403)

    async def test_brand_and_console_isolation(self):
        post=self.owner_client.post
        brand, state, request, decision = ('/api/console/'+path for path in ('brand','state','request','decision'))
        change = dict(revision=1,agency='Local group',slug='local-group',units=['east','west'])
        self.assertEqual((await post(brand,json=dict(change,units=['east','east']))).status_code,409)
        self.assertEqual((await post(brand,json=dict(change,slug='other.test'))).status_code,422)
        self.assertEqual((await post(brand,json=change)).status_code,204)
        self.assertEqual((await post(brand,json=change)).status_code,409)
        self.assertEqual((await post(state,json={})).json()['brand'],dict(change,revision=2))
        body = dict(kind='hook',label='Local',scope='enquiry.created',target='local-receipt',days=30)
        item = (await post(request,json=body)).json()
        self.assertEqual((await post(state,json={},headers={'X-Omni-Context':str(uuid4())})).status_code,409)
        self.assertEqual(await self.exchange(self.other,self.owner,'provision',tenant=uuid4()),204)
        await self.read(self.other)
        foreign = (await self.other.post(state,json={})).json()
        self.assertEqual((foreign['clients'],foreign['brand']['agency'],foreign['log']),([], '', []))
        self.assertEqual((await self.other.post(decision,json=dict(item,revision=1,action='revoke'))).status_code,409)
        await self.member('admin',self.other)
        self.assertEqual((await self.other.post(brand,json=change)).status_code,403)
        await self.db.execute("UPDATE private.clients SET expires=now()-interval '1 minute' WHERE tenant=$1",self.tenant)
        self.assertEqual((await self.other.post(decision,json=dict(item,revision=1,action='approve'))).status_code,422)
        self.assertEqual((await post(state,json={})).json()['clients'][0]['state'],'expired')
        await self.db.execute("UPDATE private.sessions SET verified_at=now()-interval '6 minutes' WHERE tenant=$1",self.tenant)
        for path,payload in [(brand,change),(request,body),(decision,dict(item,revision=1,action='revoke'))]:
            self.assertEqual((await post(path,json=payload)).status_code,403)

    async def test_operator_console(self):
        import runpy
        operate = runpy.run_path(str(ROOT/'ops/console.py'))['operate']
        with self.assertRaises(PermissionError):
            await operate(self.db, self.tenant, 'show')
        await self.db.execute('CREATE ROLE plan_a LOGIN; CREATE ROLE plan_b LOGIN; GRANT of_operator TO plan_a, plan_b')
        await self.db.execute("INSERT INTO private.budgets VALUES($1,'INR',100,90,0)",self.tenant)
        self.assertTrue(await self.db.fetchval("SELECT private.reserve($1,$2,'INR',20)",self.tenant,uuid4()))
        try:
            await self.db.execute('SET SESSION AUTHORIZATION of_api')
            with self.assertRaises(asyncpg.InsufficientPrivilegeError):
                await self.db.fetchval('SELECT crm.platform_summary($1)', self.tenant)
            await self.db.execute('RESET SESSION AUTHORIZATION; SET SESSION AUTHORIZATION plan_a')
            report = await operate(self.db,self.tenant,'show')
            self.assertTrue(report['budget']['reconciled'])
            self.assertEqual(report['budget']['available'],70)
            with self.assertRaises(asyncpg.InsufficientPrivilegeError):
                await self.db.fetchval('SELECT crm.console_state()')
            ticket = (await operate(self.db,self.tenant,'propose','team',200))['pending']
            with self.assertRaises(ValueError):
                await operate(self.db,self.tenant,'confirm','team',200,ticket)
            await self.db.execute('RESET SESSION AUTHORIZATION; SET SESSION AUTHORIZATION plan_b')
            with self.assertRaises(ValueError):
                await operate(self.db,self.tenant,'confirm','team',201,ticket)
            self.assertEqual((await operate(self.db,self.tenant,'confirm','team',200,ticket))['confirmed'],ticket)
        finally:
            await self.db.execute('RESET SESSION AUTHORIZATION')
        self.assertEqual((await self.read(self.owner_client))['controls']['limit'],200)

    def browser_paths(self):
        # Explicit opt-in. Test tools and compiled assets live outside the repository.
        if len(sys.argv) == 2:
            self.skipTest('Supply --browser TOOL_DIR DIST to run the Chromium journey')
        tools, dist = (Path(arg).resolve() for arg in sys.argv[3:])
        self.assertTrue((dist / 'index.html').is_file())
        self.assertTrue((tools / 'chromium').is_file())
        return tools, dist

    async def journey(self, client, tools, dist, *projection):
        process = await asyncio.create_subprocess_exec(
            'node', '-e', BROWSER, str(dist), *projection, cwd=tools,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)
        try:
            async with asyncio.timeout(60):
                # No listener: only synthetic requests reach the in-process ASGI transport.
                while raw := await process.stdout.readline():
                    req = json.loads(raw)
                    allowed = {'content-type', 'origin', 'x-omni-request', 'x-omni-context'}
                    headers = {k:v for k,v in req['headers'].items() if k in allowed}
                    if projection:
                        self.assertIn(req['path'],('/api/workspace','/api/enquiries/page','/api/console/state'))
                    response = await client.request(req['method'], req['path'],
                                                               content=req.get('body'), headers=headers)
                    reply = dict(status=response.status_code, body=response.text, contentType='application/json')
                    process.stdin.write((json.dumps(reply)+'\n').encode())
                    await process.stdin.drain()
                self.assertEqual(await process.wait(), 0)
        finally:
            if process.returncode is None:
                process.kill()
                await process.wait()

    async def test_browser_roles(self):
        tools, dist = self.browser_paths()
        tenants, people, _ = await self.seed_workspace_matrix()
        for index, tenant in enumerate(tenants):
            for role, subject in dict(people,workspace_owner=self.owner).items():
                with self.subTest(workspace=index,role=role):
                    self.assertEqual(await self.exchange(self.other,subject,'session',tenant),204)
                    await self.journey(self.other,tools,dist,role,str(index))

    async def test_browser_remediation(self):
        tools, dist = self.browser_paths()
        await self.db.execute("""INSERT INTO private.members(tenant,subject,capability)
            SELECT $1,gen_random_uuid(),'readonly' FROM generate_series(1,99)""", self.tenant)
        # Synthetic Team workspace without an administrator or second owner.
        await self.db.execute("UPDATE private.tenants SET plan='team' WHERE id=$1", self.tenant)
        self.owner_client.headers.pop('X-Omni-Context')
        await self.journey(self.owner_client,tools,dist)
        # Passkey login replaced the initial session; use its new view for the independent readback.
        final = await self.read(self.owner_client)
        self.assertEqual(final['analytics']['won_value'],'15000')
        self.assertEqual(final['controls']['used'], 4)
        self.assertIsNone(final['controls']['requests'])
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM private.events WHERE tenant=$1 AND event='export.collected'", self.tenant), 3)
        self.assertEqual((final['name'],final['accent'],final['pipeline']),('Reviewed team','#A13497',{'qualified':1}))
        self.assertEqual(await self.directory(self.owner_client, 'invitations'), [])


# Local Playwright Core driver. Serialize the stdio bridge even when React requests both lists.
BROWSER = r"""
const { chromium } = require('playwright-core');
const assert = require('node:assert/strict');
const lines = require('node:readline').createInterface({ input: process.stdin });
const input = lines[Symbol.asyncIterator]();
async function journey(browser) {
  const p = await browser.newPage({ reducedMotion: 'reduce', serviceWorkers: 'block' });
  p.setDefaultTimeout(4500);
  const cdp = await p.context().newCDPSession(p);
  await cdp.send('WebAuthn.enable');
  await cdp.send('WebAuthn.addVirtualAuthenticator', {
    options: {
      protocol: 'ctap2',
      transport: 'internal',
      hasResidentKey: true,
      hasUserVerification: true,
      isUserVerified: true,
      automaticPresenceSimulation: true,
    },
  });
  let collected, release, downloads = 0, interrupt = false;
  const committed = new Promise(resolve => { collected = resolve; });
  const delayed = new Promise(resolve => { release = resolve; });
  p.on('download', () => { downloads++; });
  let queue = Promise.resolve(),
    unavailable = false,
    failPage = false,
    writes = 0, requests = 0;
  await p.route('**/*', async (route) => {
    const r = route.request(),
      url = new URL(r.url()),
      path = url.pathname;
    if (url.origin !== 'https://workspace.test') return route.abort();
    if (path === '/' || /^\/assets\/[\w.-]+$/.test(path))
      return route.fulfill({ path: process.argv[1] + (path === '/' ? '/index.html' : path) });
    if (!path.startsWith('/api/') || unavailable) return route.abort();
    if (failPage && path === '/api/enquiries/page') return route.fulfill({ status: 503, json: {} });
    requests++;
    if (r.method() !== 'GET') writes++;
    return (queue = queue.then(async () => {
      console.log(JSON.stringify({ path, method: r.method(), headers: r.headers(), body: r.postData() }));
      const reply = JSON.parse((await input.next()).value);
      if (interrupt && path === '/api/contacts/decision' && r.postDataJSON().action === 'collect') {
        collected(reply.status);
        await delayed;
      }
      await route.fulfill(reply);
    }));
  });
  const button = (name) => p.getByRole('button', { name, exact: true });
  const click = (name) => button(name).last().click();
  const press = (key) => p.keyboard.press(key);
  const focused = (selector) => p.waitForSelector(selector + ':focus');
  const seen = (text) => p.getByText(text, { exact: true }).first().waitFor();
  // Spot checks for visible DOM text over opaque CSS backgrounds. Skip images,
  // blending and disabled controls; this is not a complete WCAG audit.
  const checkAccess = async (area) => {
    const {nodes} = await cdp.send('Accessibility.getFullAXTree');
    const unnamed = nodes.filter(n=>!n.ignored && ['button','textbox','combobox','dialog','DisclosureTriangle']
      .includes(n.role.value) && !n.name?.value?.trim());
    assert.deepEqual(unnamed.map(n=>n.role.value),[],`${area}: missing accessible names`);
    const result = await p.evaluate(() => {
      const root = document.querySelector('dialog[open]') || document.body;
      const ctx = document.createElement('canvas').getContext('2d',{willReadFrequently:true});
      const colors = new Map();
      function luminance(color) {
        if (!colors.has(color)) {
          ctx.clearRect(0,0,1,1);
          ctx.fillStyle = color;
          ctx.fillRect(0,0,1,1);
          const pixel = ctx.getImageData(0,0,1,1).data;
          const [r,g,b] = Array.from(pixel.slice(0,3), v => v/255).map(c =>
            c <= 0.04045 ? c/12.92 : ((c+0.055)/1.055)**2.4);
          colors.set(color, pixel[3]===255 ? 0.2126*r+0.7152*g+0.0722*b : null);
        }
        return colors.get(color);
      }
      const failures = new Set();
      let checked = 0;
      function check(kind,fg,bg,minimum) {
        const a = luminance(fg), b = luminance(bg);
        if(a===null || b===null) return;
        const ratio = (Math.max(a,b)+0.05)/(Math.min(a,b)+0.05);
        checked++;
        if(ratio<minimum) failures.add(`${kind} ${fg} on ${bg}: ${ratio.toFixed(2)}`);
      }
      for(const el of root.querySelectorAll('*')) {
        if(!el.offsetWidth || el.closest(':disabled,[aria-hidden=true],[inert]')) continue;
        const style = getComputedStyle(el);
        if(style.visibility !== 'visible') continue;
        if(el.matches('input,select')) {
          check('field border',style.borderTopColor,style.backgroundColor,3);
          if(el.matches('input:placeholder-shown'))
            check('placeholder',getComputedStyle(el,'::placeholder').color,style.backgroundColor,4.5);
        }
        if(!Array.from(el.childNodes).some(n=>n.nodeType===3 && n.textContent.trim())) continue;
        for(let parent=el; parent; parent=parent.parentElement) {
          const layer=getComputedStyle(parent);
          if(layer.opacity!=='1' || layer.backgroundImage!=='none') break;
          if(layer.backgroundColor==='rgba(0, 0, 0, 0)') continue;
          const size = parseFloat(style.fontSize);
          const large = size>=24 || (size>=18.67 && parseInt(style.fontWeight)>=700);
          check(el.tagName,style.color,layer.backgroundColor,large ? 3 : 4.5);
          break;
        }
      }
      return {checked,failures:[...failures]};
    });
    assert(result.checked>0,`${area}: no contrast samples`);
    assert.deepEqual(result.failures,[],`${area}: ${result.failures.join('; ')}`);
  };
  await p.goto('https://workspace.test');
  await seen('Access overview');
  if (process.argv[2]) {
    const role=process.argv[2], idx=Number(process.argv[3]);
    const manager=['admin','workspace_owner'].includes(role), crm=role!=='content_manager', masked=role==='readonly';
    for(const name of ['Contacts','Team & invitations','Developers','Agency branding','Workspace controls'])
      assert.equal(await button(name).count(), Number(manager));
    assert.equal(await button('Enquiries').count(),Number(crm));
    assert.equal(await p.locator('.executive').count(),Number(crm&&!masked));
    await click('Search settings');
    await focused('dialog input');
    const field = p.locator('dialog input');
    await field.fill('developers');
    assert.equal(await p.locator('dialog .result').count(),Number(manager));
    await field.fill('enquiries');
    assert.equal(await p.locator('dialog .result').count(),Number(crm));
    await press('Escape');
    await focused('.search');
    if(crm){
      await click('Enquiries');
      const count=manager?2:1;
      await seen(`Page 1 · ${count} shown`);
      const rows=p.locator('article.enquiry');
      assert.equal(await rows.count(),count);
      const pageRequests=requests;
      for (const view of ['Kanban','Timeline','List']) {
        await click(view);
        assert.equal(await rows.count(),count);
        const content=(await rows.allTextContents()).join('');
        assert(!content.includes(`Local ${1-idx}`));
        if(masked)assert(!/TEST-1|First enquiry|Local [01]/.test(content));
        assert.equal(await button('Deal & history').count(),masked?0:count);
        assert.equal(await button('Qualify').count(),(manager||role==='sales_agent')?count:0);
      }
      assert.equal(requests,pageRequests);
      const text=await rows.allTextContents();
      assert(!text.join('').includes(`Local ${1-idx}`));
      assert(text.join('').includes(masked?'Masked contact':`Local ${idx}`));
      if(masked)assert(!/TEST-1|First enquiry|Local [01]/.test(text.join('')));
      assert.equal(await button('Deal & history').count(),masked?0:count);
      assert.equal(await button('Qualify').count(),(manager||role==='sales_agent')?count:0);
      assert.equal(await button('Review enquiry').count(),Number(manager));
    }
    if(manager){
      await click('Workspace controls');
      await seen('Workspace plan');
      assert.equal(await p.getByText('Internal wallet',{exact:true}).count(),Number(role==='workspace_owner'));
      await click('Developers');
      await seen('API key inventory');
      assert.equal(await button('Review settings').count(),Number(role==='workspace_owner'));
    }
    await p.setViewportSize({width:320,height:800});
    assert(await p.evaluate(()=>document.body.scrollWidth<=innerWidth));
    await p.context().setOffline(true);
    await seen('Offline · Private workspace locked');
    assert.equal(await button('Finish setup').count(),0);
    assert.equal(await p.locator('article.enquiry,.console,.overview').count(),0);
    await queue;
    return;
  }
  await click('Security & access');
  await click('Add a passkey');
  await seen('Passkey added.');
  await click('Workspace details');
  await click('Sign out');
  await seen('Finish setup');
  const before = writes;
  // A06: measure the rail button itself, including fractional pixels, not the header avatar.
  const toggle = button('Toggle navigation');
  const rail = p.locator('aside');
  const details = rail.locator('.workspace');
  async function checkRail(width, expanded) {
    await p.locator(`.top [aria-controls="navigation"][aria-expanded="${expanded}"]`).waitFor();
    const state = await rail.evaluate((el) => {
      const boxes = [...el.querySelectorAll('button')].map((b) => b.getBoundingClientRect())
        .filter((box) => box.width > 0);
      const { width, height } = el.querySelector('.workspace').getBoundingClientRect();
      return {
        width, height,
        fits: el.scrollWidth <= el.clientWidth && document.body.scrollWidth <= innerWidth,
        targets: boxes.every((box, i) => box.width >= 48 && box.height >= 48 &&
          (!i || boxes[i - 1].bottom <= box.top)),
      };
    });
    const context = `${width}px ${expanded ? 'expanded' : 'compact'} rail`;
    assert(state.width >= 48 && state.height >= 48, `${context}: ${state.width}x${state.height}`);
    assert(state.fits && state.targets, `${context}: overflow, overlap or undersized button`);
  }
  for (const width of [1366, 1280, 1024, 900, 861]) {
    await p.setViewportSize({ width, height: 768 });
    await checkRail(width, true);
    await toggle.click();
    await checkRail(width, false);
    assert.equal(await rail.getByRole('button', { name: 'Workspace details', exact: true }).count(), 1);
    await details.focus();
    await press('Enter');
    await p.getByRole('dialog', { name: 'Workspace details' }).waitFor();
    await press('Escape');
    await focused('aside .workspace');
    assert(await details.evaluate((el) => el.matches(':focus-visible') &&
      getComputedStyle(el).outlineStyle !== 'none'));
    await toggle.click();
  }
  // Changing orientation can hide the active rail item before matchMedia fires.
  await details.focus();
  await p.setViewportSize({ width: 780, height: 390 });
  await focused('.top button');
  await press('Enter');
  await focused('aside .mobile');
  await click('Help & guidance');
  await checkAccess('Short landscape help');
  await press('Escape');
  await focused('.top button');
  await press('Enter');
  await click('Help & guidance');
  await click('Close');
  await focused('.top button');
  // Resize with the drawer open: the desktop shell must not remain inert.
  const mainExposed = async () => (await cdp.send('Accessibility.getFullAXTree')).nodes
    .some((node) => !node.ignored && node.role.value === 'main');
  await p.emulateMedia({ forcedColors: 'active', reducedMotion: 'reduce' });
  await p.setViewportSize({ width: 860, height: 420 });
  await rail.waitFor({ state: 'hidden' });
  await toggle.click();
  await focused('aside .mobile');
  await checkRail(860, true);
  await p.locator('.shell[inert]').waitFor();
  assert.equal(await mainExposed(), false);
  await p.setViewportSize({ width: 861, height: 420 });
  await p.locator('.shell:not([inert])').waitFor();
  assert.equal(await mainExposed(), true);
  await checkRail(861, true);
  await toggle.click();
  await checkRail(861, false);
  await toggle.click();
  await p.emulateMedia({ forcedColors: 'none', reducedMotion: 'reduce' });
  for (const width of [1366, 900, 640, 390, 320]) {
    await p.setViewportSize({ width, height: 720 });
    assert(
      await p.evaluate(
        () =>
          document.body.scrollWidth <= innerWidth &&
          [...document.querySelectorAll('button')].every(
            (el) => !el.offsetWidth || (el.offsetWidth >= 48 && el.offsetHeight >= 48),
          ),
      ),
    );
    await click('Mobile preview');
    assert(await p.locator('.mock.phone').evaluate(el=>el.scrollWidth <= el.clientWidth + 1));
    await click('Desktop preview');
    assert.equal(await p.locator('.mock.phone').count(),0);
  }
  const name = p.getByRole('textbox', { name: 'Workspace name', exact: true });
  assert(await button('Finish setup').isDisabled());
  for (const invalid of ['   ', 'Family 👨‍👩‍👧', 'a'.repeat(61)]) {
    await name.fill(invalid);
    assert(await button('Finish setup').isDisabled());
    assert.equal(await name.getAttribute('aria-invalid'), 'true');
    const reason = await p.locator('#name-help').textContent();
    assert(reason.length > 0);
    const { nodes } = await cdp.send('Accessibility.getFullAXTree');
    const field = nodes.find((node) => !node.ignored && node.role.value === 'textbox');
    assert.equal(field.name.value, 'Workspace name');
    assert.equal(field.description.value, reason);
  }
  await name.fill('🌊'.repeat(60));
  assert(await button('Finish setup').isEnabled());
  await name.fill('  शेगाव  ');
  await checkAccess('Workspace setup');
  await p.getByRole('combobox',{name:'Time zone'}).selectOption('Asia/Kolkata');
  const hex = p.getByLabel('Custom hex color');
  assert.equal(await p.locator('.swatch-grid button').count(),16);
  await click('Indigo');
  assert.equal(await hex.inputValue(),'#4F46E5');
  await click('Color picker');
  await hex.fill('#FF0000');
  await p.getByRole('slider',{name:'Hue'}).press('ArrowRight');
  assert.equal(await hex.inputValue(),'#FF0400');
  await p.getByRole('slider',{name:'Saturation'}).press('Home');
  assert.equal(await hex.inputValue(),'#FFFFFF');
  await p.getByRole('slider',{name:'Brightness'}).press('Home');
  assert.equal(await hex.inputValue(),'#000000');
  await p.locator('.spectrum').click();
  assert.notEqual(await hex.inputValue(),'#000000');
  await click('Palette');
  for(const invalid of ['', '#abc', '12345678', 'zzzzzz', '#123456;']) {
    await hex.fill(invalid);
    assert(await button('Finish setup').isDisabled());
  }
  await hex.fill('ffda00');
  assert.equal(await p.locator('input[type=color]').inputValue(),'#ffda00');
  await checkAccess('Custom color picker');
  await click('Finish setup');
  await seen('3 of 3 complete');
  await seen('Your draft is ready');
  await focused('#draft-ready');
  assert.equal(await p.locator('.avatar').first().evaluate(el=>getComputedStyle(el).backgroundColor),'rgb(255, 218, 0)');
  await checkAccess('Bright custom accent');
  for(const width of [1366,900,640,390,320]){
    await p.setViewportSize({width,height:720});
    await click('Open preview');
    await click('Mobile');
    assert(await p.locator('dialog').evaluate(el=>el.scrollWidth <= el.clientWidth+1));
    await press('Escape');
    await focused('.setup-preview .secondary');
  }
  await click('Edit draft');
  assert.equal(await hex.inputValue(),'#FFDA00');
  await click('Orange');
  await click('Cancel changes');
  await seen('#FFDA00');
  await click('Check verification status');
  await seen('Identity verification required');
  await click('Continue to settings');
  await focused('dialog input');
  await press('Escape');
  await click('Continue to settings');
  await focused('dialog input');
  await press('Escape');
  await focused('.setup-summary .finish');
  await press('Control+k');
  await focused('dialog input');
  await p.locator('dialog input').fill('zznotfound');
  await seen('No matching settings.');
  await press('ArrowDown');
  await focused('dialog input');
  await p.locator('dialog input').fill('profile');
  await seen('1 result');
  await press('ArrowDown');
  await focused('dialog .result');
  await press('ArrowUp');
  await focused('dialog input');
  await press('ArrowUp');
  await focused('dialog .result');
  await press('Control+k');
  await focused('dialog input');
  await press('Escape');
  await focused('.setup-summary .finish');
  await click('Toggle navigation');
  await focused('aside .mobile');
  await press('Shift+Tab');
  await focused('aside .bottom button:last-child');
  await press('Tab');
  await focused('aside .mobile');
  await press('Tab');
  await focused('aside .workspace');
  await press('Escape');
  await focused('.top button');
  await click('Toggle navigation');
  await click('Security & access');
  await focused('h1');
  for (unavailable of [true, false]) {
    await p.context().setOffline(true);
    await seen('Offline. Reconnect to verify access.');
    await seen('Offline · Private workspace locked');
    await p.context().setOffline(false);
    await seen(
      unavailable
        ? 'Unable to verify access. Check your connection.'
        : 'Sign in through your trusted identity service.',
    );
  }
  assert.equal(writes, before);
  await click('Sign in with a passkey');
  await seen('Access overview');
  await p.setViewportSize({ width: 1280, height: 850 });
  await click('Search settings');
  await focused('dialog input');
  await p.locator('dialog input').fill('profile');
  await press('ArrowDown');
  await focused('dialog .result');
  await press('Enter');
  await focused('h1');
  assert.equal(await p.locator('h1').textContent(),'Workspace profile');
  await click('Edit workspace name');
  const editingName = p.getByRole('dialog').getByRole('textbox');
  await editingName.fill('Reviewed team');
  // Search shortcuts must not replace an editor or lose its pending value.
  for (const shortcut of ['Control+k','Meta+k']) {
    await press(shortcut);
    await focused('dialog input');
    assert.equal(await editingName.inputValue(),'Reviewed team');
    assert.equal(await editingName.getAttribute('aria-label'),'Workspace name');
  }
  await click('Apply to draft');
  await click('Appearance');
  for (const color of ['Ocean blue','Iris purple','Slate gray','Grove green']) {
    await click(color);
    for (const width of [320,390,900,1366]) {
      await p.setViewportSize({width,height:850});
      await checkAccess(`${color} at ${width}`);
      assert.equal(await p.locator('.preview .colors [aria-pressed=true]').getAttribute('aria-label'),color);
    }
  }
  await p.emulateMedia({ forcedColors: 'active', reducedMotion: 'reduce' });
  await p.setViewportSize({width:320,height:720});
  assert(await p.evaluate(() => document.body.scrollWidth<=innerWidth &&
    [...document.querySelectorAll('.colors button')].every(el=>{
      const box=el.getBoundingClientRect();
      return box.width>=48 && box.height>=48 && getComputedStyle(el,'::after').content.includes(el.ariaLabel);
    })));
  await p.emulateMedia({ forcedColors: 'none', reducedMotion: 'reduce' });
  await p.setViewportSize({width:1280,height:850});
  await click('Review changes →');
  await click('Apply changes');
  await seen('Workspace updated.');
  await p.reload();
  await seen('Access overview');
  assert.equal(await p.locator('.hero h2').textContent(), 'Reviewed team');
  assert(await p.locator('.app.grove').count());
  await click('Custom color');
  await click('Orange');
  await hex.fill('#123');
  assert(await button('Apply to draft').isDisabled());
  await press('Escape');
  assert(await p.locator('.app.grove').count());
  await click('Custom color');
  await click('Color picker');
  await p.locator('.spectrum').click();
  await hex.fill('#a13497');
  await click('Apply to draft');
  await click('Review changes →');
  await click('Apply changes');
  await seen('Workspace updated.');
  await p.reload();
  await seen('Access overview');
  await seen('#A13497');
  assert.equal(await p.locator('.custom-chip').evaluate(el=>getComputedStyle(el).backgroundColor),'rgb(161, 52, 151)');
  await click('Enquiries');
  await seen('No enquiries on this page.');
  await p.getByLabel('Contact code').fill('DEMO-1');
  await p.getByLabel('Contact name').fill('Synthetic contact');
  await p.getByLabel('Interest', {exact:true}).fill('First enquiry');
  await click('Review enquiry');
  assert(await p.getByLabel('Contact name').isDisabled());
  await click('Save enquiry');
  await seen('Enquiry recorded.');
  await seen('Owner: You');
  for (const width of [1366,900,768,390,320]) {
    await p.setViewportSize({width,height:800});
    await checkAccess(`Enquiries at ${width}`);
    assert(await p.evaluate(()=>document.body.scrollWidth<=innerWidth &&
      [...document.querySelectorAll('.pipeline button,.pipeline input,.pipeline select')]
      .every(el=>el.offsetWidth>=48 && el.offsetHeight>=48)),`Enquiry layout at ${width}`);
  }
  await p.getByLabel('Search enquiries').fill('absent');
  await click('Run search');
  await seen('No matching enquiries.');
  await click('Clear filters');
  await click('Qualify');
  await focused('.decision button');
  // An unverified list must not leave a prior customer confirmation on screen.
  failPage = true;
  await click('Refresh enquiries');
  await seen('Unable to load enquiries. Refresh to try again.');
  assert.equal(await button('Confirm stage').count(),0);
  assert.equal(await p.getByText(/First enquiry/).count(),0);
  failPage = false;
  await click('Refresh enquiries');
  await click('Qualify');
  await click('Confirm stage');
  await seen('Enquiry qualified.');
  await seen('Qualified');
  await click('Deal & history');
  await p.getByLabel('Deal value (INR paise)').fill('15000');
  await click('Open deal');
  await focused('.deal .decision button');
  await click('Confirm change');
  await seen('deal · open');
  await p.locator('article').getByText(/Deal · open/).waitFor();
  assert.equal(await button('Close enquiry').count(),0);
  await seen('Finish the deal before closing this enquiry.');
  await click('Move to proposal');
  await click('Confirm change');
  await seen('deal · proposal');
  await click('Mark won');
  await click('Confirm change');
  await seen('deal · won');
  await p.locator('article').getByText(/Deal · won/).waitFor();
  await p.locator('.deal li small').first().filter({hasText:/UTC/}).waitFor();
  await click('Close deal details');
  await focused('article button');
  assert.equal(await button('Close enquiry').count(),1);
  await p.getByRole('group',{name:'Filter by deal stage'}).getByRole('button',{name:/won/i}).click();
  await p.locator('article').getByText(/Deal · won/).waitFor();
  await click('Toggle navigation');
  await click('Contacts');
  await p.getByRole('button',{name:/Synthetic contact/}).click();
  await click('Add field');
  await p.getByLabel('Field 1 name').fill('Region');
  await p.getByLabel('Field 1 value').fill('West');
  await click('Save contact');
  await p.getByText(/Version 2/).waitFor();
  await click('Withdraw');
  await focused('.product .decision button');
  await click('Confirm decision');
  await seen('Privacy · withdrawn');
  for(const width of [320,390,768,900,1366]) {
    await p.setViewportSize({width,height:800});
    assert(await p.evaluate(()=>document.body.scrollWidth<=innerWidth),`Contact layout at ${width}`);
  }
  await click('All contacts');
  await focused('.product .result');
  await press('Enter');
  await seen('Privacy · withdrawn');
  await p.getByLabel('Evidence ID for consent').fill(crypto.randomUUID());
  await click('Record consent');
  await click('Confirm decision');
  await seen('Privacy · granted');
  await click('Workspace controls');
  await seen('Internal wallet');
  await checkAccess('Workspace controls');
  await seen('1 of 100 contact slots used, including restricted records');
  const file = p.getByLabel('Contact file');
  const csv = body=>file.setInputFiles({name:'synthetic.csv',mimeType:'text/csv',buffer:Buffer.from(body)});
  const header='reference,label\r\n';
  const beforeCSV=requests;
  for(const body of ['name,code\nA,B',header+'A,first\nA,last',header+'A,"missing',header+'A,b,extra',header+'A,foo\n'.repeat(11),header+'A,'+'a'.repeat(3500)]){
    await csv(body);
    await p.getByRole('alert').filter({hasText:/UTF-8 CSV/}).waitFor();
    assert.equal(await button('Confirm import').count(),0);
  }
  await csv('\uFEFF'+header+'FILE1,"Orchid, ""Studio""\x22\r\nFILE2,कमल\r\n');
  await seen('FILE1 · Orchid, "Studio"');
  await seen('FILE2 · कमल');
  assert.equal(requests,beforeCSV);
  await click('Confirm import');
  await seen('3 of 100 contact slots used, including restricted records');
  const load = (body) => file.setInputFiles({name:'synthetic.json', mimeType:'application/json', buffer:Buffer.from(body)});
  await load('[{}]');
  await p.getByRole('alert').filter({hasText:/JSON array/}).waitFor();
  assert.equal(await button('Confirm import').count(),0);
  await load('[{"reference":"IMP","label":"Imported contact"}]');
  await seen('IMP · Imported contact');
  await click('Confirm import');
  await seen('4 of 100 contact slots used, including restricted records');
  await p.getByLabel('Contact codes').fill('DEMO-1');
  await click('Prepare export');
  await seen('Ready to download');
  assert.equal(await button('Approve export').count(),0);
  await p.setViewportSize({width:320,height:800});
  assert(await p.evaluate(()=>document.body.scrollWidth<=innerWidth));
  const ready = p.waitForEvent('download');
  await click('Download JSON');
  const first = await ready;
  assert.equal(first.suggestedFilename(),'contacts.json');
  assert.equal(await first.failure(),null);
  await first.delete();
  await seen('No exports ready.');
  await p.getByLabel('Contact codes').fill('DEMO-1');
  await click('Prepare export');
  await seen('Ready to download');
  const nextDownload=p.waitForEvent('download');
  await click('Download CSV');
  const saved=await nextDownload;
  assert.equal(saved.suggestedFilename(),'contacts.csv');
  const chunks=[];
  for await(const chunk of await saved.createReadStream())chunks.push(chunk);
  assert.equal(Buffer.concat(chunks).toString(),'\uFEFFreference,label\r\n"DEMO-1","Synthetic contact"\r\n');
  await saved.delete();
  await seen('No exports ready.');
  await p.getByLabel('Contact codes').fill('DEMO-1');
  await click('Prepare export');
  await seen('Ready to download');
  interrupt = true;
  // Interruption after commit: private data must not download into a locked shell.
  await click('Download JSON');
  assert.equal(await committed,200);
  await p.context().setOffline(true);
  await p.locator('.pipeline').waitFor({state:'detached'});
  await p.getByText('Internal wallet',{exact:true}).waitFor({state:'detached'});
  assert.equal(await p.getByText(/including restricted records/).count(),0);
  assert.equal(await p.getByText('Synthetic contact').count(),0);
  release();
  await queue;
  await p.waitForLoadState('networkidle');
  assert.equal(await p.getByText('Access overview',{exact:true}).count(),0);
  assert.equal(downloads,2);
  await p.context().setOffline(false);
  await seen('Access overview');
  await p.setViewportSize({width:1280,height:850});
  await click('Overview');
  await p.locator(".overview p").filter({hasText:"Open enquiries: 1"}).waitFor();
  const checkViews = async (area) => {
    for (const width of [320,390,900,1366]) {
      await p.setViewportSize({width,height:850});
      await checkAccess(`${area} at ${width}`);
      assert(await p.evaluate(()=>document.body.scrollWidth<=innerWidth &&
        [...document.querySelectorAll('main button,main select,main input,main summary')]
          .filter(el=>el.offsetWidth).every(el=>el.offsetHeight>=48&&el.offsetWidth>=48)),`${area} layout at ${width}`);
    }
  };
  const access = p.locator('.overview');
  await access.locator('.plot').waitFor();
  const beforeChart=requests;
  assert.equal(await access.locator('.bar').count(),7);
  await access.getByRole('button',{name:'Line',exact:true}).click();
  assert.equal(await access.locator('.dot').count(),7);
  await access.locator('.plot').press('Home');
  assert.equal(await access.locator('.plot').getAttribute('aria-valuenow'),'1');
  await access.locator('summary').click();
  assert.equal(await access.locator('tbody tr').count(),7);
  await access.locator('summary').click();
  assert.equal(requests,beforeChart);
  await p.locator('.volume .plot').waitFor();
  const reportRequests = requests;
  assert.equal(await p.locator('.mix dd').nth(1).textContent(),'1');
  assert.equal(await p.locator('.volume .plot .dot').count(),7);
  await p.locator('.volume .plot').press('Home');
  assert.equal(await p.locator('.volume .plot').getAttribute('aria-valuenow'),'1');
  await p.locator('.volume').getByRole('button',{name:'Bars'}).click();
  assert.equal(await p.locator('.volume .plot .bar').count(),7);
  await p.locator('.volume').getByRole('button',{name:'Line'}).click();
  await p.getByRole('combobox',{name:'Period',exact:true}).selectOption('1');
  assert.equal(await p.locator('.volume .plot .dot').count(),1);
  await p.getByRole('combobox',{name:'Period',exact:true}).selectOption('30');
  assert.equal(requests,reportRequests);
  await p.locator('.volume summary').focus();
  await press('Enter');
  await focused('.volume summary');
  assert.equal(await p.getByRole('table',{name:/Enquiries created by day/}).count(),1);
  assert.equal(await p.locator('.volume tbody tr').count(),30);
  await checkViews('Report');
  await p.getByRole('combobox',{name:'Priority',exact:true}).selectOption('high');
  assert.equal(await p.locator('.statgrid strong').first().textContent(),'0');
  await seen('No enquiries match these filters.');
  await p.getByRole('combobox',{name:'Priority',exact:true}).selectOption('normal');
  assert.equal(await p.locator('.statgrid strong').last().textContent(),'1');
  await p.getByRole('button',{name:/Deals won/}).click();
  await p.locator('article').getByText(/Deal · won/).waitFor();
  await p.getByText(/Created in the last 30 days/).waitFor();
  await click('Kanban');
  await p.locator('.kanban article').getByText('Synthetic contact',{exact:true}).waitFor();
  await checkViews('Kanban');
  await click('Timeline');
  await p.locator('.creation-line time').waitFor();
  await checkViews('Timeline');
  await click('List');
  await click('Contact list');
  await p.getByRole('button',{name:/Synthetic contact/}).click();
  await click('View enquiry history');
  await seen('Contact history · DEMO-1');
  await seen('First enquiry');
  await click('Agency branding');
  await p.getByLabel('Agency display name').fill('Studio North');
  await p.getByLabel('Preview subdomain').fill('north');
  await seen('north.test');
  await p.getByLabel('Subaccount drafts').fill('east, west');
  await seen('east · Not provisioned');
  await click('Review identity');
  assert(await p.getByLabel('Preview subdomain').isDisabled());
  await click('Save identity');
  await p.getByText(/Workspace only · Version 2/).waitFor();
  await seen('west · Not provisioned');
  await checkViews('Agency');
  await click('Developers');
  await p.getByLabel('Client label').fill('Report reader');
  await click('Review settings');
  assert(await p.getByLabel('Client label').isDisabled());
  await click('Activate simulation');
  await seen('active');
  assert.equal(await button('Delete key').count(),0);
  assert.equal(await button('Approve').count(),0);
  await click('Revoke');
  await click('Confirm revoke');
  await seen('revoked');
  await click('Delete key');
  await click('Back');
  await seen('revoked');
  await click('Delete key');
  await click('Confirm delete');
  await seen('No keys yet.');
  await click('Review log');
  await p.getByText(/Deleted key .* · deleted/).waitFor();
  assert.equal(await p.getByText(/Report reader/).count(),0);
  await click('Webhooks');
  await p.getByLabel('Client label').fill('Receipt simulator check');
  await click('Review settings');
  await click('Activate simulation');
  await seen('active');
  await click('Simulate event');
  await click('Confirm test');
  await p.getByText(/1\/10 checks/).waitFor();
  await p.getByText('Delivery history',{exact:true}).click();
  await p.locator('.client details p').filter({hasText:/simulated receipt/}).waitFor();
  await checkViews('Webhooks');
  await click('Pause');
  await click('Confirm pause');
  await seen('paused');
  assert.equal(await button('Simulate event').count(),0);
  await click('Review log');
  await p.getByText(/Receipt simulator check · paused/).waitFor();
  await click('Activity log');
  await p.getByText(/Enquiry qualified/).first().waitFor();
  await click('Team & invitations');
  await click('Next members');
  await seen('Page 2 · 25 shown');
  await button('Change role').first().click();
  await seen('Change member role?');
  assert(await button('Confirm').isDisabled());
  await p.getByLabel('New role').selectOption('admin');
  assert(await button('Confirm').isEnabled());
  await click('Back');
  const recipient = p.getByLabel('Recipient ID'),
    role = p.getByLabel('Workspace role');
  await recipient.fill('00000000-0000-4000-8000-000000000001');
  await recipient.press('Enter');
  await seen('Create invitation?');
  assert((await recipient.isDisabled()) && (await role.isDisabled()));
  await click('Back');
  const person = '00000000-0000-4000-8000-000000000002';
  await recipient.fill(person);
  await role.selectOption('supervisor');
  await click('Review invite');
  await seen('Supervisor · ' + person);
  assert((await recipient.isDisabled()) && (await role.isDisabled()));
  await click('Back');
  await role.selectOption('readonly');
  await click('Review invite');
  await seen('Read only · ' + person);
  await click('Back');
  await role.selectOption('supervisor');
  await click('Review invite');
  await seen('Supervisor · ' + person);
  assert((await recipient.isDisabled()) && (await role.isDisabled()));
  await click('Confirm');
  await seen('Team change recorded.');
  await seen(person);
  await seen('Page 2 · 25 shown');
  assert.equal(
    await p.locator('.team .entry').filter({ hasText: person }).locator('strong').textContent(),
    'Supervisor',
  );
  await click('Cancel');
  await click('Confirm');
  await seen('No invitations on this page.');
  await click('Previous members');
  await seen('Page 1 · 25 shown');
  await click('Security & access');
  await button('Revoke').first().click();
  await click('Confirm');
  await seen('Access revoked.');
  await p.waitForLoadState('networkidle');
  await queue;
  assert.equal(downloads,2);
}
(async () => {
  const browser = await chromium.launch({
    executablePath: process.cwd() + '/chromium',
    args: ['--disable-gpu'],
    env: { LD_LIBRARY_PATH: process.cwd() + '/lib', HOME: process.cwd() },
  });
  try {
    await journey(browser);
  } finally {
    await browser.close();
    lines.close();
    process.stdin.destroy();
  }
})().catch((error) => {
  console.error(error.name, error.message.split('\n')[0], error.stack.match(/\[eval\]:\d+/g));
  process.exitCode = 1;
});
"""

if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]],verbosity=2)

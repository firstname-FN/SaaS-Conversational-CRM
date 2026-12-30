"""Step Z has its own disposable profile; never installs the bridge into the ordinary rehearsal."""
import asyncio
import json
from pathlib import Path
import sys
import time
import unittest
from uuid import uuid4

import asyncpg
import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import test_portal as portal
import activation
import foundation


async def install():
    socket = Path(sys.argv[1])
    if socket.parent != Path('/tmp') or not socket.name.startswith('of-pg-'):
        raise RuntimeError('Disposable socket required')
    db = await asyncpg.connect(host=str(socket), database='postgres', ssl=False)
    try:
        sql = (portal.ROOT/'supabase/migrations/019_activation.sql').read_text()
        await db.execute(sql.replace('COMMIT;', 'ROLLBACK;'))
        if await db.fetchval("SELECT to_regclass('private.binding')"):
            raise RuntimeError('Rollback failed')
        await db.execute(sql)
        dashboard = (portal.ROOT/'supabase/migrations/020_desk.sql').read_text()
        await db.execute(dashboard.replace('COMMIT;', 'ROLLBACK;'))
        if await db.fetchval("SELECT to_regclass('private.desk_action')"):
            raise RuntimeError('Desk rollback failed')
        await db.execute(dashboard)
    finally:
        await db.close()


async def memberships(db, subject):
    rows = await db.fetch("""SELECT tenant,generation,epoch,policy->>'business',capability
        FROM private.members JOIN private.binding USING(tenant)
        WHERE subject=$1 AND active ORDER BY tenant LIMIT 21""", subject)
    return [activation.Membership(*row) for row in rows]


class ActivationTests(unittest.IsolatedAsyncioTestCase):
    activation_profile = True
    proof = portal.PortalTests.proof
    login = portal.PortalTests.login
    call = portal.PortalTests.call
    directory = portal.PortalTests.directory
    preview = portal.PortalTests.preview
    commit = portal.PortalTests.commit

    async def asyncSetUp(self):
        await portal.PortalTests.asyncSetUp(self)
        await self.db.execute("DELETE FROM private.admission WHERE purpose='exchange'")
        self.person = uuid4()
        self.plan = dict(kind='plan', name='Growth', monthly=500000, annual=5000000, trial=14,
                         seats=getattr(self,"fixture_seats",2), contacts=200, features=['Reports','API'])
        self.plan_id = await self.map_plan(self.plan, 'team')
        self.account, self.t = await self.business('Maple Studio', self.first)
        self.signer = Ed25519PrivateKey.generate()
        self.origin = 'https://workspace.test'
        trust = foundation.Trust(self.origin,'local-test',self.signer.public_key(),Path(sys.argv[1]))
        # Fixture-side directory only; no new database grant for application roles.
        async def resolve(subject, nonce, verified):
            if not await self.db.fetchval("""INSERT INTO private.claim_nonce
                    SELECT $1::uuid WHERE NOT EXISTS (SELECT FROM private.recovered
                    WHERE subject=$2 AND cutoff >= $3) ON CONFLICT DO NOTHING RETURNING true""",
                    nonce, subject, verified):
                return None
            return await memberships(self.db, subject)
        self.site = activation.create(trust,Path(sys.argv[3]) if len(sys.argv)==4 else None, directory=resolve)
        await self.enterAsyncContext(self.site.app.router.lifespan_context(self.site.app))
        self.client, self.other = [await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.site),base_url=self.origin,
            headers={'Origin':self.origin,'X-Omni-Request':'1'})) for _ in range(2)]

    async def map_plan(self, plan, tier):
        ref,_ = await self.commit(plan)
        await self.db.execute('INSERT INTO platform.mapping VALUES($1,1,$2,10)', ref,tier)
        return ref

    async def business(self,name,recipient,plan=None):
        await self.db.execute('INSERT INTO platform.designation VALUES($1,$2)',recipient,self.person)
        account,_ = await self.commit(dict(kind='create',name=name,owner=recipient,plan=plan or self.plan_id,cadence='monthly'))
        await self.commit(dict(kind='enroll',account=account,tax_bps=0,fee_bps=0))
        return account,await self.db.fetchval('SELECT tenant FROM private.binding WHERE account=$1',account)

    async def auth(self,purpose,**overrides):
        now = int(time.time())
        claims = dict(iss='local-test',aud='omniflow-'+purpose,iat=now,auth_time=now,exp=now+60,
                      jti=str(uuid4()),amr=['mfa','passkey'],email_verified=True,
                      workspace=str(self.t),sub=str(self.person))
        if purpose in ('session','join'):
            claims['generation']=str(await self.db.fetchval('SELECT generation FROM private.binding WHERE tenant=$1',self.t))
        return {'Authorization':'Bearer '+jwt.encode({**claims,**overrides},self.signer,algorithm='EdDSA')}

    async def act(self, op='review', status=200, client=None, claims=None, **data):
        headers = await self.auth('activation-'+op, **(claims or {}))
        r = await (client or self.client).post('/api/activation',json=dict(op=op,**data),headers=headers)
        self.assertEqual(r.status_code,status)
        return r.json()

    async def claim(self):
        data = await self.act()
        self.args = dict(generation=data['generation'],operation=str(uuid4()))
        self.prefs = dict(zone='Asia/Kolkata',accent='iris')
        result = await self.act('claim',**self.args,**self.prefs)
        self.assertEqual(result['state'],'applying')

    async def enter(self, client=None,**claims):
        client = client or self.client
        r = await client.post('/api/session',json={},headers=await self.auth('session',**claims))
        self.assertEqual(r.status_code,204)
        r = await client.get('/api/workspace')
        self.assertEqual(r.status_code,200)
        client.headers['X-Omni-Context']=r.json()['view_id']
        return r.json()

    async def activate(self):
        await self.claim()
        result = await self.act('apply',**self.args)
        self.assertEqual(result['state'],'active')
        return await self.enter()

    async def test_y01_identity(self):
        for claims in [{'amr':['mfa']},{'email_verified':False},{'aud':'omniflow-session'},{'auth_time':0}]:
            await self.act(status=401,claims=claims)
        r=await self.client.post('/api/organizations',headers=await self.auth('provision'),
            json=dict(name='Other',version=1,accent='iris',zone='UTC'))
        self.assertEqual(r.status_code,403)
        self.assertFalse(await self.db.fetchval("SELECT has_function_privilege('of_identity','crm.provision(uuid,uuid,text,text,text)','EXECUTE')"))
        view=await self.activate()
        self.assertEqual(view['name'],'Maple Studio')
        self.assertEqual(view['controls']['limit'],200)
        self.assertEqual(view['capability'],'workspace_owner')


    async def locked(self, client=None):
        self.assertEqual((await (client or self.client).get('/api/workspace')).status_code,401)

    async def test_y02_session(self):
        await self.activate()
        await self.db.execute("UPDATE private.sessions SET last_used=now()-interval '15 minutes' WHERE tenant=$1",self.t)
        await self.locked()
        await self.enter(amr=['mfa','pwd','totp'])
        await self.db.execute("UPDATE private.sessions SET expires_at=now() WHERE tenant=$1",self.t)
        await self.locked()

    async def second_business(self):
        self.account_b,self.tb = await self.business('Indigo Labs',self.second)
        self.t,self.client,self.original = self.tb,self.other,(self.t,self.client)
        await self.activate()
        self.t,self.client = self.original

    async def test_y03_recovery(self):
        await self.activate()
        await self.second_business()
        old=await self.auth('session')
        await self.act('recover',403)
        await self.act('recover',claims={'independent_factor':True})
        await self.locked(self.other)
        self.assertEqual((await self.client.post('/api/session',json={},headers=old)).status_code,409)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.sessions WHERE subject=$1 AND NOT revoked',self.person),0)

    async def test_choices(self):
        await self.activate()
        await self.second_business()
        self.assertEqual((await self.act('workspaces',claims={'sub':str(uuid4())}))['choices'], [])
        await self.act('workspaces',422,tenant=str(self.tb))
        await self.act('workspaces',401,claims={'amr':['mfa']})
        nonce = str(uuid4())
        choices = (await self.act('workspaces',claims={'jti':nonce}))['choices']
        await self.act('workspaces',401,claims={'jti':nonce})
        self.assertCountEqual([c['business'] for c in choices], ['Maple Studio','Indigo Labs'])
        for c in choices:
            self.assertEqual(set(c), {'business','choice','role'})
        selected = next(c['choice'] for c in choices if c['business']=='Maple Studio')
        proof = await self.auth('session',selection=selected)
        r = await self.client.post('/api/session',headers=proof,json={'choice':'0'*64})
        self.assertEqual(r.status_code,401)
        await self.db.execute('UPDATE private.tenants SET suspended=true WHERE id=$1',self.t)
        self.assertEqual([c['business'] for c in (await self.act('workspaces'))['choices']], ['Indigo Labs'])
        r = await self.client.post('/api/session',headers=proof,json={'choice':selected})
        self.assertEqual(r.status_code,401)

    async def test_switch_recover_browser(self):
        await self.activate()
        await self.second_business()
        proof = await self.auth('activation-workspaces')
        await self.browser(SWITCH)
        await self.locked(self.other)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.passkeys WHERE subject=$1',self.person),0)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.sessions WHERE subject=$1 AND NOT revoked',self.person),0)
        r = await self.client.post('/api/activation',headers=proof,json={'op':'workspaces'})
        self.assertEqual(r.status_code,401)
        # Issuer auth_time has whole-second precision; a proof in the cutoff second is stale.
        await asyncio.sleep(1)
        self.assertEqual((await self.enter())['name'],'Maple Studio')

    async def test_y04_replay(self):
        await self.claim()
        await self.act('claim',**self.args,**self.prefs)
        await self.act('claim',409,**self.args,**dict(self.prefs,zone='UTC'))
        await asyncio.gather(*(self.act('apply',**self.args) for _ in range(2)))
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.members WHERE tenant=$1',self.t),1)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.provisioned'),1)

    async def test_y05_recipient(self):
        await self.act(status=409,claims={'sub':str(uuid4())})
        old=await self.act()
        await self.db.execute('UPDATE private.binding SET review_until=now()')
        await self.act('claim',409,generation=old['generation'],operation=str(uuid4()),zone='UTC',accent='iris')
        await self.db.execute('UPDATE private.binding SET expires=now()')
        await self.act(status=409)
        await self.act('reissue')
        await self.act('claim',409,generation=old['generation'],operation=str(uuid4()),zone='UTC',accent='iris')
        await self.activate()

    async def test_y06_crash_resume(self):
        await self.claim()
        self.assertEqual((await self.client.post('/api/session',headers=await self.auth('session'),json={})).status_code,401)
        self.assertEqual((await self.act(client=self.other))['operation'],self.args['operation'])
        await self.db.execute('ALTER POLICY append ON private.activation_log WITH CHECK(false)')
        try:
            await self.act('apply',500,**self.args)
        finally:
            await self.db.execute('ALTER POLICY append ON private.activation_log WITH CHECK(true)')
        self.assertFalse(await self.db.fetchval('SELECT EXISTS(SELECT FROM private.tenants WHERE id=$1)',self.t))
        await self.act('apply',client=self.other,**self.args)
        await self.enter()

    async def invoice(self, cycle):
        await self.commit(dict(kind='advance',account=self.account))
        self.bill,_=await self.commit(dict(kind='invoice',account=self.account,cycle=cycle))

    async def event(self,kind):
        await self.commit(dict(kind='simulate',event=kind,request=str(uuid4()),amount=None,
                               account=self.account,invoice=self.bill))

    async def test_y07_purchase(self):
        await self.invoice(1)
        await self.act(status=409)
        await self.event('payment')
        self.assertEqual((await self.activate())['controls']['phase'],'current')
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.journal WHERE kind=\'payment\''),1)

    async def invite(self,person,role='sales_agent',action='invite'):
        return (await self.client.post('/api/team',json=dict(action=action,person=str(person),role=role))).status_code

    async def test_y08_roles(self):
        await self.activate()
        member=uuid4()
        self.assertEqual(await self.invite(member),204)
        info=await self.act('team',client=self.other,claims={'sub':str(member)})
        self.assertEqual(info['role'],'sales_agent')
        r=await self.other.post('/api/invitations/accept',json=dict(op='join',invitation=info['invitation']),headers=await self.auth('join',sub=str(member)))
        self.assertEqual(r.status_code,204)
        view=(await self.other.get('/api/workspace')).json()
        self.assertNotIn('controls',view)
        self.assertEqual(view['capability'],'sales_agent')
        self.assertEqual(await self.invite(member,action='remove'),204)
        await self.locked(self.other)

    async def test_y09_seats(self):
        await self.activate()
        people=[uuid4(),uuid4()]
        result=await asyncio.gather(*(self.invite(p) for p in people))
        self.assertEqual(sorted(result),[204,409])
        self.assertEqual(await self.invite(people[result.index(204)],action='cancel'),204)
        self.assertEqual(await self.invite(people[result.index(409)]),204)

    async def test_y10_mapping(self):
        bad=await self.map_plan(dict(self.plan,name='Too large',contacts=1001),'team')
        await self.preview(dict(kind='switch',account=self.account,plan=bad,cadence='monthly'),409)
        self.assertIsNone(await self.db.fetchval('SELECT next_plan FROM platform.subscription'))
        await self.activate()
        for feature in ('API','Reports'):
            await self.commit(dict(kind='flag',scope='account',ref=self.account,feature=feature,block=True))
        await self.locked()
        view=await self.enter()
        self.assertNotIn('intake',view)
        self.assertEqual((await self.client.post('/api/console/state',json={})).status_code,403)

    async def capture(self, ref):
        return (await self.client.post('/api/enquiries',json=dict(reference=ref,label='Test',interest='Demo',
                       operation=str(uuid4()),priority='normal'))).status_code

    async def test_y11_downgrade(self):
        await self.activate()
        self.assertEqual(await self.capture('A'),200)
        self.assertEqual(await self.capture('B'),200)
        person=uuid4()
        self.assertEqual(await self.invite(person),204)
        info=await self.act('team',client=self.other,claims={'sub':str(person)})
        self.assertEqual((await self.other.post('/api/invitations/accept',json=dict(op='join',invitation=info['invitation']),headers=await self.auth('join',sub=str(person)))).status_code,204)
        plan=await self.map_plan(dict(self.plan,name='Starter',contacts=1,seats=1),'starter')
        await self.commit(dict(kind='switch',account=self.account,plan=plan,cadence='monthly'))
        await self.invoice(1)
        await self.event('payment')
        await self.locked(self.other)
        info=await self.act()
        self.assertEqual(info['amend'][0]['id'],str(person))
        await self.act('remove',generation=info['generation'],operation=str(person))
        view=await self.enter()
        self.assertEqual((view['controls']['limit'],view['controls']['used']),(1,2))
        self.assertEqual(await self.capture('C'),409)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.contacts WHERE tenant=$1',self.t),2)

    async def test_y12_grace(self):
        await self.activate()
        self.assertEqual(await self.capture('A'),200)
        await self.invoice(1)
        await self.event('failure')
        await self.act(status=409)  # unpaid trial has no grace
        await self.event('payment')
        await self.invoice(2)
        await self.event('failure')
        self.assertEqual((await self.enter())['controls']['phase'],'grace')
        self.assertEqual(await self.capture('B'),403)
        self.assertEqual(await self.invite(uuid4()),403)
        r=await self.client.post('/api/contacts/edit',json=dict(reference='A',revision=1,label='Existing',fields={}))
        self.assertEqual(r.status_code,204)
        await self.commit(dict(kind='advance',account=self.account))
        await self.locked()
        await self.event('payment')
        await self.locked()
        await self.enter()

    async def test_y13_suspend(self):
        await self.activate()
        await self.second_business()
        self.assertEqual(await self.capture('TASK'),200)
        old=await self.auth('session')
        await self.commit(dict(kind='lifecycle',account=self.account,status='suspended'))
        await self.locked()
        self.assertEqual((await self.other.get('/api/workspace')).json()['name'],'Indigo Labs')
        await self.commit(dict(kind='lifecycle',account=self.account,status='active'))
        await self.locked()
        self.assertEqual((await self.client.post('/api/session',json={},headers=old)).status_code,401)
        await self.enter()
        self.assertFalse(await self.db.fetchval('SELECT private.allowed_work(w) FROM private.work w WHERE tenant=$1',self.t))

    async def test_y14_cancel(self):
        await self.activate()
        await self.commit(dict(kind='cancel',account=self.account))
        await self.locked()
        await self.commit(dict(kind='reactivate',account=self.account))
        await self.act(status=409)
        self.assertEqual(await self.db.fetchval('SELECT tenant FROM private.binding'),self.t)
        self.assertEqual(await self.db.fetchval('SELECT phase FROM platform.subscription'),'ready')

    async def test_y15_conflict(self):
        await self.activate()
        await self.preview(dict(kind='transfer',account=self.account,owner=self.second),409)
        self.assertEqual(await self.db.fetchval('SELECT owner_id FROM private.binding'),self.person)
        self.assertEqual((await self.client.get('/api/workspace')).status_code,200)

    async def test_y16_policy_loss(self):
        await self.activate()
        await self.db.execute('DELETE FROM platform.mapping')
        await self.locked()
        await self.act(status=409)
        for role in ('of_api','of_identity','of_worker','of_platform_api'):
            self.assertFalse(await self.db.fetchval("SELECT has_table_privilege($1::name,'private.binding','SELECT')",role))


    async def test_replaced_invitation(self):
        await self.activate()
        member=str(uuid4())
        await self.invite(member)
        info=await self.act('team',client=self.other,claims={'sub':member})
        await self.invite(member,action='cancel')
        await self.invite(member,role='admin')
        r=await self.other.post('/api/invitations/accept',json=dict(op='join',invitation=info['invitation']),
                                headers=await self.auth('join',sub=member))
        self.assertEqual(r.status_code,401)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.members WHERE tenant=$1',self.t),1)

    async def test_last_contact_race(self):
        await self.activate()
        smaller=await self.map_plan(dict(self.plan,name='Limited',contacts=1),'team')
        await self.commit(dict(kind='switch',account=self.account,plan=smaller,cadence='monthly'))
        await self.invoice(1)
        await self.event('payment')
        await self.enter()
        results=await asyncio.gather(self.capture('A'),self.capture('B'))
        self.assertEqual(sorted(results),[200,409])
        self.assertEqual(await self.db.fetchval('SELECT contact_count FROM private.tenants WHERE id=$1',self.t),1)

    async def test_waiver_grace(self):
        await self.commit(dict(kind='coupon',account=self.account,percent='100',duration='once'))
        await self.invoice(1)
        await self.activate()
        await self.invoice(2)
        await self.event('failure')
        await self.act(status=409)
        await self.locked()

    async def test_contact_pipeline_roundtrip(self):
        await self.activate()
        for i in range(11):
            self.assertEqual(await self.capture(f'RET{i:02}'),200)
        await self.browser(RETURNING_CONTACT)
        page = await self.client.post('/api/enquiries/page',json={'reference':'RET10'})
        self.assertCountEqual([(e['interest'],e['stage']) for e in page.json()['entries']],
                              [('Demo','new'),('Second request','qualified')])

    async def test_activation_browser(self):
        await self.browser(JOURNEY, seed=True)
        await self.browser(PERMISSIONS)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.passkeys WHERE tenant=$1',self.t),1)
        self.assertEqual((await self.client.get('/api/workspace')).json()['name'],'Maple Studio')
        self.assertEqual((await self.other.get('/api/workspace')).json()['capability'],'sales_agent')


    async def test_ac_grace_browser(self):
        await self.activate()
        self.assertEqual(await self.capture('CARE'), 200)
        member = str(uuid4())
        self.assertEqual(await self.invite(member), 204)
        info = await self.act('team', client=self.other, claims={'sub': member})
        joined = await self.other.post('/api/invitations/accept',
            json=dict(op='join', invitation=info['invitation']), headers=await self.auth('join', sub=member))
        self.assertEqual(joined.status_code, 204)
        await self.invoice(1)
        await self.event('payment')
        await self.invoice(2)
        await self.event('failure')
        await self.locked(self.other)
        await self.enter(self.other)
        self.assertEqual((await self.enter())['service_phase'], 'grace')
        await self.browser(GRACE)
        await self.locked(self.other)
        self.assertEqual(await self.capture('DENIED'), 403)
        self.assertEqual((await self.client.get('/api/workspace')).json()['controls']['used'], 1)
        record = await self.client.post('/api/contacts/detail', json=dict(reference='CARE'))
        self.assertEqual(record.json()['label'], 'Updated contact')
        self.assertEqual(record.json()['lifecycle'], 'restricted')
        await self.commit(dict(kind='advance', account=self.account))
        await self.locked()
        await self.event('payment')
        await self.locked()
        self.assertEqual((await self.enter())['service_phase'], 'current')
        await self.browser(CURED)
        self.assertEqual((await self.client.get('/api/workspace')).json()['controls']['used'], 2)

    async def test_ac_readback_browser(self):
        await self.activate()
        await self.browser(READBACK)
        views = (await self.client.get('/api/workspace')).json()['desk']['views']
        self.assertEqual([v['name'] for v in views], ['Delayed', 'Interrupted', 'Reconnect'])

    async def browser(self, steps, *, seed=False):
        if len(sys.argv)!=4:
            self.skipTest('Supply browser tools and compiled CRM')
        proc = await asyncio.create_subprocess_exec('node','-e',BROWSER_START + steps + BROWSER_END,cwd=sys.argv[2],
            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE)
        browser_client=self.client
        seeded=not seed
        member='00000000-0000-4000-8000-000000000002'
        try:
            async with asyncio.timeout(60):
                while line:=await proc.stdout.readline():
                    action=json.loads(line)
                    path=action['path']
                    headers={k:v for k,v in action['headers'].items() if k in
                        ('origin','content-type','x-omni-request','x-omni-context')}
                    # Isolated trusted issuer: no signing key, assertion or cookie in the page.
                    if path=='/api/activation':
                        op=json.loads(action['body'])['op']
                        if op=='recover':
                            self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.sessions WHERE subject=$1 AND tenant=$2 AND NOT revoked',self.person,self.t),0)
                            self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.passkeys WHERE subject=$1',self.person),1)
                        if op=='team':
                            browser_client=self.other
                        headers.update(await self.auth('activation-'+op,sub=member if op=='team' else str(self.person),
                                                       independent_factor=op=='recover'))
                    elif path=='/api/invitations/accept':
                        headers.update(await self.auth('join',sub=member))
                    elif path=='/api/session' and action['method']=='POST':
                        choice=json.loads(action['body']).get('choice')
                        if choice is None:
                            headers.update(await self.auth('session'))
                        else:
                            for entry in await memberships(self.db,self.person):
                                if entry.choice(self.person)==choice:
                                    headers.update(await self.auth('session',selection=choice,
                                        workspace=str(entry.tenant),generation=str(entry.generation)))
                                    break
                    res=await browser_client.request(action['method'],path,headers=headers,content=action.get('body'))
                    self.assertLess(res.status_code,500)
                    if path=='/api/workspace' and res.status_code==200 and browser_client is self.client:
                        self.client.headers['X-Omni-Context']=res.json()['view_id']
                        if not seeded:
                            seeded=True
                            for code,label in [('MAP1','Juniper House'),('MAP2','Willow Studio'),('MAP3','Cedar Works')]:
                                r=await self.client.post('/api/enquiries',json=dict(reference=code,label=label,
                                    interest='Design proposal',operation=str(uuid4()),priority='normal'))
                                self.assertEqual(r.status_code,200)
                    if path=='/api/invitations/accept' and res.status_code==204:
                        r=await self.client.post('/api/enquiries',json=dict(reference='MAP4',label='Oak Workshop',
                            interest='Studio tour',operation=str(uuid4()),priority='high',assigned=member))
                        self.assertEqual(r.status_code,200)
                    response=dict(status=res.status_code,body=res.text,headers={k:res.headers[k] for k in
                        ('content-type','content-security-policy','cache-control') if k in res.headers})
                    proc.stdin.write((json.dumps(response)+'\n').encode())
                    await proc.stdin.drain()
                self.assertEqual(await proc.wait(),0)
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()


BROWSER_START=r"""
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const lines=require('node:readline').createInterface({input:process.stdin});
const input=lines[Symbol.asyncIterator]();
(async()=>{
  const browser=await chromium.launch({executablePath:process.cwd()+'/chromium',args:['--disable-gpu'],
    env:{LD_LIBRARY_PATH:process.cwd()+'/lib',HOME:process.cwd()}});
  try {
    const p=await browser.newPage({serviceWorkers:'block',reducedMotion:'reduce'});
    p.setDefaultTimeout(6500);
    const cdp=await p.context().newCDPSession(p);
    await cdp.send('WebAuthn.enable');
    await cdp.send('WebAuthn.addVirtualAuthenticator',{options:{protocol:'ctap2',transport:'internal',
      hasResidentKey:true,hasUserVerification:true,isUserVerified:true,automaticPresenceSimulation:true}});
    const origin='https://workspace.test';
    const errors=[];
    p.on('pageerror',e=>errors.push(e.name));
    let queue=Promise.resolve();
    await p.route('**/*',route=>{
      const r=route.request(),url=new URL(r.url()),path=url.pathname;
      if(url.origin!==origin||url.search) return route.abort();
      return queue=queue.then(async()=>{
        console.log(JSON.stringify({path,method:r.method(),headers:r.headers(),body:r.postData()}));
        await route.fulfill(JSON.parse((await input.next()).value));
      });
    });
    const click=name=>p.getByRole('button',{name,exact:true}).last().click();
    const seen=text=>p.getByText(text,{exact:true}).first().waitFor();
    const frame=async(width)=>{
      await p.setViewportSize({width,height:820});
      assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    };
    const checkTargets=async (state,selector)=>{
      const original=p.viewportSize();
      for(const width of [320,390,900,1366]){
        await frame(width);
        const failures=await p.locator(selector).evaluate(root=>{
          const errors=[], boxes=[];
          for(const control of root.querySelectorAll('button,select,input,summary')){
            // Closed details can retain layout boxes without exposing a hit target.
            if(!control.checkVisibility({visibilityProperty:true})) continue;
            // A native checkbox and its enclosing clickable label form one target.
            const target=control.type==='checkbox' ? control.labels[0] : control;
            const rect=target.getBoundingClientRect();
            const name=control.getAttribute('aria-label') || control.className || control.tagName;
            if(rect.width<48 || rect.height<48 || rect.left<0 || rect.right>innerWidth)
              errors.push([name,rect.width,rect.height,rect.left]);
            for(const box of boxes){
              if(rect.left<box.right && rect.right>box.left && rect.top<box.bottom && rect.bottom>box.top)
                errors.push([name,'overlap']);
            }
            boxes.push(rect);
          }
          if(!boxes.length) errors.push('missing controls');
          return errors;
        });
        assert.deepEqual(failures,[],`${state} at ${width}: ${JSON.stringify(failures)}`);
      }
      await p.setViewportSize(original);
    };
    const deskTargets=state=>checkTargets(state,'.desk');
    const button=name=>p.getByRole('button',{name,exact:true}).last();
    const disabled=async name=>{await button(name).waitFor();assert(await button(name).isDisabled(),name)};
"""

PERMISSIONS=r"""
    await p.goto(origin+'/');await click('Permissions');
    await p.locator('.desk select').selectOption({index:1});
    assert.equal(await p.locator('.desk input[type=checkbox]').count(),4);
    await deskTargets('owner permissions');
"""

SWITCH=r"""
    await p.goto(origin+'/');await seen('Access overview');
    await click('Security & access');await click('Add a passkey');await seen('Passkey added.');
    await click('Workspace details');await click('Sign out and switch workspace');
    await seen('Verify your identity');await frame(320);
    await click('Sign in to a workspace');await seen('Maple Studio · workspace owner');await frame(320);
    await p.evaluate(()=>window.dispatchEvent(new Event('offline')));
    await seen('Access locked');
    assert.equal(await p.getByText('Maple Studio · workspace owner').count(),0);
    await click('Check connection');
    await click('Sign in to a workspace');await click('Indigo Labs · workspace owner');
    await seen('Access overview');await frame(1366);await click('Workspace details');
    assert((await p.locator('body').innerText()).includes('Indigo Labs'));
    assert(!(await p.locator('body').innerText()).includes('Maple Studio'));
    await p.goto(origin+'/activate');await click('Recover a lost device');await click('I lost all factors');
    await seen('Access stays locked');await click('Return to sign in');
    await click('Recover a lost device');await click('I have another factor');await frame(390);
    await click('Verify and revoke devices');await seen('Devices revoked');
    await p.goto(origin+'/');await seen('Sign in or join');await frame(320);
    await click('Sign in or join');await seen('Verify your identity');
"""

RETURNING_CONTACT=r"""
    let reads=0, creates=0, advances=0;
    p.on('request',r=>{
      if(r.url()===origin+'/api/enquiries/page') reads++;
      if(r.url()===origin+'/api/enquiries') creates++;
      if(r.url()===origin+'/api/enquiries/advance') advances++;
    });
    await p.goto(origin+'/');await seen('Access overview');await click('Contacts');
    const search=p.getByLabel('Search contacts');
    await seen('Page 1 · 10 shown');
    let release;
    const gate=new Promise(done=>release=done);
    await p.route('**/api/contacts/page',async route=>{await gate;await route.fallback()},{times:1});
    await search.fill('absent');await search.press('Enter');await seen('Loading…');
    assert.equal(await p.locator('.pipeline .result').count(),0);release();
    await seen('No matching contacts. Try another name or code.');await click('Clear search');
    assert(await search.evaluate(el=>el===document.activeElement));await seen('Page 1 · 10 shown');
    await p.route('**/api/contacts/page',route=>route.abort(),{times:1});
    await search.fill(' RET ');await click('Find contacts');await click('Retry loading');
    await seen('Page 1 · 10 shown');await click('Next');await seen('Page 2 · 1 shown');
    await p.locator('.result').filter({hasText:'RET10'}).click();await seen('Add enquiry');
    await p.getByLabel('Display name').fill('Unsaved');await disabled('Add enquiry');
    await p.getByLabel('Display name').fill('Test');
    await checkTargets('returning contact','.pipeline');
    await click('Add enquiry');await seen('Demo');assert.equal(reads,1);
    assert(await p.getByLabel('Interest',{exact:true}).evaluate(el=>document.activeElement===el));
    await checkTargets('prefilled enquiry','.pipeline');
    assert.equal(await p.getByLabel('Contact code').inputValue(),'RET10');
    assert.equal(await p.getByLabel('Contact name').inputValue(),'Test');
    await p.getByLabel('Interest',{exact:true}).fill('Second request');
    await p.getByRole('combobox',{name:'Priority',exact:true}).selectOption('high');await click('Review enquiry');
    assert.equal(creates,0);await disabled('Back to contact · RET10');await click('Save enquiry');
    await seen('Enquiry recorded.');await seen('Page 1 · 2 shown');assert.equal(reads,2);
    await p.getByLabel('Filter priority').selectOption('high');await seen('Page 1 · 1 shown');
    await p.getByLabel('Created (UTC)').selectOption('7');await seen('Page 1 · 1 shown');
    await p.getByLabel('Search enquiries').fill('Second');await click('Run search');await seen('Page 1 · 1 shown');
    await click('Timeline');await checkTargets('filtered timeline','.pipeline');const before=reads;
    await click('Qualify');await click('Confirm stage');await seen('Enquiry qualified.');await seen('Page 1 · 1 shown');
    assert.equal(reads,before+1);assert.equal(creates,1);assert.equal(advances,1);
    assert.equal(await p.getByLabel('Filter priority').inputValue(),'high');
    assert.equal(await p.getByLabel('Created (UTC)').inputValue(),'7');
    assert.equal(await p.getByLabel('Search enquiries').inputValue(),'Second');
    await p.locator('.creation-line article').getByText('Qualified',{exact:true}).waitFor();
    await p.route('**/api/enquiries/page',route=>route.abort(),{times:1});
    await p.getByLabel('Filter priority').selectOption('normal');await click('Retry list');
    await seen('No matching enquiries.');await click('Clear filters');await seen('Page 1 · 10 shown');
    await click('Back to contact · RET10');await seen('Page 2 · 1 shown');await seen('Add enquiry');
    assert.equal(await search.inputValue(),'RET');await click('View enquiry history');await seen('Page 1 · 2 shown');
    assert.equal(await p.getByLabel('Contact code').inputValue(),'');
    assert.equal(creates,1);assert.equal(advances,1);
"""

JOURNEY=r"""
    await p.goto(origin+'/activate');
    await seen('Verify your identity');await frame(1366);
    await click('Set up a business account');await click('Verify and continue');await seen('Maple Studio');await frame(390);
    await p.getByLabel('Brand color').selectOption('grove');await frame(1366);
    await click('Accept owner invitation');await seen('Activate workspace');await frame(320);
    await p.reload();await click('Set up a business account');await click('Verify and continue');await seen('Activate workspace');await frame(1366);
    await click('Activate workspace');await seen('Sign in to CRM');await frame(1366);
    await click('Sign in to CRM');await seen('Access overview');
    await seen('Cedar Works');await click('Refresh work');await seen('3 / 200');await seen('3 results');await frame(1366);await click('Customize');await click('+ Add stage');
    await p.getByLabel('Stage 4').fill('Review');await click('+ Add template');
    await p.getByLabel('Template name 1').fill('Budget');await p.getByLabel('Template type 1').selectOption('number');
    await deskTargets('customize');
    await click('Save preferences');await seen('Workspace preferences saved.');await frame(1366);
    await click('Work queue');assert.equal(await p.locator('.desk').count(),1);await p.locator('.desk-toggle').filter({hasText:'MAP3'}).click();
    await p.locator('.desk-editor form select').selectOption('Prepare quote');
    await deskTargets('owner editor');
    const priority=p.getByRole('checkbox',{name:'High priority'});
    // Activate the label outside the 19px indicator, then reverse it by keyboard.
    await priority.locator('..').click({position:{x:32,y:6}});
    assert(await priority.isChecked());
    await priority.focus();await p.keyboard.press('Space');assert(!await priority.isChecked());
    await priority.check();
    await click('Save follow-up');
    await seen('Follow-up scheduled.');await seen('High · Prepare quote');await frame(1366);
    await p.locator('.desk-metrics .today').click();await seen('1 result');await frame(390);
    await p.locator('.desk-saved summary').click();await p.getByLabel('View name').fill('Today');
    await click('Save view');await seen('Personal view saved.');await seen('Saved views · 1');
    await p.locator('.desk-saved button.link').waitFor();await seen('1 result');await frame(320);
    await deskTargets('saved filters');
    await p.reload();await seen('3 results');await seen('Saved views · 1');
    await p.locator('.desk-saved summary').click();await click('Today');await seen('1 result');
    assert.equal(await p.getByLabel('Task status').inputValue(),'today');
    assert.equal(await p.locator('.desk-toggle').count(),1);
    await p.locator('.desk-toggle').filter({hasText:'MAP3'}).waitFor();await frame(900);
    await p.setViewportSize({width:1366,height:820});
    await click('Security & access');await click('Add a passkey');await seen('Passkey added.');await frame(1366);
    await click('Workspace details');await click('Sign out');await seen('Finish setup');
    await click('Security & access');await click('Sign in with a passkey');await seen('Access overview');
    await click('Team & invitations');await seen('Review invite');
    await seen('No invitations on this page.');await seen('Page 1 · 1 shown');await frame(1366);
    const member='00000000-0000-4000-8000-000000000002';
    await p.getByLabel('Recipient ID').fill(member);
    await p.getByLabel('Workspace role').selectOption('sales_agent');
    await click('Review invite');await click('Confirm');await seen('Team change recorded.');
    await seen(member);await p.getByText('2 of 2 seats used',{exact:false}).waitFor();await queue;
    assert(await p.getByRole('button',{name:'Review invite'}).isDisabled());
    await p.goto(origin+'/activate');await click('Review team invitation');
    await seen('Accept and open workspace');await frame(390);
    await click('Accept and open workspace');await seen('Access overview');
    await seen('My work');await seen('Oak Workshop');await frame(1366);
    assert.equal(await p.getByText('Cedar Works').count(),0);
    assert.equal(await p.getByText('Customize',{exact:true}).count(),0);
    await p.locator('.desk-toggle').filter({hasText:'MAP4'}).click();await frame(390);
    assert.equal(await p.getByRole('button',{name:'View enquiry history'}).count(),0);
    await click('Show stage history');await seen('enquiry · created');
    await deskTargets('employee editor');await click('Hide stage history');
    await click('Save follow-up');await seen('Follow-up scheduled.');await seen('High · Call');
    await p.locator('.desk-toggle').filter({hasText:'MAP4'}).click();await click('Mark complete');
    await seen('Follow-up completed.');await p.locator('.desk-metrics .done').click();
    await p.locator('.desk-toggle').filter({hasText:'MAP4'}).click();await seen('Recent changes');await frame(320);
    await frame(1366);
"""

GRACE=r"""
    await p.goto(origin+'/');await seen('Renewal overdue · Limited access');await seen('1 result');
    await p.locator('.desk-toggle').click();await disabled('Save follow-up');await frame(390);
    await deskTargets('grace editor');
    await click('Open pipeline');await seen('New enquiry');await disabled('Review enquiry');
    assert(await p.getByPlaceholder('Unique code').isDisabled());await disabled('Qualify');await frame(320);
    await frame(1366);await click('Deal & history');await seen('Stage history');await disabled('Review assignment');
    await click('Team & invitations');await disabled('Change role');
    await click('Remove');await click('Confirm');await seen('Team change recorded.');
    await p.getByText('1 of 2 seats used',{exact:false}).waitFor();await disabled('Review invite');
    assert(await p.getByLabel('Recipient ID').isDisabled());await seen('No invitations on this page.');
    await click('Workspace controls');await disabled('Prepare export');
    assert(await p.getByLabel('Contact file').isDisabled());
    await click('Workspace profile');assert(await p.locator('button.task').first().isDisabled());
    await click('Security & access');await disabled('Add a passkey');
    await click('Revoke');await click('Confirm');await seen('Access revoked.');
    await click('Contacts');await p.locator('.result').filter({hasText:'CARE'}).click();
    await disabled('Record consent');assert(await p.getByPlaceholder('Evidence UUID').isDisabled());
    assert(await button('Withdraw').isEnabled());
    await disabled('Add enquiry');
    await p.getByLabel('Display name').fill('Updated contact');await click('Save contact');
    await p.getByRole('heading',{name:'Updated contact',exact:true}).waitFor();await frame(1366);
    await click('Restrict contact');await click('Confirm decision');await disabled('Review redaction');
"""

CURED=r"""
    await p.goto(origin+'/');await seen('Access overview');await click('Open pipeline');
    assert.equal(await p.getByText('Renewal overdue · Limited access').count(),0);
    await p.getByPlaceholder('Unique code').fill('RESTORED');await p.getByLabel('Contact name').fill('Renewed');
    await p.getByLabel('Interest',{exact:true}).fill('Quote');await click('Review enquiry');
    await click('Save enquiry');await seen('Enquiry recorded.');await seen('Renewed');await frame(1366);
"""

READBACK=r"""
    await p.goto(origin+'/');await seen('0 results');await p.locator('.desk-saved summary').click();
    await deskTargets('empty queue');
    let writes=0;
    p.on('request',r=>{if(r.url()===origin+'/api/desk/change')writes++});
    const save=async name=>{await p.getByLabel('View name').fill(name);await click('Save view')};
    const notSettled=async()=>{
      assert.equal(await p.getByText('Personal view saved.',{exact:true}).count(),0);
      await disabled('Save view');assert(await p.getByLabel('View name').isDisabled());
    };
    // Hold real responses at both read boundaries; no timers or synthetic successes.
    let releaseWorkspace,releaseQueue;
    const workspaceGate=new Promise(resolve=>releaseWorkspace=resolve);
    const queueGate=new Promise(resolve=>releaseQueue=resolve);
    await p.route('**/api/workspace',async route=>{await workspaceGate;await route.fallback()},{times:1});
    await p.route('**/api/desk/queue',async route=>{await queueGate;await route.fallback()},{times:1});
    await save('Delayed');await seen('Change received. Refreshing workspace…');await notSettled();
    await seen('Saved views · Updating…');await frame(390);releaseWorkspace();
    await seen('Saved views · 1');await seen('Refreshing follow-ups…');await notSettled();releaseQueue();
    await seen('Personal view saved.');await seen('0 results');assert.equal(writes,1);
    await p.route('**/api/desk/queue',route=>route.abort(),{times:1});
    await save('Interrupted');await seen('Queue unavailable.');await seen('Unavailable');
    assert.equal(await p.locator('.desk').getByText('Refreshing…',{exact:true}).count(),0);
    await notSettled();await seen('Saved views · 2');await frame(320);
    await deskTargets('failed queue');
    await click('Retry refresh');await seen('Personal view saved.');await seen('0 results');
    assert.equal(writes,2);assert.equal(await p.locator('.desk-saved button.link').count(),2);
    await frame(1366);await p.route('**/api/workspace',route=>route.abort(),{times:1});
    await save('Reconnect');await seen('Change received, but the workspace could not refresh. Reconnect and check before retrying.');
    assert.equal(await p.locator('.desk').count(),0);await p.reload();await seen('Saved views · 3');
    await seen('0 results');assert.equal(writes,3);
"""

BROWSER_END=r"""
    await queue;await p.close();
    assert.deepEqual(errors,[]);
  } finally {await browser.close();lines.close();process.stdin.destroy()}
})().catch(e=>{console.error(e.name,e.message.split('\n').slice(0,3).join(' ').slice(0,180));process.exitCode=1});
"""

if __name__ == '__main__':
    asyncio.run(install())
    unittest.main(argv=sys.argv[:1])

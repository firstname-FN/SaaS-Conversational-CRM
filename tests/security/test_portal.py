"""Steps R, S and U: synthetic signed proofs and local peer database, never a hosted identity."""
import asyncio
from dataclasses import replace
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

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT/'services/api'), str(ROOT/'ops')]
import portal_api as portal


class PortalTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        socket = Path(sys.argv[1])
        self.assertTrue(str(socket).startswith('/tmp/of-pg-'))
        self.db = await asyncpg.connect(host=str(socket), database='postgres', ssl=False)
        self.addAsyncCleanup(self.db.close)
        self.assertEqual(await self.db.fetchval('SHOW listen_addresses'), '')
        extra = ',platform.mapping,platform.designation,private.binding' if getattr(self, 'activation_profile', False) else ''
        await self.db.execute('''TRUNCATE platform.principal,platform.audit,platform.login,platform.review,
            platform.account,platform.plan,platform.coupon,platform.recipient,platform.flag,platform.partner,
            platform.preset,platform.notice,platform.support_link,platform.support_member,platform.support_case,
            platform.support_event,platform.support_lease,platform.support_copy,platform.quarantine,
            platform.subscription,platform.meter,platform.provisioned,platform.invoice,platform.instruction,
            platform.receipt,platform.journal,platform.phase_log''' + extra)
        await self.db.execute("UPDATE platform.catalog SET blocked='{}',revision=gen_random_uuid()")
        self.first,self.second,self.unverified = [str(uuid4()) for _ in range(3)]
        await self.db.execute("""INSERT INTO platform.recipient(id,badge,verified) VALUES
            ($1,'BO-0001',true),($2,'BO-0002',true),($3,'BO-0003',false)""",self.first,self.second,self.unverified)
        self.owner, self.staff = uuid4(), uuid4()
        await self.db.execute("""INSERT INTO platform.principal(actor,badge,authority) VALUES
            ($1,'PL-0001','owner'),($2,'PL-0002','disabled')""", self.owner, self.staff)
        self.key = Ed25519PrivateKey.generate()
        self.trust = portal.Trust(portal.ORIGIN, portal.ISSUER, self.key.public_key(), socket)
        self.app = portal.create(self.trust)
        await self.enterAsyncContext(self.app.app.router.lifespan_context(self.app.app))
        self.a, self.b = [await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app), base_url=portal.ORIGIN,
            headers={'Origin': portal.ORIGIN, 'X-Omni-Request': '1'})) for _ in range(2)]
        await self.login(self.a, await self.proof(self.owner))
        self.state = await self.call(self.a)
        self.change = dict(command='change', view=self.state['view'], target=str(self.staff),
            revision=self.state['staff'][0]['revision'], permission='personal_history', hours=1, reason='review')

    async def proof(self, actor, **overrides):
        epoch = await self.db.fetchval('SELECT epoch FROM platform.principal WHERE actor=$1', actor)
        now = int(time.time())
        claims = dict(iss=portal.ISSUER, aud=portal.AUDIENCE, sub=str(actor), epoch=str(epoch or uuid4()),
                      iat=now, exp=now+60, auth_time=now, amr=['mfa','passkey'], jti=str(uuid4()))
        return jwt.encode({**claims, **overrides}, self.key, algorithm='EdDSA')

    async def login(self, client, assertion, status=204):
        r = await client.post('/api/session', json={}, headers={'Authorization':'Bearer '+assertion})
        self.assertEqual(r.status_code, status)
        if status == 204:
            for attr in ['HttpOnly','Secure','SameSite=strict','Path=/']:
                self.assertIn(attr, r.headers['set-cookie'])

    async def call(self, client, action=None, status=200):
        r = await client.post('/api/platform', json=action or {'command':'state'})
        self.assertEqual(r.status_code, status)
        self.assertEqual(r.headers['cache-control'], 'no-store')
        self.assertIn("frame-ancestors 'none'", r.headers['content-security-policy'])
        return r.json()

    async def test_identity(self):
        with self.assertRaises(ValueError):
            portal.create(replace(self.trust, origin='https://workspace.test'))
        await self.call(self.b, status=401)
        await self.login(self.b, await self.proof(self.staff), 401)
        await self.login(self.b, await self.proof(uuid4()), 401)
        for invalid in [dict(iss='local-case-mfa'), dict(aud='omniflow-session'), dict(amr=['mfa']),
                        dict(amr=['mfa','email']), dict(auth_time=int(time.time())-121),
                        dict(epoch=str(uuid4())), dict(workspace=str(uuid4()))]:
            await self.login(self.b, await self.proof(self.owner, **invalid), 401)
        signed = await self.proof(self.owner, amr=['mfa','totp'])
        await self.login(self.b, signed)
        await self.login(self.b, signed, 401)
        self.assertEqual((await self.call(self.b))['method'], 'totp')
        await self.call(self.b, dict(command='history', view=self.state['view']), 401)
        await self.call(self.a, dict(command='logout', view=self.state['view']))
        await self.call(self.a, status=401)

    async def test_staff(self):
        await self.call(self.a, self.change)
        await self.login(self.b, await self.proof(self.staff))
        member = await self.call(self.b)
        self.assertNotIn('staff', member)
        await self.call(self.b, {**self.change, 'view':member['view']}, 403)
        own = await self.call(self.b, dict(command='history', view=member['view']))
        self.assertTrue(own['entries'])
        self.assertEqual({x['actor'] for x in own['entries']}, {'PL-0002'})
        stale = await self.proof(self.staff)
        rev = (await self.call(self.a))['staff'][0]['revision']
        await self.call(self.a, {**self.change, 'revision':rev, 'permission':'disabled', 'hours':None})
        await self.call(self.b, status=401)
        rev = (await self.call(self.a))['staff'][0]['revision']
        await self.call(self.a, {**self.change,'revision':rev,'permission':'session'})
        await self.login(self.b, stale, 401)
        await self.login(self.b, await self.proof(self.staff))
        await self.call(self.b, dict(command='history', view=(await self.call(self.b))['view']), 403)
        rows = (await self.call(self.a, dict(command='history', view=self.state['view'])))['entries']
        self.assertTrue(any(x['target']=='PL-0002' and x['event']=='set_disabled' for x in rows))
        self.assertTrue(any(x['actor']=='PL-0002' and x['outcome']=='denied' for x in rows))

    async def test_isolation(self):
        for role in ('of_api','of_identity','of_worker','of_case_api','of_case_auth','of_guard'):
            self.assertFalse(await self.db.fetchval("SELECT has_schema_privilege($1::name,'platform','USAGE')", role))
        for role in ('of_platform_guard','of_platform_api','of_platform_auth'):
            for schema in ('private','crm','casework'):
                self.assertFalse(await self.db.fetchval("SELECT has_schema_privilege($1::name,$2::text,'USAGE')", role, schema))
        with self.assertRaises(asyncpg.UniqueViolationError):
            await self.db.execute("UPDATE platform.principal SET authority='owner' WHERE actor=$1", self.staff)
        for route in ('/api/workspace','/api/case','/api/coupons','/portal_api.py'):
            self.assertEqual((await self.a.get(route)).status_code, 404)
        tenants = await self.db.fetch('SELECT id FROM private.tenants LIMIT 2')
        self.assertEqual(len(tenants), 2)
        for tenant in tenants:
            await self.call(self.a, dict(command='state', workspace=str(tenant['id'])), 422)
        for key, value in [('permission','owner'), ('permission','coupon'), ('hours',True), ('hours',25)]:
            await self.call(self.a, {**self.change,key:value}, 422)
        await self.call(self.a, {**self.change,'target':str(self.owner)}, 403)
        for headers in [{'Origin':'https://workspace.test'}, {'X-Omni-Request':'0'}]:
            self.assertEqual((await self.a.post('/api/platform', headers=headers, json=self.change)).status_code,403)
        r = await self.a.post('/api/platform', headers={'Content-Type':'application/json'},
                              content=b'{"command":"history","command":"state"}')
        self.assertEqual(r.status_code,422)

    async def test_concurrent_change(self):
        await self.login(self.b, await self.proof(self.owner))
        second = {**self.change, 'view':(await self.call(self.b))['view']}
        responses = await asyncio.gather(self.a.post('/api/platform',json=self.change),
                                         self.b.post('/api/platform',json=second))
        self.assertEqual(sorted(r.status_code for r in responses), [200,409])
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM platform.audit WHERE event='set_personal_history' AND outcome='allowed'"),1)

    async def test_expiry(self):
        await self.call(self.a,self.change)
        await self.login(self.b,await self.proof(self.staff))
        await self.db.execute("UPDATE platform.login SET proof=now()-interval '6 minutes' WHERE actor=$1",self.owner)
        await self.call(self.a,self.change,403)
        await self.db.execute("UPDATE platform.login SET proof=now()-interval '16 minutes'")
        await self.call(self.b,status=401)
        await self.call(self.a,status=401)
        await self.db.execute("UPDATE platform.principal SET until_at=now() WHERE actor=$1",self.staff)
        await self.login(self.b,await self.proof(self.staff),401)

    async def test_designation_loss(self):
        await self.db.execute("UPDATE platform.principal SET authority='disabled' WHERE actor=$1", self.owner)
        await self.call(self.a, self.change, 401)
        await self.db.execute("UPDATE platform.principal SET authority='owner' WHERE actor=$1", self.owner)
        await self.call(self.a,status=401)

    async def test_audit_failure(self):
        await self.db.execute('ALTER POLICY append_log ON platform.audit WITH CHECK (false)')
        try:
            await self.call(self.a,self.change,503)
            self.assertEqual(await self.call(self.a),self.state)
        finally:
            await self.db.execute('ALTER POLICY append_log ON platform.audit WITH CHECK (true)')

    async def directory(self):
        return await self.call(self.a, dict(command='directory',view=self.state['view']))

    async def preview(self, change, status=200):
        data = await self.directory()
        body = dict(command='preview', view=self.state['view'], change=change, reason='setup', revision=data['revision'])
        result = await self.call(self.a,body,status)
        if status == 200:
            self.assertEqual(data, await self.directory())
            return {**body, 'command':'confirm', 'review':result['review']}, result['impact']

    async def commit(self, change):
        request, impact = await self.preview(change)
        result = await self.call(self.a,request)
        self.assertEqual(result['outcome'],'allowed')
        return result['resource'], impact

    async def accounts(self):
        self.plan = dict(kind='plan',name='Growth',monthly=500000,annual=5000000,trial=14,
                         seats=10,contacts=10000,features=['Inbox','Reports'])
        self.plan_id, _ = await self.commit(self.plan)
        self.create = dict(kind='create',name='Maple Studio',owner=self.first,plan=self.plan_id,cadence='monthly')
        self.maple, _ = await self.commit(self.create)
        self.indigo, _ = await self.commit({**self.create,'name':'Indigo Labs','owner':self.second})
        self.coupon = dict(kind='coupon',account=self.maple,percent='100',duration='once')

    async def test_business_lifecycle(self):
        await self.accounts()
        await self.preview({**self.create,'name':'Other','owner':str(uuid4())},409)
        await self.preview({**self.create,'name':'Other','owner':self.unverified},409)
        await self.commit(dict(kind='transfer',account=self.maple,owner=self.second))
        data = await self.directory()
        self.assertEqual(data['accounts'][1]['owner_id'],self.second)
        self.assertTrue(data['accounts'][1]['trial_end'])
        await self.commit(dict(kind='rename',account=self.maple,name='Maple House'))
        for status in ['suspended','active','archived']:
            _, impact = await self.commit(dict(kind='lifecycle',account=self.maple,status=status))
            self.assertEqual(impact['after'],['Inbox','Reports'] if status=='active' else [])
            if status!='active':
                await self.preview(self.coupon,409)
        await self.preview(dict(kind='lifecycle',account=self.maple,status='active'),409)
        self.assertEqual((await self.directory())['accounts'][0]['status'],'active')

    async def test_plans_flags_partners(self):
        await self.accounts()
        new, impact = await self.commit({**self.plan,'annual':4000000,'features':['Inbox','Automation']})
        self.assertEqual(impact['version'],2)
        self.assertEqual({x['plan_id'] for x in (await self.directory())['accounts']},{self.plan_id})
        _, impact = await self.commit(dict(kind='contract',account=self.maple,plan=new,cadence='annual'))
        self.assertEqual(impact['fee'],4000000)
        flag = dict(kind='flag',scope='global',ref=None,feature='Inbox',block=True)
        _, impact = await self.commit(flag)
        self.assertEqual(impact['changed_workspaces'],['Indigo Labs','Maple Studio'])
        await self.commit({**flag,'scope':'account','ref':self.maple})
        _, impact = await self.commit({**flag,'block':False})
        self.assertEqual(impact['changed_workspaces'],['Indigo Labs'])
        _, impact = await self.commit({**flag,'scope':'plan','ref':self.plan_id})
        self.assertEqual(impact['changed_workspaces'],['Indigo Labs'])
        partner = dict(kind='partner',name='Oak',type='Agency',brand='Oak Team',commission='5.5',ref=None)
        agency, _ = await self.commit(partner)
        await self.commit(dict(kind='link',account=self.maple,ref=agency))
        _, impact = await self.commit({**partner,'ref':agency,'type':'Reseller'})
        self.assertEqual(impact['linked_accounts'],['Maple Studio'])
        await self.commit(dict(kind='link',account=self.maple,ref=None))
        self.assertTrue(all(not x['partner_id'] for x in (await self.directory())['accounts']))

    async def test_templates_and_notices(self):
        await self.accounts()
        base = dict(kind='defaults',accent='Ocean',density='Compact')
        first,_ = await self.commit(base)
        await self.commit(dict(kind='pin',account=self.indigo,ref=first))
        _,report = await self.commit({**base,'accent':'Slate'})
        self.assertEqual(report['changed_workspaces'],['Maple Studio'])
        await self.commit(base)
        data = await self.directory()
        self.assertEqual(data['presets'][0]['version'],3)
        self.assertEqual(data['accounts'][0]['preset_id'],first)
        notice = dict(kind='notice',message='Service window',scope='account',ref=self.maple,delay=2,hours=1)
        ref,report = await self.commit(notice)
        self.assertEqual(report['audience'],['Maple Studio'])
        self.assertEqual((await self.directory())['notices'][0]['phase'],'Scheduled')
        await self.commit(dict(kind='retract',ref=ref))
        await self.preview(dict(kind='retract',ref=ref),409)
        await self.preview({**notice,'message':'Unsafe <tag>'},422)
        await self.commit(dict(kind='lifecycle',account=self.indigo,status='suspended'))
        _,report = await self.commit({**notice,'delay':0,'scope':'global','ref':None})
        self.assertEqual(report['audience'],['Maple Studio'])
        await self.db.execute("UPDATE platform.notice SET starts=now()-interval '2 hours',ends=now()-interval '1 hour' WHERE NOT retracted")
        self.assertEqual({x['phase'] for x in (await self.directory())['notices']},{'Expired','Retracted'})

    async def test_coupon_lifecycle(self):
        await self.accounts()
        for duration, cycles in [('once',None), ('recurring',3), ('ongoing',None)]:
            change = {**self.coupon,'duration':duration,'cycles':cycles}
            ref, result = await self.commit(change)
            self.assertEqual((result['net'],result['discount']),(0,500000))
            await self.preview(change,409)
            for percent, cost in [('10',450000),('12.5',437500),('100',0)]:
                _, result = await self.commit({**change,'kind':'amend','ref':ref,'percent':percent})
                self.assertEqual(result['net'],cost)
            await self.preview(dict(kind='contract',account=self.maple,plan=self.plan_id,cadence='annual'),409)
            remove = dict(kind='delete',account=self.maple,ref=ref)
            await self.preview(remove,409)
            await self.preview({**remove,'kind':'revoke','account':self.indigo},409)
            await self.commit({**remove,'kind':'revoke'})
            await self.preview({**remove,'account':self.indigo},409)
            confirm,_ = await self.preview(remove)
            self.assertTrue((await self.directory())['coupons'][0]['revoked'])
            await self.call(self.a,confirm)
            await self.call(self.a,confirm,409)
            self.assertEqual((await self.directory())['coupons'],[])
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.coupon'),0)
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM platform.audit WHERE event LIKE 'business:delete:%'"),3)

    async def test_business_authorization(self):
        await self.accounts()
        await self.call(self.a,self.change)
        await self.login(self.b,await self.proof(self.staff))
        staff = (await self.call(self.b))['view']
        await self.call(self.b,dict(command='directory',view=staff),403)
        confirm,_ = await self.preview(self.coupon)
        await self.call(self.b,{**confirm,'view':staff},403)
        await self.call(self.b,{**confirm,'command':'preview','review':None,'view':staff},403)
        await self.call(self.a,{**confirm,'change':{**self.coupon,'account':self.indigo}},409)
        await self.call(self.a,{**confirm,'change':{**self.coupon,'percent':'99'}},409)
        await self.call(self.a,{**confirm,'reason':'policy'},409)
        await self.call(self.a,{**confirm,'view':str(uuid4())},401)
        await self.db.execute("UPDATE platform.review SET expires=now()")
        await self.call(self.a,confirm,409)
        confirm,_ = await self.preview(self.coupon)
        await self.db.execute("UPDATE platform.login SET proof=now()-interval '6 minutes' WHERE actor=$1",self.owner)
        await self.call(self.a,confirm,403)
        self.assertEqual((await self.directory())['coupons'],[])

    async def test_business_review_scope(self):
        await self.accounts()
        request, _ = await self.preview(self.coupon)
        second, _ = await self.preview({**self.coupon,'account':self.indigo})
        await self.call(self.a,request,409)
        await self.login(self.b, await self.proof(self.owner))
        other = (await self.call(self.b))['view']
        await self.call(self.b,{**second,'view':other},409)
        pending = {**second,'command':'preview','view':other,'review':None}
        approval = await self.call(self.b,pending)
        await self.call(self.a,second)
        await self.call(self.b,{**pending,'command':'confirm','review':approval['review']},409)
        self.assertEqual([x['account_id'] for x in (await self.directory())['coupons']],[self.indigo])
        for role in ('of_platform_auth','of_platform_api'):
            for function in ('platform.directory()', 'platform.apply_business(jsonb)'):
                self.assertFalse(await self.db.fetchval("SELECT has_function_privilege($1::name,$2::text,'EXECUTE')",role,function))

    async def test_business_races(self):
        await self.accounts()
        confirm,_ = await self.preview(self.coupon)
        await self.db.execute('ALTER POLICY append_log ON platform.audit WITH CHECK (false)')
        try:
            await self.call(self.a,confirm,503)
            self.assertEqual((await self.directory())['coupons'],[])
        finally:
            await self.db.execute('ALTER POLICY append_log ON platform.audit WITH CHECK (true)')
        results = await asyncio.gather(*(self.a.post('/api/platform',json=confirm) for _ in range(2)))
        self.assertEqual(sorted(r.status_code for r in results),[200,409])
        self.assertEqual(len((await self.directory())['coupons']),1)

    async def test_coupon_validation(self):
        await self.accounts()
        for rate in ['0','100.000001','-2','1.0000001','NaN','Infinity','1e2',True,10]:
            await self.preview({**self.coupon,'percent':rate},422)
        for bad in [dict(cycles=1),dict(duration='recurring'),dict(duration='recurring',cycles=True),
                    dict(duration='recurring',cycles=0),dict(duration='ongoing',cycles=3),dict(net=0)]:
            await self.preview({**self.coupon,**bad},422)
        _,impact = await self.preview({**self.coupon,'percent':'0.0001'})
        self.assertEqual(impact['discount'],1)

    async def test_browser(self):
        await self.run_browser(BROWSER)
        await self.call(self.a,status=401)
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM platform.audit WHERE target=$1",self.staff),2)

    async def run_browser(self, script):
        if len(sys.argv) != 3:
            self.skipTest('Use run_local.py with --browser')
        # Serve the actual static responses, but keep signed proofs and cookies in ASGI clients.
        proc = await asyncio.create_subprocess_exec('node','-e',script,cwd=sys.argv[2],
            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE)
        try:
            async with asyncio.timeout(80):
                while raw := await proc.stdout.readline():
                    request = json.loads(raw)
                    if request['path'] == '/api/platform':
                        result = await self.a.post('/api/platform', json=request['action'])
                    else:
                        self.assertIn(request['path'], ('/', '/style.css','/main.js','/business.js','/reporting.js','/support.js'))
                        result = await self.a.get(request['path'])
                    headers = {k:result.headers[k] for k in ('content-type','content-security-policy','cache-control')}
                    reply = dict(status=result.status_code, headers=headers, body=result.text)
                    proc.stdin.write((json.dumps(reply)+'\n').encode())
                    await proc.stdin.drain()
                self.assertEqual(await proc.wait(), 0)
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()


BROWSER_SETUP = r"""
const {chromium} = require('playwright-core');
const assert = require('node:assert/strict');
const lines = require('node:readline').createInterface({input:process.stdin});
const input = lines[Symbol.asyncIterator]();
const origin = 'https://platform.test';
(async()=>{
  const browser=await chromium.launch({executablePath:process.cwd()+'/chromium',args:['--disable-gpu'],
    env:{LD_LIBRARY_PATH:process.cwd()+'/lib',HOME:process.cwd()}});
  try {
    const p = await browser.newPage({serviceWorkers:'block'});
    p.setDefaultTimeout(5000);
    const errors = [];
    p.on('pageerror',e=>errors.push(e.name));
    let queue = Promise.resolve();
    await p.route('**/*', route=>{
      const r=route.request(),url=new URL(r.url()),path=url.pathname;
      if (url.origin!==origin || url.search || !['/','/main.js','/business.js','/reporting.js','/support.js','/style.css','/api/platform'].includes(path)) {
        errors.push('external'); return route.abort();
      }
      return queue=queue.then(async()=>{
        const action = path==='/api/platform' ? r.postDataJSON() : undefined;
        if (action) assert.equal(r.headers()['x-omni-request'],'1');
        console.log(JSON.stringify({path,action}));
        await route.fulfill(JSON.parse((await input.next()).value));
      });
    });
    await p.goto(origin);
    const click = name=>p.getByRole('button',{name,exact:true}).click();
    const seen = text=>p.getByText(text,{exact:true}).first().waitFor();
    const fits = async()=>assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await seen('PL-0001 · Super Admin');
    await p.setViewportSize({width:1366,height:900});
    const fill = (name,text)=>p.getByLabel(name,{exact:true}).fill(text);
    const choose = (name,value)=>p.getByRole('combobox',{name,exact:true}).selectOption(value);
    const review = async label=>{
      await click('Review change');
      await click('Confirm '+label);
      await seen('Service change saved.');
    };
"""

BROWSER_FLOW = r"""
    await click('Plans & pricing');
    await click('New plan');
    await fill('Plan name','Growth');
    await fill('Monthly · INR','5000');
    await fill('Annual · INR','50000');
    await fill('Trial days','14');
    await fill('Seats','12');
    await p.getByLabel('Inbox',{exact:true}).check();
    await p.getByLabel('Reports',{exact:true}).check();
    await review('publish plan');
    await seen('Growth · v1');
    await click('Workspaces');
    await click('Create workspace');
    await fill('Workspace name','Maple Studio');
    await review('create workspace');
    await seen('Maple Studio');
    await click('Transfer owner');
    await review('transfer ownership');
    await seen('BO-0002');
    await click('Partners');
    await click('Add partner');
    await fill('Name','Oak House');
    await fill('Brand','Oak Team');
    await fill('Commission %','7.5');
    await review('save partner');
    await seen('Oak House');
    await click('Workspaces');
    await click('Assign partner');
    await choose('Partner',{label:'Oak House'});
    await review('change assignment');
    await seen('Oak House');
    await click('Feature controls');
    await p.getByRole('button',{name:'Block feature'}).first().click();
    await review('change feature rule');
    await seen('Blocked at this scope');
    await click('Defaults & notices');
    await click('New template');
    await review('publish defaults');
    await click('New notice');
    await fill('Notice','Scheduled maintenance');
    await review('schedule notice');
    await seen('Scheduled maintenance');
    await click('Retract');
    await review('retract notice');
    await p.getByText(/Retracted ·/).waitFor();
    await click('Coupons');
    await click('Create coupon');
    await click('100%');
    await choose('Duration','recurring');
    await fill('Billing cycles','6');
    await click('Review change');
    await seen('₹0.00');
    await click('Confirm issue coupon');
    await p.getByText(/100% · 6 cycles · Authorized/).waitFor();
    await p.setViewportSize({width:320,height:800});
    await fits();
    await click('Edit coupon');
    await fill('Discount %','12.5');
    await choose('Duration','ongoing');
    await fits();
    await review('edit coupon');
    await p.getByText(/12.5% · Until revoked · Authorized/).waitFor();
    await click('Revoke coupon');
    await review('revoke coupon');
    await click('Delete permanently');
    await click('Review change');
    await p.getByText(/Irreversible/).waitFor();
    await fits();
    await click('Cancel');
    await click('Delete permanently');
    await review('permanent deletion');
    await seen('No coupons');
    await click('Workspaces');
    await click('Suspend');
    await review('change workspace status');
    await seen('suspended');
    await click('Reactivate');
    await review('change workspace status');
    await seen('active');
    await p.setViewportSize({width:1366,height:900});
    await click('Subscriptions');
    await click('Enroll workspace');
    await fill('Illustrative tax %','18');
    await fill('Processing fee %','2');
    await review('enroll workspace');
    await seen('Recorded · trial');
    const advance=async prefix=>{
      await p.getByRole('button',{name:new RegExp('^'+prefix)}).click();
      await review('advance clock');
      await seen('ready');
    };
    await advance('Trial ends');
    await click('Coupons');
    await click('Create coupon');
    await click('100%');
    await choose('Duration','once');
    await review('issue coupon');
    await click('Subscriptions');
    await click('Issue invoice');
    await click('Review change');
    await seen('Invoice total');
    await click('Confirm issue invoice');
    await seen('current');
    await click('Invoices');
    await seen('Zero due');
    assert.equal(await p.getByText('Record payment').count(),0);
    await click('Subscriptions');
    await advance('Renews');
    await click('Add usage');
    await choose('Meter','Voice');
    await fill('Units','100');
    await review('add usage');
    await seen('₹200.00');
    await click('Issue invoice');
    await click('Review change');
    await seen('₹6,136.00');
    await click('Confirm issue invoice');
    await seen('open');
    await click('Invoices');
    await seen('Outstanding');
    await click('Payment failed');
    await review('simulate event');
    await click('Subscriptions');
    await seen('grace');
    await p.getByRole('button',{name:/^Grace ends/}).click();
    await review('advance clock');
    await seen('suspended');
    await click('Invoices');
    await seen('Overdue');
    await click('Record payment');
    await review('simulate event');
    await seen('Paid');
    await click('Settlements');
    await seen('₹6,013.28');
    await click('Match payout');
    await fill('Amount · INR','6000');
    await click('Review change');
    await click('Confirm simulate event');
    await p.getByText(/Mismatch/).waitFor();
    await click('Match payout');
    await review('simulate event');
    await p.getByText(/₹6,013.28 · Verified/).waitFor();
    await p.locator('summary').first().click();
    await seen('platform merchant → clearing');
    await p.setViewportSize({width:320,height:800});
    await fits();
    await click('Subscriptions');
    await seen('current');
    await fits();
    await click('Staff & security');
    for (const width of [1366,768,390,320]) {
      await p.setViewportSize({width,height:760});
      await fits();
      await click('Manage PL-0002');
      await fits();
      await p.keyboard.press('Escape');
    }
    await click('Manage PL-0002');
    await p.selectOption('#permission','personal_history');
    await click('Confirm change');
    await seen('Staff access updated.');
    await p.getByText(/Personal security history · Until/).waitFor();
    await p.emulateMedia({colorScheme:'dark'});
    await click('Manage PL-0002');
    await p.selectOption('#permission','disabled');
    assert(await p.locator('#hours').isHidden());
    await click('Confirm change');
    await seen('Disabled');
    await click('Audit history');
    await seen('PL-0001 → PL-0002 · Revoke access');
    await fits();
    await p.evaluate(()=>window.dispatchEvent(new Event('offline')));
    await seen('Offline. Access locked.');
    assert(!(await p.locator('body').innerText()).includes('PL-0002'));
    await click('Check session');
    await click('Sign out');
    await seen('Signed out.');
"""

BROWSER_END = r"""
    assert.deepEqual(errors,[]);
  } finally {
    await browser.close(); lines.close(); process.stdin.destroy();
  }
})().catch(e=>{console.error(e.name, e.stack.match(/\[eval\]:[0-9:]+/)?.[0]); process.exitCode=1;});
"""


BROWSER = BROWSER_SETUP + BROWSER_FLOW + BROWSER_END

if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1])

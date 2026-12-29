"""V25. Standalone in-process operator origin and isolated synthetic credentials."""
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
import test_access as fixture

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'ops'))
import cases


class CaseTests(unittest.IsolatedAsyncioTestCase):
    exchange = fixture.AccessTests.exchange
    read = fixture.AccessTests.read

    async def asyncSetUp(self):
        await fixture.AccessTests.asyncSetUp(self)
        self.addAsyncCleanup(self.db.execute,'UPDATE private.tenants SET suspended=true WHERE id=$1',self.tenant)
        self.key = Ed25519PrivateKey.generate()
        self.trust = cases.Trust(cases.ORIGIN,'local-case-mfa',self.key.public_key(),Path(sys.argv[1]))
        self.portal = cases.create(self.trust,Path(sys.argv[3]) if len(sys.argv)==4 else None)
        await self.enterAsyncContext(self.portal.app.router.lifespan_context(self.portal.app))
        self.ticket = await self.owner_action('SELECT crm.raise_queue_ticket()')
        self.assertIsNotNone(self.ticket)
        self.people = [uuid4() for _ in range(3)]
        start = await self.db.fetchval('SELECT count(*)::int FROM private.case_staff')
        await self.db.executemany('INSERT INTO private.case_staff(actor,badge) VALUES($1,$2)',
            [(actor,f'OP-{start+i+1:04}') for i,actor in enumerate(self.people)])
        await self.db.execute('UPDATE private.case_staff SET platform_owner=true WHERE actor=$1',self.people[0])
        self.addAsyncCleanup(self.db.execute,'UPDATE private.case_staff SET enabled=false WHERE actor=$1',self.people[0])
        await self.db.execute('''INSERT INTO private.case_file(id,tenant,workspace_alias,code,requester,reviewer_a,reviewer_b)
            VALUES($1,$2,'Oak House',$3,$4,$5,$6)''', self.ticket,self.tenant,f'Q-{start+1:06}',*self.people)
        self.clients = [await self.client() for _ in self.people]
        for i,client in enumerate(self.clients):
            r = await self.login(client,self.proof(i))
            self.assertEqual(r.status_code,204)
            self.assertIn('HttpOnly',r.headers['set-cookie'])
            self.assertIn('Secure',r.headers['set-cookie'])
            self.assertIn('SameSite=strict',r.headers['set-cookie'])

    async def owner_action(self, query, *args):
        async with self.db.transaction():
            await self.db.execute("SELECT set_config('omni.session',encode(verifier,'hex'),true) FROM private.sessions WHERE view_id=$1",self.view['view_id'])
            await self.db.execute('SET LOCAL ROLE of_api')
            return await self.db.fetchval(query,*args)

    async def test_owner_ticket_required(self):
        self.assertIsNone(await self.owner_action('SELECT crm.raise_queue_ticket()'))
        await self.activate()
        active = await self.act(0)
        self.assertTrue(await self.owner_action('SELECT crm.close_queue_ticket($1)',self.ticket))
        await self.act(0,'read',active,401)
        self.assertEqual((await self.login(await self.client(),self.proof(0))).status_code,401)
        self.assertNotEqual(await self.owner_action('SELECT crm.raise_queue_ticket()'),self.ticket)
        await self.act(0,status=401)

    async def test_ticket_owner_and_designation(self):
        await self.db.execute('UPDATE private.case_staff SET platform_owner=false WHERE actor=$1',self.people[0])
        self.assertEqual((await self.login(await self.client(),self.proof(0))).status_code,401)
        await self.act(0,status=401)
        await self.db.execute('UPDATE private.case_staff SET platform_owner=true WHERE actor=$1',self.people[0])
        await self.act(0,status=401)

    async def test_expired_owner_ticket(self):
        await self.activate()
        active = await self.act(0)
        await self.db.execute("UPDATE private.owner_ticket SET opened=now()-interval '2 hours' WHERE id=$1",self.ticket)
        await self.act(0,'read',active,401)
        self.assertEqual((await self.login(await self.client(),self.proof(0))).status_code,401)

    async def test_ticket_membership(self):
        await self.db.execute("INSERT INTO private.members(tenant,subject,capability) VALUES($1,$2,'workspace_owner')",self.tenant,uuid4())
        await self.db.execute("UPDATE private.members SET capability='admin' WHERE tenant=$1 AND subject=$2",self.tenant,self.owner)
        self.assertEqual(await self.exchange(self.other,self.owner,'session'),204)
        self.view=await self.read(self.other)
        await self.act(0,status=401)
        await self.db.execute("UPDATE private.owner_ticket SET opened=now()-interval '2 hours' WHERE id=$1",self.ticket)
        self.assertIsNone(await self.owner_action('SELECT crm.raise_queue_ticket()'))

    async def client(self):
        return await self.enterAsyncContext(httpx.AsyncClient(transport=httpx.ASGITransport(app=self.portal),
            base_url=cases.ORIGIN,headers={'Origin':cases.ORIGIN,'X-Omni-Request':'1'}))

    def proof(self,i,**changes):
        now = int(time.time())
        claims = dict(iss=self.trust.issuer,aud='omniflow-case:'+str(self.ticket),iat=now,exp=now+60,
            sub=str(self.people[i]),workspace=str(self.tenant),jti=str(uuid4()),auth_time=now,
            email_verified=True,amr=['mfa'])
        return jwt.encode({**claims,**changes},self.key,algorithm='EdDSA')

    async def login(self,client,assertion):
        return await client.post('/api/session',headers={'Authorization':'Bearer '+assertion},json={'ticket':str(self.ticket)})

    async def act(self,i,command='state',state=None,status=200):
        body = {'command':command}
        if command!='state':
            row = state or await self.act(i)
            body.update(view=row['view'],revision=row['revision'])
        r = await self.clients[i].post('/api/case',json=body)
        self.assertEqual(r.status_code,status)
        self.assertEqual(r.headers['cache-control'],'no-store')
        self.assertIn("frame-ancestors 'none'",r.headers['content-security-policy'])
        return r.json()

    async def activate(self):
        await self.act(0,'request')
        await self.act(1,'approve')
        row = await self.act(2,'approve')
        self.assertEqual(row['phase'],'active')
        self.assertEqual(row['votes'],2)
        self.assertFalse(row['canRead'])
        self.assertTrue(await self.db.fetchval("""SELECT deadline BETWEEN now()+interval '899 seconds'
            AND now()+interval '900 seconds' FROM private.case_file WHERE id=$1""",self.ticket))

    async def test_actor_origin_and_case_binding(self):
        client = await self.client()
        with self.assertRaises(ValueError):
            cases.create(replace(self.trust,origin=self.origin))
        for changes in (dict(aud='omniflow-session'),dict(workspace=str(uuid4())),dict(amr=[]),
                        dict(auth_time=int(time.time())-200),dict(sub=str(self.owner)),dict(aud='omniflow-case:'+str(uuid4()))):
            self.assertEqual((await self.login(client,self.proof(0,**changes))).status_code,401)
        proof = self.proof(0)
        self.assertEqual((await self.login(client,proof)).status_code,204)
        self.assertEqual((await self.login(client,proof)).status_code,401)
        for extra,status in [({'Origin':self.origin},403),({'Host':'workspace.test'},400),({'X-Omni-Request':'0'},403)]:
            self.assertEqual((await client.post('/api/case',headers=extra,json={'command':'state'})).status_code,status)
        for patch in ({'tenant':str(self.tenant)},{'actor':str(self.owner)},{'duration':60},{'command':'send'}):
            self.assertEqual((await client.post('/api/case',json={'command':'state',**patch})).status_code,422)
        self.assertEqual((await self.owner_client.post('/api/case',json={'command':'state'})).status_code,404)
        self.assertEqual((await client.get('/api/workspace')).status_code,404)

    async def test_dual_control_and_termination(self):
        await self.act(1,'request',status=409)
        await self.act(0,'read',status=409)
        draft = await self.act(0)
        await self.act(0,'request',draft)
        await self.act(0,'request',draft,409)
        await self.act(0,'approve',status=409)
        await self.act(1,'approve',await self.act(2),409)
        row = await self.act(1,'approve')
        self.assertEqual(row['votes'],1)
        self.assertFalse(row['canVote'])
        await self.act(1,'approve',status=409)
        await self.act(0,'read',status=409)
        await self.act(2,'approve')
        await self.act(2,'read',status=409)
        other = await self.client()
        self.assertEqual((await self.login(other,self.proof(0))).status_code,204)
        self.assertFalse((await other.post('/api/case',json={'command':'state'})).json()['canRead'])
        active = await self.act(0)
        self.assertTrue(active['canRead'])
        self.assertIsNone(active['metrics'])
        self.assertEqual((await self.act(1,'end'))['phase'],'ended')
        await self.act(0,'read',active,409)
        await self.act(0,'request',status=409)
        self.assertEqual((await self.act(0))['phase'],'ended')

    async def test_review_race_and_denial(self):
        await self.act(0,'request')
        async def vote(i,row):
            return await self.clients[i].post('/api/case',json=dict(command='approve',view=row['view'],revision=row['revision']))
        rows = await asyncio.gather(self.act(1),self.act(2))
        responses = await asyncio.gather(*(vote(i+1,row) for i,row in enumerate(rows)))
        self.assertEqual(sorted(r.status_code for r in responses),[200,409])
        self.assertEqual((await self.act(0))['votes'],1)
        remaining = 1 if responses[0].status_code==409 else 2
        self.assertEqual((await self.act(remaining,'deny'))['phase'],'denied')
        await self.act(0,'read',status=409)

    async def test_metadata_isolation_and_immutable_history(self):
        body = fixture.AccessTests.intent(self)
        self.assertEqual((await self.owner_client.post('/api/enquiries',json=body)).status_code,200)
        second = uuid4()
        self.addAsyncCleanup(self.db.execute,'UPDATE private.tenants SET suspended=true WHERE id=$1',second)
        self.assertEqual(await self.exchange(self.other,self.owner,'provision',second),204)
        await self.read(self.other)
        self.assertEqual((await self.other.post('/api/enquiries',json=body)).status_code,200)
        await self.activate()
        row = await self.act(0,'read')
        self.assertEqual(set(row['metrics']),{'waiting','leased','dead','oldest'})
        self.assertEqual(row['metrics']['waiting'],1)
        for forbidden in (body['label'],body['reference'],str(self.owner),str(self.tenant),str(second),str(self.ticket)):
            self.assertNotIn(forbidden,json.dumps(row))
        self.assertEqual([a['event'] for a in row['history']],['read','activated','approved','requested'])
        for role in ('of_case_api','of_case_auth','of_api','of_identity','of_worker','of_operator'):
            try:
                await self.db.execute('SET ROLE '+role)
                for sql in ('SELECT * FROM private.work','UPDATE private.case_audit SET event=\'ended\'',
                            'DELETE FROM private.case_audit','TRUNCATE private.case_audit','SELECT * FROM private.case_session','SELECT * FROM private.owner_ticket'):
                    with self.assertRaises(asyncpg.InsufficientPrivilegeError):
                        await self.db.execute(sql)
                if role!='of_case_api':
                    with self.assertRaises(asyncpg.InsufficientPrivilegeError):
                        await self.db.execute('SELECT casework.act(NULL,NULL,NULL,NULL)')
                if role.startswith('of_case'):
                    with self.assertRaises(asyncpg.InsufficientPrivilegeError):
                        await self.db.execute('SELECT crm.work_report(NULL,NULL)')
            finally:
                await self.db.execute('RESET ROLE')
        self.assertEqual((await self.act(0,'end'))['phase'],'ended')

    async def test_expiry_without_client(self):
        await self.activate()
        active = await self.act(0)
        await self.db.execute("UPDATE private.case_file SET deadline=clock_timestamp()+interval '100 milliseconds' WHERE id=$1",self.ticket)
        await asyncio.sleep(1.35)
        self.assertEqual(await self.db.fetchval('SELECT phase FROM private.case_file WHERE id=$1',self.ticket),'expired')
        await self.act(0,'read',active,409)
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM private.case_audit WHERE ticket=$1 AND event='expired'",self.ticket),1)

    async def test_revocation_survives_reenable(self):
        await self.activate()
        for flag in (False,True):
            await self.db.execute('UPDATE private.case_staff SET enabled=$2 WHERE actor=$1',self.people[1],flag)
        await self.act(1,status=401)
        self.assertEqual((await self.act(0))['phase'],'revoked')
        await self.act(0,'read',status=409)

    async def test_suspension_and_stale_proof(self):
        await self.act(0,'request')
        await self.db.execute("UPDATE private.case_session SET proof=now()-interval '6 minutes' WHERE actor=$1",self.people[1])
        await self.act(1,'approve',status=409)
        await self.db.execute('UPDATE private.tenants SET suspended=true WHERE id=$1',self.tenant)
        await self.act(0,status=401)
        await self.db.execute('UPDATE private.tenants SET suspended=false WHERE id=$1',self.tenant)
        await self.act(0,status=401)
        self.assertEqual(await self.db.fetchval('SELECT phase FROM private.case_file WHERE id=$1',self.ticket),'revoked')

    async def test_pending_expiry_and_stale_view(self):
        await self.act(0,'request')
        pending = await self.act(1)
        await self.db.execute('UPDATE private.case_file SET deadline=now() WHERE id=$1',self.ticket)
        await self.act(1,'approve',pending,409)
        self.assertEqual((await self.act(2))['phase'],'expired')
        await self.act(0,'request',status=409)

    async def test_recovery_closes_active_case(self):
        await self.activate()
        await self.db.execute('SELECT private.quarantine_restore()')
        await self.act(0,status=401)
        self.assertEqual(await self.db.fetchval('SELECT phase FROM private.case_file WHERE id=$1',self.ticket),'revoked')
        self.assertEqual(await self.db.fetchval('SELECT event FROM private.case_audit WHERE ticket=$1 ORDER BY seq DESC LIMIT 1',
                                                self.ticket),'revoked')

    async def test_scope_lock_and_cancel(self):
        with self.assertRaises(asyncpg.RaiseError):
            await self.db.execute("UPDATE private.case_file SET workspace_alias='Other' WHERE id=$1",self.ticket)
        self.assertEqual((await self.act(0,'end'))['phase'],'ended')
        await self.act(0,'request',status=409)
        await self.act(2,'approve',status=409)

    async def test_browser_case(self):
        await self.browser('workflow')

    async def test_browser_expiry(self):
        await self.browser('expiry')

    async def browser(self,mode):
        if len(sys.argv)!=4:
            self.skipTest('Use run_local.py with --browser')
        if mode=='expiry':
            await self.activate()
        entry = await self.clients[0].get('/')
        self.assertEqual(entry.status_code,200)
        self.assertIn("frame-ancestors 'none'",entry.headers['content-security-policy'])
        self.assertEqual(entry.headers['cache-control'],'no-store')
        proc = await asyncio.create_subprocess_exec('node','-e',BROWSER,sys.argv[3],mode,cwd=sys.argv[2],
            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE)
        try:
            async with asyncio.timeout(45):
                while raw := await proc.stdout.readline():
                    request = json.loads(raw)
                    self.assertIn(request['i'],(0,1,2))
                    # Accelerate only the isolated fixture after proving the real grant duration.
                    if mode=='expiry' and request['action']['command']=='read':
                        await self.db.execute("UPDATE private.case_file SET deadline=now()+interval '3 seconds' WHERE id=$1",self.ticket)
                    result = await self.clients[request['i']].post('/api/case',json=request['action'])
                    proc.stdin.write((json.dumps(dict(status=result.status_code,body=result.text))+'\n').encode())
                    await proc.stdin.drain()
                self.assertEqual(await proc.wait(),0)
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
        self.assertEqual((await self.act(0))['phase'],'ended' if mode=='workflow' else 'expired')
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM private.case_audit WHERE ticket=$1 AND event='read'",self.ticket),1)


# Three isolated browser contexts, each connected to its own preverified
# in-process session. Never send the signed assertions to the browser.
BROWSER = r"""
const { chromium } = require('playwright-core');
const assert = require('node:assert/strict');
const lines = require('node:readline').createInterface({input:process.stdin});
const input = lines[Symbol.asyncIterator]();
const origin = 'https://operator.test';
const button = (p,name) => p.getByRole('button',{name,exact:true});
const seen = (p,text) => p.getByText(text,{exact:true}).first().waitFor();
let queue = Promise.resolve();
const problems=[];
async function open(browser,i) {
  const p=await browser.newPage({reducedMotion:'reduce',serviceWorkers:'block'});
  p.setDefaultTimeout(6500);
  p.on('pageerror',e=>problems.push(e.name));
  await p.route('**/*',route=>{
    const r=route.request(),url=new URL(r.url()),path=url.pathname;
    if(url.origin!==origin || url.search) { problems.push('outside');return route.abort(); }
    if(path==='/' || /^\/assets\/[\w-]+\.(css|js)$/.test(path))
      return route.fulfill({path:process.argv[1]+(path==='/'?'/index.html':path)});
    if(path!=='/api/case' || r.method()!=='POST' || r.headers()['x-omni-request']!=='1') {
      problems.push('outside contract');return route.abort();
    }
    return queue=queue.then(async()=>{
      console.log(JSON.stringify({i,action:r.postDataJSON()}));
      const reply=JSON.parse((await input.next()).value);
      await route.fulfill({...reply,contentType:'application/json'});
    });
  });
  await p.goto(origin);
  await seen(p,'Queue metadata only');
  return p;
}
async function layout(p,width) {
  await p.setViewportSize({width,height:800});
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth &&
    [...document.querySelectorAll('button,summary')].every(el=>el.offsetHeight>=48 && el.offsetWidth>=48)));
  const cdp=await p.context().newCDPSession(p);
  const tree=await cdp.send('Accessibility.getFullAXTree');
  assert(!tree.nodes.some(n=>!n.ignored && ['button','DisclosureTriangle'].includes(n.role.value) && !n.name?.value));
  await cdp.detach();
}
(async()=>{
  const browser=await chromium.launch({executablePath:process.cwd()+'/chromium',args:['--disable-gpu'],
    env:{LD_LIBRARY_PATH:process.cwd()+'/lib',HOME:process.cwd()}});
  try {
    if(process.argv[2]==='expiry') {
      const p=await open(browser,0);
      await button(p,'View queue snapshot').click();
      await seen(p,'Queue snapshot');
      await seen(p,'Time limit reached');
      assert.equal(await p.locator('aside,.snapshot').count(),0);
      assert.equal(await button(p,'View queue snapshot').count(),0);
      assert.deepEqual(problems,[]);
      return;
    }
    const [owner,a,b]=await Promise.all([0,1,2].map(i=>open(browser,i)));
    for (const width of [320,390,900,1280]) await layout(owner,width);
    await owner.keyboard.press('Tab');
    assert(await button(owner,'Submit for review').evaluate(el=>el.matches(':focus-visible')));
    await owner.keyboard.press('Enter');
    await seen(owner,'Awaiting approval');
    assert.equal(await button(owner,'Approve request').count(),0);
    await button(a,'Approve request').click();
    await button(a,'Back').click();
    await button(a,'Approve request').click();
    await button(a,'Confirm approval').press('Enter');
    await seen(a,'1 of 2 approvals');
    await seen(b,'1 of 2 approvals');
    assert.equal(await button(a,'Approve request').count(),0);
    assert.equal(await button(owner,'View queue snapshot').count(),0);
    await button(b,'Approve request').click();
    await button(b,'Confirm approval').click();
    await seen(owner,'Temporary support active');
    assert.equal(await button(b,'View queue snapshot').count(),0);
    await owner.getByRole('complementary',{name:'Active session'}).waitFor();
    await button(owner,'View queue snapshot').click();
    await seen(owner,'Queue snapshot');
    for (const width of [1280,900,390,320]) await layout(owner,width);
    await owner.emulateMedia({forcedColors:'active'});
    await owner.locator('summary').focus();
    await owner.keyboard.press('Enter');
    await owner.getByText(/Queue snapshot viewed/).waitFor();
    await button(a,'End now').click();
    await seen(owner,'Case closed');
    assert.equal(await owner.locator('aside,.snapshot').count(),0);
    assert.equal(await button(owner,'View queue snapshot').count(),0);
    await owner.context().setOffline(true);
    await seen(owner,'Operator verification');
    assert.equal(await owner.locator('details,ol').count(),0);
    await queue;
    assert.deepEqual(problems,[]);
  } finally {
    await browser.close();lines.close();process.stdin.destroy();
  }
})().catch(e=>{console.error(e.name,e.message.split('\n')[0],e.stack.match(/\[eval\]:\d+/g));process.exitCode=1});
"""

if __name__=='__main__':
    unittest.main(argv=[sys.argv[0]],verbosity=2)

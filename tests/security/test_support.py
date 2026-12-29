"""Step T: separate synthetic CRM, operator and independent reviewer contexts."""
import asyncio
import json
from pathlib import Path
import sys
import unittest
from uuid import uuid4

import httpx
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

import test_portal as platform_fixture
import test_access as crm_fixture
import owner_support
import foundation


class SupportTests(unittest.IsolatedAsyncioTestCase):
    proof = platform_fixture.PortalTests.proof
    login = platform_fixture.PortalTests.login
    call = platform_fixture.PortalTests.call
    accounts = platform_fixture.PortalTests.accounts
    directory = platform_fixture.PortalTests.directory
    preview = platform_fixture.PortalTests.preview
    commit = platform_fixture.PortalTests.commit
    exchange = crm_fixture.AccessTests.exchange
    read = crm_fixture.AccessTests.read

    async def asyncSetUp(self):
        await platform_fixture.PortalTests.asyncSetUp(self)
        await self.accounts()
        await self.call(self.a,self.change)
        await self.login(self.b,await self.proof(self.staff))
        self.review_view = (await self.call(self.b))['view']
        self.signer = Ed25519PrivateKey.generate()
        trust = foundation.Trust('https://workspace.test','local-test',self.signer.public_key(),Path(sys.argv[1]))
        self.site = owner_support.create(trust)
        await self.enterAsyncContext(self.site.app.router.lifespan_context(self.site.app))
        self.left,self.right,self.member = [await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.site),base_url=trust.origin,
            headers={'Origin':trust.origin,'X-Omni-Request':'1'})) for _ in range(3)]
        await self.db.execute("DELETE FROM private.admission WHERE purpose='exchange'")
        self.tenant,self.other = uuid4(),uuid4()
        self.user = uuid4()
        for client,tenant,account,recipient in [(self.left,self.tenant,self.maple,self.first),
                                                (self.right,self.other,self.indigo,self.second)]:
            person = uuid4()
            self.profile = dict(name='Local business',zone='UTC',accent='iris',version=1)
            self.assertEqual(await self.exchange(client,person,'provision',tenant),204)
            await self.read(client)
            await self.db.execute("INSERT INTO private.members(tenant,subject,capability) VALUES($1,$2,'readonly')",tenant,self.user)
            await self.db.execute('''INSERT INTO platform.support_link(account,tenant,recipient,owner_subject,reviewer)
                VALUES($1,$2,$3,$4,$5)''',account,tenant,recipient,person,self.staff)
            await self.db.execute('''INSERT INTO platform.support_member(account,subject,alias,layout)
                VALUES($1,$2,'Member 01',$3)''',account,self.user,'Compact' if client==self.left else 'Comfortable')
        self.assertEqual(await self.exchange(self.member,self.user,'session'),204)
        await self.read(self.member)

    async def owner_action(self,op='state',client=None,status=200,**args):
        r = await (client or self.left).post('/api/owner-support',json=dict(op=op,**args))
        self.assertEqual(r.status_code,status)
        return r.json()

    async def operate(self,op,client=None,status=200,**args):
        return await self.call(client or self.a,dict(command='support',op=op,
            view=self.review_view if client==self.b else self.state['view'],**args),status)

    async def ticket(self,purpose='repair'):
        data = await self.owner_action('open',member='Member 01',purpose=purpose)
        return dict(account=self.maple,case=data['cases'][0]['id'])

    async def enroll_maple(self):
        await self.commit(dict(kind='enroll',account=self.maple,tax_bps=0,fee_bps=0))
        await self.commit(dict(kind='advance',account=self.maple))
        self.invoice,_ = await self.commit(dict(kind='invoice',account=self.maple,cycle=1))

    async def post_event(self,event,amount=None):
        return await self.commit(dict(kind='simulate',event=event,amount=amount,request=str(uuid4()),
                                      account=self.maple,invoice=self.invoice))

    async def test_subscription_revokes_private_access(self):
        await self.enroll_maple()
        await self.post_event('failure')
        ticket = await self.ticket()
        grant = await self.operate('prepare',choice='Comfortable',**ticket)
        # Second verified platform session advances the same contract past grace.
        await self.login(self.b,await self.proof(self.owner))
        second = await self.call(self.b)
        directory = await self.call(self.b,dict(command='directory',view=second['view']))
        advance = dict(command='preview',view=second['view'],reason='policy',revision=directory['revision'],
                       change=dict(kind='advance',account=self.maple))
        review = await self.call(self.b,advance)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.support_lease'),1)
        await self.call(self.b,{**advance,'command':'confirm','review':review['review']})
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.support_lease'),0)
        await self.operate('apply',status=403,lease=grant['lease'],**ticket)
        await self.owner_action('open',status=403,member='Member 01',purpose='repair')
        await self.operate('incident',status=403,account=self.maple,choice='security',member='Member 01',reference='SEC-123456')
        self.assertNotIn(self.maple,[a['id'] for a in (await self.operate('queue'))['accounts']])
        self.assertIsNotNone((await self.owner_action())['cases'][0]['closed'])
        await self.post_event('payment')
        await self.operate('preview',status=403,**ticket)
        fresh = await self.ticket('display')
        self.assertEqual((await self.operate('preview',**fresh))['layout'],'Compact')
        await self.operate('exit')
        await self.commit(dict(kind='cancel',account=self.maple))
        await self.operate('preview',status=403,**fresh)
        await self.owner_action('open',status=403,member='Member 01',purpose='repair')

    async def test_restore_rechecks_settlement(self):
        await self.enroll_maple()
        await self.post_event('payment')
        ticket = await self.ticket('restore')
        self.assertFalse((await self.operate('queue'))['cases'][0]['reconciled'])
        await self.operate('backup',status=403,**ticket)
        await self.post_event('payout',400000)
        await self.operate('backup',status=403,**ticket)
        await self.post_event('payout')
        start = await self.operate('backup',**ticket)
        await self.operate('apply',lease=start['lease'],**ticket)
        snapshot = (await self.operate('queue'))['cases'][0]['copy']
        stage = await self.operate('restore',snapshot=snapshot,**ticket)
        # A correction in a different platform session must invalidate the staged restore,
        # even after the clawback brings the unsettled amount back to zero.
        await self.login(self.b,await self.proof(self.owner))
        original = self.a,self.state
        self.a,self.state = self.b,await self.call(self.b)
        try:
            await self.post_event('refund',10000)
            await self.post_event('payout')
        finally:
            self.a,self.state = original
        await self.operate('apply',lease=stage['lease'],snapshot=snapshot,status=403,**ticket)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.quarantine'),0)
        await self.operate('exit')
        self.assertTrue((await self.operate('queue'))['cases'][0]['billing_changed'])
        await self.operate('restore',snapshot=snapshot,status=403,**ticket)
        report = await self.call(self.a,dict(command='report',view=self.state['view']))
        self.assertEqual((report['totals']['settled'],report['totals']['unsettled']),(490000,0))

    async def test_private_entry_invalidates_quote(self):
        ticket = await self.ticket('display')
        quote,_ = await self.preview(self.coupon)
        await self.operate('preview',**ticket)
        await self.call(self.a,quote,403)
        await self.operate('exit')
        await self.call(self.a,quote,409)
        self.assertEqual((await self.directory())['coupons'],[])
        await self.commit(self.coupon)

    async def test_owner_boundary(self):
        await self.owner_action('open',self.member,403,member='Member 01',purpose='repair')
        await self.owner_action('open',status=422,member='Member 01',purpose='security')
        await self.owner_action('open',status=422,member='Member 01',purpose='repair',account=self.indigo)
        await self.operate('preview',status=403,account=self.maple,case=str(uuid4()))
        ticket = await self.ticket('display')
        await self.owner_action('open',status=409,member='Member 01',purpose='repair')
        await self.owner_action('close',self.right,403,case=ticket['case'])
        self.assertEqual((await self.owner_action(client=self.right))['cases'],[])
        await self.operate('preview',status=403,case=ticket['case'],account=self.indigo)
        await self.operate('preview',self.b,403,**ticket)
        await self.operate('prepare',status=403,choice='Reset',**ticket)
        grant = await self.operate('preview',**ticket)
        self.assertEqual((grant['layout'],grant['role']),('Compact','readonly'))
        self.assertNotIn('staff',await self.call(self.a))
        await self.call(self.a,self.change,403)
        await self.call(self.a,dict(command='directory',view=self.state['view']),403)
        await self.call(self.a,dict(command='report',view=self.state['view']),403)
        await self.operate('apply',status=403,lease=grant['lease'],**ticket)
        await self.operate('prepare',status=403,choice='Reset',**ticket)
        await self.owner_action('close',case=ticket['case'])
        await self.operate('pulse',status=403,lease=grant['lease'],**ticket)
        await self.operate('preview',status=403,**ticket)
        self.assertIsNotNone((await self.owner_action())['cases'][0]['closed'])

    async def test_report_only_counts_open_owner_tickets(self):
        await self.commit(dict(kind='enroll',account=self.maple,tax_bps=0,fee_bps=0))
        ticket = await self.ticket('display')
        command = dict(command='report',view=self.state['view'])
        report = await self.call(self.a,command)
        self.assertEqual(report['tickets'],1)
        for value in ('Member 01','Compact',ticket['case'],str(self.tenant),str(self.user),'display'):
            self.assertNotIn(value,json.dumps(report))
        await self.owner_action('close',case=ticket['case'])
        self.assertEqual((await self.call(self.a,command))['tickets'],0)

    async def test_repair(self):
        ticket = await self.ticket()
        for value in ['Reset','Comfortable','Compact']:
            grant = await self.operate('prepare',choice=value,**ticket)
            await self.operate('apply',status=403,lease=str(uuid4()),**ticket)
            await self.operate('apply',lease=grant['lease'],**ticket)
            await self.operate('apply',status=403,lease=grant['lease'],**ticket)
            view = await self.operate('preview',**ticket)
            self.assertEqual(view['layout'],'Default' if value=='Reset' else value)
            await self.operate('exit')
        grant = await self.operate('prepare',choice='Reset',**ticket)
        await self.owner_action('close',case=ticket['case'])
        await self.operate('apply',status=403,lease=grant['lease'],**ticket)
        self.assertEqual(await self.db.fetchval('SELECT layout FROM platform.support_member WHERE account=$1',self.indigo),'Comfortable')
        events = (await self.owner_action())['cases'][0]['events']
        self.assertTrue(any(e['actor']=='PL-0001' and e['action']=='updated layout override' for e in events))

    async def test_expiry_and_revocation(self):
        ticket = await self.ticket()
        grant = await self.operate('preview',**ticket)
        await self.db.execute('UPDATE platform.support_lease SET expires=now()')
        await self.operate('pulse',status=403,lease=grant['lease'],**ticket)
        grant = await self.operate('prepare',choice='Reset',**ticket)
        await self.db.execute('UPDATE private.members SET active=false WHERE tenant=$1 AND subject=$2',self.tenant,self.user)
        await self.operate('apply',status=403,lease=grant['lease'],**ticket)
        await self.db.execute('UPDATE private.members SET active=true WHERE tenant=$1 AND subject=$2',self.tenant,self.user)
        await self.operate('preview',status=403,**ticket)
        ticket = await self.ticket()
        await self.db.execute("UPDATE platform.account SET status='suspended' WHERE id=$1",self.maple)
        await self.operate('preview',status=403,**ticket)

    async def test_incident(self):
        incident = dict(account=self.maple,choice='security',member='Member 01',reference='SEC-123456')
        await self.operate('incident',self.b,403,**incident)
        await self.operate('incident',status=422,**{**incident,'choice':'repair'})
        result = await self.operate('incident',**incident)
        ticket = dict(case=result['case'],account=self.maple)
        await self.operate('incident',status=403,**incident)
        self.assertEqual((await self.owner_action())['cases'][0]['reference'],incident['reference'])
        self.assertEqual((await self.owner_action(client=self.right))['cases'],[])
        await self.owner_action('acknowledge',case=ticket['case'])
        await self.operate('prepare',choice='Compact',status=403,**ticket)
        await self.operate('preview',**ticket)
        await self.operate('exit')
        await self.operate('resolve',**ticket)
        await self.operate('review',status=403,case=ticket['case'])
        reviews = (await self.operate('reviews',self.b))['reviews']
        self.assertEqual(len(reviews),1)
        self.assertNotIn('layout',reviews[0])
        await self.operate('review',self.b,case=ticket['case'])
        self.assertIsNotNone((await self.owner_action())['cases'][0]['reviewed'])

    async def test_recovery(self):
        ticket = await self.ticket('restore')
        await self.operate('preview',status=403,**ticket)
        start = await self.operate('backup',**ticket)
        await self.operate('apply',lease=start['lease'],**ticket)
        snapshot = (await self.operate('queue'))['cases'][0]['copy']
        await self.operate('restore',snapshot=str(uuid4()),status=403,**ticket)
        await self.db.execute("UPDATE platform.support_member SET layout='Comfortable',revision=gen_random_uuid() WHERE account=$1",self.maple)
        stage = await self.operate('restore',snapshot=snapshot,**ticket)
        await self.operate('apply',lease=stage['lease'],snapshot=snapshot,**ticket)
        self.assertEqual(await self.db.fetchval("SELECT image->>'layout' FROM platform.quarantine"),'Compact')
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM platform.support_member WHERE layout='Comfortable'"),2)
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM platform.quarantine WHERE image ? 'authority'"),0)

    async def test_hold_and_commercial_change(self):
        ticket = await self.ticket('restore')
        await self.db.execute('UPDATE platform.support_link SET hold=true')
        await self.operate('backup',status=403,**ticket)
        await self.db.execute('UPDATE platform.support_link SET hold=false')
        start = await self.operate('backup',**ticket)
        await self.operate('apply',lease=start['lease'],**ticket)
        snapshot = (await self.operate('queue'))['cases'][0]['copy']
        await self.commit(self.coupon)
        stage = await self.operate('restore',snapshot=snapshot,**ticket)
        await self.operate('apply',status=403,lease=stage['lease'],snapshot=snapshot,**ticket)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.quarantine'),0)

    async def test_audit_rollback(self):
        ticket = await self.ticket()
        change = await self.operate('prepare',choice='Reset',**ticket)
        await self.db.execute('ALTER POLICY append ON platform.support_event WITH CHECK(false)')
        try:
            await self.operate('apply',lease=change['lease'],status=503,**ticket)
        finally:
            await self.db.execute('ALTER POLICY append ON platform.support_event WITH CHECK(true)')
        self.assertEqual(await self.db.fetchval('SELECT layout FROM platform.support_member WHERE account=$1',self.maple),'Compact')

    async def test_stale_case_and_session(self):
        ticket = await self.ticket()
        grant = await self.operate('prepare',choice='Comfortable',**ticket)
        await self.db.execute('UPDATE platform.support_member SET revision=gen_random_uuid() WHERE account=$1',self.maple)
        await self.operate('apply',status=403,lease=grant['lease'],**ticket)
        await self.db.execute("UPDATE platform.support_case SET deadline=now()")
        await self.operate('preview',status=403,**ticket)
        ticket = await self.ticket()
        await self.operate('preview',**ticket)
        await self.db.execute("UPDATE platform.principal SET authority='disabled' WHERE actor=$1",self.owner)
        await self.operate('queue',status=401)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.support_lease'),0)
        self.assertGreater(await self.db.fetchval("SELECT count(*) FROM platform.audit WHERE event='support_refused'"),0)

    async def test_recovery_isolation(self):
        first = await self.ticket('restore')
        second = dict(account=self.indigo,case=(await self.owner_action('open',self.right,member='Member 01',purpose='restore'))['cases'][0]['id'])
        for ticket in (first,second):
            grant = await self.operate('backup',**ticket)
            await self.operate('apply',lease=grant['lease'],**ticket)
        copies = {c['account']:c['copy'] for c in (await self.operate('queue'))['cases']}
        await self.operate('restore',snapshot=copies[self.indigo],status=403,**first)
        grant = await self.operate('restore',snapshot=copies[self.maple],**first)
        await self.operate('apply',status=403,snapshot=copies[self.indigo],lease=grant['lease'],**first)
        await self.db.execute("UPDATE platform.support_copy SET checksum=decode('00','hex') WHERE item=$1",first['case'])
        await self.operate('apply',status=403,snapshot=copies[self.maple],lease=grant['lease'],**first)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.quarantine'),0)

    async def test_browser_support(self):
        if len(sys.argv)!=3:
            self.skipTest('Use run_local.py with --browser')
        proc = await asyncio.create_subprocess_exec('node','-e',BROWSER,cwd=sys.argv[2],
            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE)
        try:
            async with asyncio.timeout(80):
                while raw := await proc.stdout.readline():
                    req = json.loads(raw)
                    client = {'owner':self.left,'admin':self.a,'reviewer':self.b}[req['actor']]
                    path = req['path']
                    if req['actor']=='owner':
                        self.assertIn(path,('/support','/support.js','/style.css','/api/owner-support'))
                    else:
                        self.assertIn(path,('/','/main.js','/support.js','/business.js','/reporting.js','/style.css','/api/platform'))
                    if 'action' in req:
                        headers = {'X-Omni-Context':req['context']} if client==self.left else {}
                        response = await client.post(path,json=req['action'],headers=headers)
                    else:
                        response = await client.get(path)
                    headers = {k:response.headers[k] for k in ('content-type','content-security-policy','cache-control')}
                    reply = dict(status=response.status_code,headers=headers,body=response.text)
                    proc.stdin.write((json.dumps(reply)+'\n').encode())
                    await proc.stdin.drain()
                self.assertEqual(await proc.wait(),0)
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.quarantine'),1)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.support_lease'),0)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.coupon'),0)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.invoice WHERE account=$1',self.maple),2)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.invoice WHERE account=$1',self.indigo),0)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.provisioned'),1)
        self.assertEqual(await self.db.fetchval("SELECT sum(amount) FROM platform.journal WHERE kind='payout'"),490000)


BROWSER = r"""
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const lines=require('node:readline').createInterface({input:process.stdin});
const input=lines[Symbol.asyncIterator]();
let queue=Promise.resolve();
const errors=[];
async function open(browser,actor){
  const p=await browser.newPage({serviceWorkers:'block',viewport:{width:1366,height:900}});
  const origin=actor==='owner'?'https://workspace.test':'https://platform.test';
  p.setDefaultTimeout(8500);
  p.on('pageerror',e=>errors.push(e.name));
  await p.route('**/*',route=>{
    const r=route.request(),url=new URL(r.url());
    if(url.origin!==origin||url.search){errors.push('outside');return route.abort()}
    return queue=queue.then(async()=>{
      const action=r.method()==='POST'?r.postDataJSON():undefined;
      if(action)assert.equal(r.headers()['x-omni-request'],'1');
      console.log(JSON.stringify({actor,path:url.pathname,action,context:r.headers()['x-omni-context']}));
      await route.fulfill(JSON.parse((await input.next()).value));
    });
  });
  await p.goto(origin+(actor==='owner'?'/support':'/'));
  return p;
}
const click=(p,name)=>p.getByRole('button',{name,exact:true}).click();
const seen=(p,name)=>p.getByText(name,{exact:true}).first().waitFor();
const fits=async p=>assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
(async()=>{
  const b=await chromium.launch({executablePath:process.cwd()+'/chromium',args:['--disable-gpu'],
    env:{LD_LIBRARY_PATH:process.cwd()+'/lib',HOME:process.cwd()}});
  try{
    const owner=await open(b,'owner'),admin=await open(b,'admin');
    // One enrolled account across R → S → U → V → T. The second account stays independent.
    const review = async label=>{
      await click(admin,'Review change');
      await click(admin,'Confirm '+label);
      await seen(admin,'Service change saved.');
    };
    const tab = name=>click(admin,'Billing: '+name);
    const scoped = async()=>{
      await admin.locator('.billing-scope').waitFor();
      assert.equal(await admin.locator('.billing-scope option:checked').innerText(),'Maple Studio');
      assert(!(await admin.locator('#panel article:not(.billing-scope)').allInnerTexts()).join(' ').includes('Indigo Labs'));
    };
    await seen(admin,'PL-0001 · Super Admin');
    await click(admin,'Workspaces');
    await seen(admin,'Indigo Labs');
    await admin.locator('article').filter({hasText:'Maple Studio'}).getByRole('button',{name:'Manage billing'}).click();
    await scoped();
    await click(admin,'Enroll workspace');
    await admin.getByLabel('Processing fee %').fill('2');
    await review('enroll workspace');
    await seen(admin,'Recorded · trial');
    for(const width of [320,390,540,768,900,1024,1366]){
      await admin.setViewportSize({width,height:900});
      await fits(admin);
      assert(await admin.locator('.billing-scope button').evaluateAll(nodes=>nodes.length===4 &&
        nodes.every(button=>button.scrollWidth<=button.clientWidth && button.offsetHeight>=48)));
    }
    await tab('Coupons');
    await click(admin,'Create coupon');
    await click(admin,'100%');
    await admin.getByRole('combobox',{name:'Duration'}).selectOption('once');
    await click(admin,'Review change');
    await seen(admin,'₹0.00');
    await click(admin,'Confirm issue coupon');
    await admin.getByText(/100% · One invoice · Authorized/).waitFor();
    const advance = async label=>{
      await tab('Subscriptions');
      await admin.getByRole('button',{name:new RegExp('^'+label)}).click();
      await review('advance clock');
      await seen(admin,'ready');
      await click(admin,'Issue invoice');
      await review('issue invoice');
      await tab('Invoices');
      await scoped();
    };
    await advance('Trial ends');
    await seen(admin,'Zero due');
    assert.equal(await admin.getByText('Record payment').count(),0);
    await tab('Coupons');
    await click(admin,'Delete permanently');
    await click(admin,'Review change');
    await seen(admin,'Irreversible. Remove this revoked coupon permanently from the account. Audit evidence remains.');
    assert(await admin.getByRole('button',{name:'Cancel',exact:true}).evaluate(b=>b===document.activeElement));
    await admin.keyboard.press('Escape');
    await click(admin,'Delete permanently');
    await review('permanent deletion');
    await seen(admin,'No coupons');
    await advance('Renews');
    await seen(admin,'Outstanding');
    await seen(admin,'−₹5,000.00');
    await click(admin,'Record payment');
    await review('simulate event');
    await seen(admin,'Paid');
    await tab('Settlements');
    await seen(admin,'₹4,900.00');
    await click(admin,'Match payout');
    await review('simulate event');
    await admin.getByText(/₹4,900.00 · Verified/).waitFor();
    await admin.setViewportSize({width:320,height:850});
    await scoped();
    await fits(admin);
    await admin.getByRole('combobox',{name:'Billing workspace'}).selectOption({label:'Indigo Labs'});
    await seen(admin,'No invoices');
    await fits(admin);
    await admin.setViewportSize({width:1366,height:900});
    await click(admin,'Analytics');
    await seen(admin,'₹60,000.00');
    await click(admin,'Financials');
    await seen(admin,'₹4,900.00');
    await seen(admin,'₹100.00');
    await click(admin,'Subscribers');
    await seen(admin,'1 of 1 subscribers');
    await admin.getByText('Maple Studio',{exact:true}).click();
    assert.equal(await admin.locator('tbody tr').count(),2);
    await owner.getByRole('combobox',{name:'Allowed work'}).selectOption('repair');
    await click(owner,'Open ticket');
    await seen(owner,'ticket opened');
    await click(admin,'Support access');
    await seen(admin,'Maple Studio · Member 01');
    await click(admin,'View as user');
    await seen(admin,'Layout: Compact');
    await admin.locator('#countdown').getByText(/remaining/).waitFor();
    assert(await admin.locator('nav').isHidden());
    await click(admin,'Exit access');
    await click(admin,'Review elevated action');
    await seen(admin,'Current: Compact → Proposed: Comfortable');
    await click(admin,'Confirm as Super Admin');
    await seen(admin,'updated layout override');
    await click(admin,'View as user');
    await seen(admin,'Layout: Comfortable');
    await admin.setViewportSize({width:320,height:800});
    await fits(admin);
    await click(owner,'Close ticket');
    await seen(owner,'owner closed ticket');
    await seen(admin,'Check your session again.');
    assert(!(await admin.locator('body').innerText()).includes('Member 01'));
    await owner.setViewportSize({width:390,height:850});
    await fits(owner);
    await admin.setViewportSize({width:1366,height:900});
    await click(admin,'Check session');
    await click(admin,'Support access');
    await admin.locator('summary').click();
    await admin.getByRole('combobox',{name:'Affected workspace'}).selectOption({label:'Maple Studio'});
    await admin.getByRole('combobox',{name:'Necessity and scope'}).selectOption('recovery');
    await admin.getByLabel('Incident reference').fill('REC-123456');
    await click(admin,'Open incident and notify owner');
    await seen(admin,'REC-123456 · Open');
    await click(owner,'Refresh support');
    await seen(owner,'incident opened · owner notified');
    await click(owner,'Acknowledge notice');
    await seen(owner,'notice acknowledged');
    await click(admin,'Review backup');
    await click(admin,'Confirm backup');
    await click(admin,'Review isolated restore');
    await seen(admin,'Recovery · Quarantine only');
    await click(admin,'Confirm isolated restore');
    await seen(admin,'Restore verified in quarantine. No live changes.');
    await click(admin,'Resolve case');
    await seen(admin,'REC-123456 · Ended');
    const reviewer=await open(b,'reviewer');
    await click(reviewer,'Incident reviews');
    await seen(reviewer,'REC-123456');
    await click(reviewer,'Record independent review');
    await seen(reviewer,'No pending reviews.');
    await click(owner,'Refresh support');
    await seen(owner,'independent review recorded');
    await fits(owner);
    assert(await reviewer.locator('#administration').isHidden());
    await click(admin,'Staff & security');
    await click(admin,'Manage PL-0002');
    await admin.selectOption('#permission','disabled');
    await click(admin,'Confirm change');
    await seen(admin,'Disabled');
    await click(reviewer,'Refresh');
    await seen(reviewer,'Platform verification required.');
    await click(admin,'Audit history');
    await seen(admin,'PL-0001 → PL-0002 · Revoke access');
    await seen(admin,'PL-0001 · Read subscription report');
    await fits(admin);
    assert.deepEqual(errors,[]);
  }finally{await b.close();lines.close();process.stdin.destroy();}
})().catch(e=>{console.error(e.name,e.stack.match(/\[eval\]:[0-9:]+/g));process.exitCode=1;});
"""


if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1])

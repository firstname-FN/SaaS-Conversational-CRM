"""Step U: disposable platform merchant. No provider endpoints or customer payment data."""
import asyncio
import json
import sys
import unittest
from uuid import uuid4
from unittest.mock import AsyncMock, patch

import asyncpg
import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import test_portal as portal
import sim_billing


class BillingTests(unittest.IsolatedAsyncioTestCase):
    proof = portal.PortalTests.proof
    login = portal.PortalTests.login
    call = portal.PortalTests.call
    directory = portal.PortalTests.directory
    preview = portal.PortalTests.preview
    commit = portal.PortalTests.commit
    accounts = portal.PortalTests.accounts

    async def asyncSetUp(self):
        await portal.PortalTests.asyncSetUp(self)
        await self.accounts()
        self.sim = self.app.app.state.simulator

    async def sub(self):
        return next(s for s in (await self.directory())['subscriptions'] if s['account']==self.maple)

    async def start(self, tax=0, fee=0):
        await self.commit(dict(kind='enroll',account=self.maple,tax_bps=tax,fee_bps=fee))
        self.assertEqual((await self.sub())['phase'],'trial')
        await self.commit(dict(kind='advance',account=self.maple))

    async def bill(self):
        self.invoice_id, _ = await self.commit(dict(kind='invoice',account=self.maple,cycle=(await self.sub())['cycle']))
        return await self.invoice()

    async def invoice(self):
        return next(i for i in (await self.directory())['invoices'] if i['id']==self.invoice_id)

    def instruction(self,event,amount=None):
        return dict(kind='simulate',account=self.maple,invoice=self.invoice_id,request=str(uuid4()),event=event,amount=amount)

    async def event(self,event,amount=None):
        return await self.commit(self.instruction(event,amount))

    async def report(self,status=200,**options):
        return await self.call(self.a,dict(command='report',view=self.state['view'],**options),status)

    async def test_reporting_empty_validation_authority(self):
        result = await self.report()
        self.assertEqual(result['directory'],[])
        for field in ('churn','margin','cost','conversion'):
            self.assertIsNone(result[field])
        for invalid in (dict(start='2026-01-01'),dict(start='2026-02-30',end='2026-03-01'),
                        dict(start='2026-02-02',end='2026-02-01'),dict(start='2026-01-01',end='2027-01-02'),
                        dict(account=self.indigo),dict(currency='USD')):
            await self.report(422,**invalid)
        await self.call(self.a,dict(command='report',view=str(uuid4())),401)
        await self.call(self.a,self.change)
        await self.login(self.b,await self.proof(self.staff))
        staff = await self.call(self.b)
        await self.call(self.b,dict(command='report',view=staff['view']),403)
        with self.assertRaises(asyncpg.InsufficientPrivilegeError):
            await self.sim.pool.fetchval('SELECT platform.report($1,$2)',b'x',uuid4())
        await self.db.execute('ALTER POLICY append_log ON platform.audit WITH CHECK (false)')
        try:
            await self.report(503)
        finally:
            await self.db.execute('ALTER POLICY append_log ON platform.audit WITH CHECK (true)')

    async def test_reporting_reconciliation(self):
        await self.start(1800,200)
        await self.commit(self.coupon)
        first = await self.bill()
        self.assertEqual((await self.report())['mrr'],0)
        await self.commit(dict(kind='advance',account=self.maple))
        await self.commit(dict(kind='meter',account=self.maple,request=str(uuid4()),category='Voice',units=100))
        second = await self.bill()
        await self.event('failure')
        await self.commit(dict(kind='advance',account=self.maple))
        self.assertEqual((await self.report())['totals']['overdue'],613600)
        await self.event('payment')
        await self.event('payout',600000)
        self.assertEqual((await self.report())['totals']['settled'],0)
        await self.event('payout')
        await self.commit(dict(kind='enroll',account=self.indigo,tax_bps=0,fee_bps=0))
        await self.commit({**self.coupon,'account':self.indigo})
        r = await self.report()
        self.assertEqual((r['active'],r['paidActive'],r['phases']['trial'],r['coupons']),(1,1,1,1))
        self.assertEqual((r['arr'],r['mrr'],r['conversion']),(6000000,500000,50))
        self.assertEqual((r['units'],r['cost'],r['contribution'],r['margin']),({'Voice':100},8000,499728,98.42))
        t = r['totals']
        self.assertEqual((t['fee'],t['discount'],t['paid'],t['net_revenue']),(1000000,500000,613600,507728))
        self.assertEqual(t['settled'],sum(x['settled'] for x in r['trend']))
        self.assertEqual(t['settled'],await self.db.fetchval("SELECT sum(amount) FROM platform.journal WHERE kind='payout'"))
        for forbidden in (self.maple,self.indigo,self.first,self.invoice_id,'recipient','owner_id','member','invitation','event_id'):
            self.assertNotIn(forbidden,json.dumps(r))
        one = await self.report(start=first['issued'],end=first['issued'])
        self.assertEqual((one['invoices'],one['totals']['paid'],one['totals']['discount']),(1,0,500000))
        self.assertIsNone(one['margin'])
        self.assertEqual(one['mrr'],r['mrr'])
        await self.event('refund',10000)
        await self.event('payout')
        adjusted = await self.report(start=second['issued'],end=second['issued'])
        self.assertEqual((adjusted['totals']['settled'],adjusted['totals']['refunded']),(591328,10000))
        await self.db.execute('UPDATE platform.meter SET rate_version=99')
        self.assertIsNone((await self.report())['cost'])

    async def test_reporting_annual_and_churn(self):
        await self.start()
        await self.bill()
        await self.event('payment')
        await self.commit(dict(kind='switch',account=self.maple,plan=self.plan_id,cadence='annual'))
        await self.commit(dict(kind='advance',account=self.maple))
        annual = await self.bill()
        await self.event('payment')
        result = await self.report()
        self.assertEqual((result['arr'],result['mrr'],result['conversion']),(5000000,416667,100))
        await self.commit(dict(kind='cancel',account=self.maple))
        await self.commit(dict(kind='reactivate',account=self.maple))
        r = await self.report(start=annual['issued'],end=annual['issued'])
        self.assertEqual((r['opening'],r['churned'],r['churn'],r['mrr']),(1,1,100,0))
        self.assertEqual((r['phases']['ready'],r['phases']['cancelled']),(1,0))
        self.assertEqual(sum(r['phases'].values()),len(r['directory']))

    async def test_trial_renewal_grace_recovery(self):
        await self.start(1800,200)
        i = await self.bill()
        self.assertEqual((i['fee'],i['tax'],i['due']),(500000,90000,590000))
        await self.event('failure')
        self.assertEqual((await self.sub())['phase'],'grace')
        await self.commit(dict(kind='advance',account=self.maple))
        self.assertEqual((await self.sub())['phase'],'suspended')
        self.assertEqual((await self.directory())['accounts'][1]['effective'],[])
        await self.event('payment')
        self.assertEqual((await self.invoice())['fees'],11800)
        self.assertEqual((await self.invoice())['net_revenue'],488200)
        self.assertEqual((await self.sub())['phase'],'current')
        self.assertIn('Inbox',(await self.directory())['accounts'][1]['effective'])
        await self.preview(self.instruction('payment'),409)
        await self.commit(dict(kind='advance',account=self.maple))
        self.assertEqual((await self.bill())['cycle'],2)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.provisioned'),1)

    async def test_coupon_terms(self):
        await self.start()
        await self.commit(self.coupon)
        i = await self.bill()
        self.assertEqual((i['total'],i['paid'],i['settled']),(0,0,0))
        self.assertEqual((await self.sub())['phase'],'current')
        await self.preview(self.instruction('payment'),409)
        await self.preview(self.instruction('failure'),409)
        await self.preview(self.instruction('refund',1),409)
        await self.commit(dict(kind='delete',account=self.maple,ref=i['coupon_ref']))
        self.assertEqual((await self.invoice())['discount'],500000)
        await self.commit(dict(kind='advance',account=self.maple))
        self.assertEqual((await self.bill())['due'],500000)
        await self.event('payment')
        await self.commit({**self.coupon,'percent':'12.5','duration':'recurring','cycles':2})
        for expected in (437500,437500,500000):
            await self.commit(dict(kind='advance',account=self.maple))
            self.assertEqual((await self.bill())['total'],expected)
            await self.event('payment')
        self.assertTrue(all(c['revoked'] for c in (await self.directory())['coupons']))

    async def test_usage_reversal_and_waiver(self):
        await self.start()
        await self.commit({**self.coupon,'duration':'ongoing'})
        usage = dict(kind='meter',account=self.maple,request=str(uuid4()),category='Voice',units=100)
        await self.commit(usage)
        await self.preview(usage,409)
        ref,_ = await self.commit({**usage,'request':str(uuid4()),'category':'AI'})
        await self.commit(dict(kind='reverse',request=str(uuid4()),account=self.maple,ref=ref))
        await self.preview(dict(kind='reverse',request=str(uuid4()),account=self.maple,ref=ref),409)
        self.assertEqual((await self.bill())['due'],20000)
        await self.event('payment')
        await self.commit(dict(kind='advance',account=self.maple))
        self.assertEqual((await self.bill())['total'],0)
        ref = (await self.invoice())['coupon_ref']
        await self.commit(dict(kind='revoke',account=self.maple,ref=ref))
        await self.commit(dict(kind='advance',account=self.maple))
        self.assertEqual((await self.bill())['total'],500000)

    async def test_financial_corrections(self):
        await self.start(0,200)
        await self.bill()
        credit = dict(kind='credit',request=str(uuid4()),account=self.maple,invoice=self.invoice_id,amount=100000)
        await self.commit(credit)
        await self.preview(credit,409)
        await self.event('payment')
        await self.event('payout',1234)
        self.assertEqual((await self.invoice())['settled'],0)
        self.assertFalse((await self.directory())['payments'][0]['matched'])
        await self.preview(self.instruction('refund',1),409)
        await self.event('payout')
        self.assertEqual((await self.invoice())['settled'],392000)
        await self.event('refund',10000)
        await self.event('dispute',30000)
        await self.preview(self.instruction('payout'),409)
        await self.event('release')
        await self.event('dispute',50000)
        await self.event('chargeback')
        await self.preview(self.instruction('refund',340001),409)
        await self.event('payout')
        i = await self.invoice()
        self.assertEqual((i['net'],i['lost'],i['settled'],i['unsettled']),(332000,50000,332000,0))
        self.assertTrue(all(e['amount']>0 and e['debit']!=e['credit'] for e in (await self.directory())['ledger']))

    async def test_concurrent_receipt_after_posting_rollback(self):
        await self.start(1800,200)
        await self.bill()
        instruction = self.instruction('payment')
        with patch.object(self.sim,'deliver',AsyncMock(side_effect=TimeoutError)):
            request,_ = await self.preview(instruction)
            await self.call(self.a,request,503)
        proof = await self.sim.issue(instruction['request'])
        await self.db.execute("ALTER POLICY append ON platform.journal WITH CHECK(kind<>'processor')")
        try:
            with self.assertRaises(asyncpg.InsufficientPrivilegeError):
                await self.sim.receive(proof)
        finally:
            await self.db.execute('ALTER POLICY append ON platform.journal WITH CHECK(true)')
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.receipt'),0)
        self.assertEqual((await self.invoice())['paid'],0)
        self.assertEqual((await self.report())['totals']['due'],590000)
        peer = await asyncpg.connect(host=sys.argv[1],user='of_sim_receipt',database='postgres',ssl=False)
        self.addAsyncCleanup(peer.close)
        await sim_billing.restricted(peer)
        second = sim_billing.Simulator(peer)
        second.public_key = self.sim.public_key
        results = await asyncio.gather(self.sim.receive(proof),second.receive(await self.sim.issue(instruction['request'])))
        self.assertCountEqual(results,['recorded','duplicate'])
        self.assertEqual(await self.sim.receive(proof),'duplicate')
        report = await self.report()
        self.assertEqual((report['totals']['paid'],report['totals']['fees'],report['paidActive']),(590000,11800,1))
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.provisioned'),1)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.receipt'),1)

    async def test_archive_and_coupon_wait_for_reconciliation(self):
        await self.start()
        coupon,_ = await self.commit({**self.coupon,'percent':'10'})
        await self.bill()
        await self.event('payment')
        await self.event('payout',1)
        remove = dict(kind='delete',account=self.maple,ref=coupon)
        await self.preview(remove,409)
        await self.commit(dict(kind='cancel',account=self.maple))
        archive = dict(kind='lifecycle',account=self.maple,status='archived')
        await self.preview(archive,409)
        await self.event('payout')
        await self.commit(remove)
        await self.event('dispute',1000)
        await self.preview(archive,409)
        await self.event('chargeback')
        await self.preview(archive,409)
        await self.event('payout')
        await self.commit(archive)
        report = await self.report()
        self.assertEqual((report['totals']['settled'],report['totals']['discount'],report['arr']),(449000,50000,0))
        self.assertEqual(report['directory'][0]['status'],'archived')

    async def test_signed_retry_and_scope(self):
        await self.start()
        await self.bill()
        instruction = self.instruction('payment')
        await self.preview({**instruction,'account':self.indigo},409)
        with patch.object(self.sim,'deliver',AsyncMock(side_effect=TimeoutError)):
            confirm,_ = await self.preview(instruction)
            await self.call(self.a,confirm,503)
        self.assertEqual((await self.invoice())['paid'],0)
        proof = await self.sim.issue(instruction['request'])
        altered = jwt.encode({'facts':{}},Ed25519PrivateKey.generate(),algorithm='EdDSA')
        self.assertEqual(await self.sim.receive(altered),'rejected')
        facts = json.loads(await self.sim.pool.fetchval('SELECT platform.simulation_payload($1)',instruction['request']))
        for key,value in [('currency','USD'),('merchant','other'),('amount',1),('account',self.indigo)]:
            status = await self.sim.pool.fetchval('SELECT platform.accept_simulation($1,$2)',uuid4(),json.dumps({**facts,key:value}))
            self.assertEqual(status,'rejected')
        await self.commit(dict(kind='redeliver',account=self.maple,request=instruction['request']))
        self.assertEqual(await self.sim.receive(proof),'duplicate')
        self.assertEqual((await self.invoice())['paid'],500000)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM platform.receipt'),1)

    async def test_hold_dispute_and_pending_delete(self):
        await self.start()
        ref,_ = await self.commit({**self.coupon,'percent':'20'})
        await self.bill()
        remove = dict(kind='delete',account=self.maple,ref=ref)
        with patch.object(self.sim,'deliver',AsyncMock(side_effect=TimeoutError)):
            request,_ = await self.preview(self.instruction('payment'))
            await self.call(self.a,request,503)
        await self.preview(remove,409)
        await self.preview(dict(kind='advance',account=self.maple),409)
        await self.sim.deliver(request['change']['request'])
        await self.event('dispute',1)
        await self.preview(remove,409)
        await self.event('release')
        await self.db.execute('''INSERT INTO platform.support_link(account,tenant,recipient,owner_subject,reviewer,hold)
            VALUES ($1,$2,$3,$4,$5,true)''',self.maple,uuid4(),self.first,uuid4(),self.staff)
        await self.preview(remove,409)
        await self.db.execute('UPDATE platform.support_link SET hold=false')
        await self.commit(remove)
        self.assertEqual((await self.invoice())['discount'],100000)

    async def test_fixed_waiver_versions_and_annual_downgrade(self):
        await self.start()
        ref,_ = await self.commit({**self.coupon,'duration':'recurring','cycles':2})
        first = await self.bill()
        self.assertEqual((first['total'],first['coupon_cycle']),(0,1))
        await self.commit(dict(kind='advance',account=self.maple))
        second = await self.bill()
        self.assertEqual((second['total'],second['coupon_cycle']),(0,2))
        self.assertEqual(first['coupon_version'],second['coupon_version'])
        await self.commit(dict(kind='delete',account=self.maple,ref=ref))
        await self.commit(dict(kind='switch',account=self.maple,plan=self.plan_id,cadence='annual'))
        await self.commit(dict(kind='advance',account=self.maple))
        annual = await self.bill()
        self.assertEqual(annual['total'],5000000)
        await self.event('payment')
        await self.commit(dict(kind='switch',account=self.maple,plan=self.plan_id,cadence='monthly'))
        await self.commit(dict(kind='advance',account=self.maple))
        monthly = await self.bill()
        self.assertEqual((monthly['fee'],monthly['issued']),(500000,annual['renewal']))

    async def test_all_units_and_quote_invalidation(self):
        await self.start(1800,200)
        for category in ('AI','Messaging','Voice','Storage','API'):
            await self.commit(dict(kind='meter',account=self.maple,category=category,units=1,request=str(uuid4())))
        ref,quote = await self.commit({**self.coupon,'percent':'10.000100','duration':'ongoing'})
        self.assertEqual((quote['usage_fee'],quote['discount']),(354,50001))
        confirm,_ = await self.preview(dict(kind='invoice',account=self.maple,cycle=1))
        await self.commit({**self.coupon,'kind':'amend','ref':ref})
        await self.call(self.a,confirm,409)
        invoice=await self.bill()
        self.assertEqual((invoice['usage_fee'],invoice['tax'],invoice['total']),(354,64,418))
        await self.commit(dict(kind='credit',account=self.maple,invoice=self.invoice_id,request=str(uuid4()),amount=418))
        self.assertEqual((await self.sub())['phase'],'current')
        self.assertEqual((await self.invoice())['paid'],0)
        self.assertEqual((await self.directory())['payments'],[])

    async def test_plan_change_cancel(self):
        await self.start()
        await self.bill()
        await self.event('payment')
        new,_ = await self.commit({**self.plan,'annual':3000000})
        await self.commit(dict(kind='switch',account=self.maple,plan=new,cadence='annual'))
        self.assertEqual((await self.invoice())['fee'],500000)
        await self.commit(dict(kind='advance',account=self.maple))
        i = await self.bill()
        self.assertEqual((i['fee'],i['cadence']),(3000000,'annual'))
        await self.event('payment')
        await self.commit({**self.coupon,'duration':'ongoing'})
        await self.commit(dict(kind='cancel',account=self.maple))
        self.assertTrue((await self.directory())['coupons'][0]['revoked'])
        await self.commit(dict(kind='reactivate',account=self.maple))
        self.assertEqual((await self.bill())['total'],3000000)

    async def test_provision_and_race(self):
        new,_ = await self.commit({**self.plan,'trial':0})
        self.maple,_ = await self.commit({**self.create,'kind':'provision','name':'Harbor Studio','plan':new,'tax_bps':0,'fee_bps':0})
        self.assertIsNone((await self.sub())['provisioned'])
        confirm,_ = await self.preview(dict(kind='invoice',account=self.maple,cycle=1))
        results=await asyncio.gather(*(self.a.post('/api/platform',json=confirm) for _ in range(2)))
        self.assertEqual(sorted(r.status_code for r in results),[200,409])
        self.invoice_id=(await self.directory())['invoices'][0]['id']
        await self.event('payment')
        self.assertEqual((await self.sub())['provisioned'],'paid')
        await self.preview(dict(kind='invoice',account=self.maple,cycle=1),409)
        for role in ('of_platform_api','of_platform_auth','of_api'):
            self.assertFalse(await self.db.fetchval("SELECT has_function_privilege($1::name,'platform.accept_simulation(uuid,jsonb)','EXECUTE')",role))
        with self.assertRaises(asyncpg.InsufficientPrivilegeError):
            await self.sim.pool.execute('DELETE FROM platform.journal')

    async def test_browser_reporting(self):
        if len(sys.argv) != 3:
            self.skipTest('Use run_local.py with --browser')
        await self.start(1800,200)
        for cycle in range(5):
            if cycle:
                await self.commit(dict(kind='advance',account=self.maple))
            if cycle==0:
                await self.commit({**self.coupon,'percent':'50'})
            await self.commit(dict(kind='meter',account=self.maple,request=str(uuid4()),category='Voice',units=100*(cycle+1)))
            await self.bill()
            await self.event('payment')
            await self.event('payout')
        await self.commit(dict(kind='enroll',account=self.indigo,tax_bps=0,fee_bps=0))
        await self.commit({**self.coupon,'account':self.indigo,'duration':'ongoing','percent':'20'})
        plan,_ = await self.commit({**self.plan,'name':'Starter','monthly':150000,'trial':0})
        for name,cycles in [('Willow Works',3),('Fern Labs',2),('Harbor Design',1)]:
            self.maple,_ = await self.commit({**self.create,'kind':'provision','name':name,'plan':plan,'tax_bps':0,'fee_bps':100})
            for index in range(cycles):
                if index:
                    await self.commit(dict(kind='advance',account=self.maple))
                await self.bill()
                if name!='Harbor Design':
                    await self.event('payment')
            if name=='Fern Labs':
                await self.commit(dict(kind='cancel',account=self.maple))
            if name=='Harbor Design':
                await self.commit(dict(kind='advance',account=self.maple))
        await portal.PortalTests.run_browser(self,portal.BROWSER_SETUP+REPORT_BROWSER+portal.BROWSER_END)
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM platform.audit WHERE event='report' AND outcome='allowed'"),3)


REPORT_BROWSER = r"""
    await click('Analytics');
    await seen('Subscription overview');
    await seen('₹6,500.00');
    await seen('₹78,000.00');
    await seen('1 paid / 2 starts');
    await fits();
    await p.getByText('Monthly data table').click();
    assert.equal(await p.locator('table[aria-label="Invoice cohorts"] tbody tr').count(),6);
    await p.getByText('Monthly data table').click();
    await click('Financials');
    await seen('₹1,500.00');
    await seen('1500 · ₹3,000.00');
    await seen('₹1,200.00');
    await seen('₹29,488.20');
    await seen('96.29%');
    await fits();
    await click('Subscribers');
    await seen('5 of 5 subscribers');
    await choose('Current plan','Starter · v1');
    await seen('3 of 5 subscribers');
    await choose('Current plan','');
    await choose('Subscription state','current');
    await seen('2 of 5 subscribers');
    await fill('Workspace','Maple');
    await seen('1 of 5 subscribers');
    await p.getByText('Maple Studio',{exact:true}).click();
    assert.equal(await p.locator('table[aria-label="Workspace invoices"] tbody tr').count(),5);
    assert(!(await p.locator('#panel').innerText()).includes('BO-0001'));
    await p.setViewportSize({width:320,height:820});
    await fits();
    await click('Overview');
    await fits();
    await p.setViewportSize({width:1366,height:900});
    await fill('From','2020-01-01');
    await click('Apply dates');
    await seen('Select 1–366 days in order.');
    await fill('Through','2020-01-31');
    await click('Apply dates');
    await seen('No invoices issued in this period.');
    await seen('₹6,500.00');
    await click('Reset dates');
    await seen('Monthly data table');
    await p.emulateMedia({colorScheme:'dark'});
    await p.setViewportSize({width:768,height:920});
    await fits();
    await p.evaluate(()=>window.dispatchEvent(new Event('offline')));
    await seen('Offline. Access locked.');
    assert(!(await p.locator('body').innerText()).includes('₹6,500.00'));
"""


if __name__ == '__main__':
    unittest.main(argv=sys.argv[:1])

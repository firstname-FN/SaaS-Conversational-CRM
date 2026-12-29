"""Step AA scoped work queues on the activated CRM; never use a shared database."""
import asyncio
from datetime import date, timedelta
import sys
import unittest
from uuid import uuid4

import test_activation as fixture


class DeskTests(unittest.IsolatedAsyncioTestCase):
    # Reuse the signed activation clients, not the unrelated Step Z test cases.
    activation_profile=True
    fixture_seats=4
    for method in ('proof login call directory preview commit map_plan business auth act claim enter activate '
                   'capture invite second_business invoice event locked').split():
        locals()[method]=getattr(fixture.ActivationTests,method)

    async def asyncSetUp(self):
        await fixture.ActivationTests.asyncSetUp(self)
        self.view=await self.activate()
        self.today=date.fromisoformat(self.view['desk']['today'])
        self.settings=dict(op='configure',config=0,lanes=['Incoming','Proposal','Decision','Review'],
                           fields={'Budget':'number','Visit':'date'},pin='enquiries')

    async def queue(self,client=None,status=200,**fields):
        res=await (client or self.client).post('/api/desk/queue',json=fields)
        self.assertEqual(res.status_code,status)
        return res.json()

    async def write_desk(self,client=None,status=204,**fields):
        res=await (client or self.client).post('/api/desk/change',json={'config':0,**fields})
        self.assertEqual(res.status_code,status)

    async def schedule(self,ref='A'):
        self.assertEqual(await self.capture(ref),200)
        item=(await self.queue())['rows'][0]
        self.key={k:item[k] for k in ('id','version','revision')}
        self.schedule_action=dict(op='schedule',task='Call',due=str(self.today-timedelta(days=1)),urgent=True,**self.key)
        await self.write_desk(**self.schedule_action)

    async def test_actions(self):
        await self.schedule()
        self.assertEqual((await self.queue())['counts'],{'overdue':1})
        await self.write_desk(status=409,**self.schedule_action)
        self.key['version']=1
        await self.write_desk(op='move',lane=2,**self.key)
        self.key['version']=2
        await self.write_desk(op='complete',**self.key)
        self.assertEqual((await self.queue())['total'],0)
        row=(await self.queue(bucket='done',lane=2,high=True))['rows'][0]
        self.assertEqual([e['action'] for e in row['history']],['complete','move','schedule'])
        await self.write_desk(status=409,op='complete',**self.key)


    async def join(self,role='sales_agent'):
        member=str(uuid4())
        self.assertEqual(await self.invite(member,role),204)
        data=await self.act('team',client=self.other,claims={'sub':member})
        result=await self.other.post('/api/invitations/accept',json=dict(op='join',invitation=data['invitation']),
            headers=await self.auth('join',sub=member))
        self.assertEqual(result.status_code,204)
        view=(await self.other.get('/api/workspace')).json()
        self.other.headers['X-Omni-Context']=view['view_id']
        return member

    async def test_ab_subscription_to_sale(self):
        """One mapped trial, two principals and one enquiry through renewal and cure."""
        self.assertEqual(self.view['service_phase'], 'trial')
        agent = await self.join()
        owner = (await self.client.get('/api/workspace')).json()
        self.assertEqual(owner['controls']['occupied'], 2)
        member, = owner['desk']['members']
        self.assertEqual(member['id'], agent)
        await self.write_desk(op='access', member=agent, epoch=member['epoch'], disabled=['move'])
        await self.locked(self.other)
        employee = await self.enter(self.other, sub=agent)
        self.assertNotIn('move', employee['desk']['rights'])
        self.assertEqual(await self.capture('SALE'), 200)
        self.assertEqual((await self.queue(self.other))['total'], 0)
        item, = (await self.queue())['rows']
        key = dict(id=item['id'])
        deal = '/api/deals/change'
        assign = dict(key, revision=1, action='assign', agent=agent)
        self.assertEqual((await self.client.post(deal, json=assign)).status_code, 204)
        row, = (await self.queue(self.other))['rows']
        self.assertEqual(row['id'], key['id'])
        work = dict(key, revision=2, config=1, version=0)
        await self.write_desk(self.other, 409, op='move', lane=1, **work)
        await self.write_desk(self.other, op='schedule', task='Prepare quote', due=str(self.today),
                              urgent=True, **work)
        self.assertEqual((await self.queue(bucket='today', person=agent, high=True))['total'], 1)
        await self.write_desk(self.other, op='complete', **dict(work, version=1))

        async def advance(previous):
            response = await self.other.post('/api/enquiries/advance', json=dict(key, previous=previous))
            self.assertEqual(response.status_code, 204)

        await advance('new')
        for revision, action in enumerate(('open', 'proposal', 'won'), 3):
            change = dict(key, revision=revision, action=action)
            if action == 'open':
                change['amount_minor'] = 15000
            self.assertEqual((await self.other.post(deal, json=change)).status_code, 204)
        await advance('qualified')
        report = (await self.client.get('/api/workspace')).json()
        self.assertEqual(report['analytics']['won_value'], '15000')
        self.assertEqual(report['pipeline'], {'closed': 1})
        result = await self.queue(bucket='done')
        self.assertEqual(result['team'], [dict(assigned=agent, mine=False, pending=0, late=0,
                                               completed=1, won=1)])
        owner_row, = result['rows']
        self.assertEqual(owner_row['id'], key['id'])
        self.assertFalse(owner_row['mine'])
        self.assertEqual([entry['action'] for entry in owner_row['history']], ['complete', 'schedule'])
        employee_result = await self.queue(self.other, bucket='done')
        self.assertIsNone(employee_result['team'])
        self.assertEqual(employee_result['rows'], [dict(owner_row, mine=True)])
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM platform.journal WHERE kind='payment'"), 0)

        await self.invoice(1)
        await self.locked(self.other)
        await self.event('payment')
        self.assertEqual((await self.enter())['service_phase'], 'current')
        await self.invoice(2)
        await self.event('failure')
        self.assertEqual((await self.enter())['service_phase'], 'grace')
        self.assertEqual(await self.capture('BLOCKED'), 403)
        self.assertEqual(await self.queue(bucket='done'), result)
        await self.commit(dict(kind='advance', account=self.account))
        await self.queue(status=401)
        await self.event('payment')
        await self.locked()
        restored = await self.enter(self.other, sub=agent)
        self.assertEqual(restored['service_phase'], 'current')
        self.assertNotIn('move', restored['desk']['rights'])
        self.assertEqual(await self.queue(self.other, bucket='done'), employee_result)

    async def test_member(self):
        person=await self.join()
        await self.schedule()
        self.assertEqual((await self.queue(self.other))['total'],0)
        res=await self.client.post('/api/deals/change',json=dict(id=self.key['id'],action='assign',agent=person,revision=1))
        self.assertEqual(res.status_code,204)
        owned=await self.queue(self.other)
        self.assertEqual(owned['total'],1)
        self.assertIsNone(owned['team'])
        await self.write_desk(self.other,409,**self.settings)
        member=(await self.enter())['desk']['members'][0]
        await self.write_desk(op='access',member=person,epoch=member['epoch'],disabled=['complete'])
        await self.locked(self.other)
        view=await self.enter(self.other,sub=person)
        self.assertNotIn('complete',view['desk']['rights'])
        await self.write_desk(self.other,409,config=1,op='complete',id=self.key['id'],revision=2,version=1)

    async def test_removal(self):
        person=await self.join()
        await self.schedule()
        move=dict(id=self.key['id'],action='assign',agent=person,revision=1)
        self.assertEqual((await self.client.post('/api/deals/change',json=move)).status_code,204)
        row=(await self.queue(self.other))['rows'][0]
        self.assertTrue(row['valid'])
        self.assertEqual(await self.invite(person,action='remove'),204)
        await self.write_desk(self.other,401,op='complete',id=row['id'],version=row['version'],revision=row['revision'])
        orphan=(await self.queue())['rows'][0]
        self.assertFalse(orphan['valid'])
        self.assertEqual(orphan['history'],row['history'])
        replacement=await self.join()
        self.assertEqual((await self.client.post('/api/deals/change',json=dict(move,agent=replacement,revision=2))).status_code,204)
        self.assertEqual((await self.queue(self.other))['rows'][0]['history'],row['history'])

    async def test_admin_capture(self):
        admin=await self.join('admin')
        self.other.cookies.clear()
        agent=await self.join()
        member=next(m for m in (await self.enter())['desk']['members'] if m['id']==admin)
        await self.write_desk(op='access',member=admin,epoch=member['epoch'],disabled=['assign'])
        await self.enter(self.other,sub=admin)
        capture=dict(reference='A',label='Test',interest='Demo',operation=str(uuid4()),priority='normal')
        self.assertEqual((await self.other.post('/api/enquiries',json=dict(capture,assigned=agent))).status_code,409)
        self.assertEqual((await self.other.post('/api/enquiries',json=capture)).status_code,200)
        self.assertTrue((await self.queue(self.other))['rows'][0]['mine'])

    async def test_fields(self):
        await self.write_desk(**self.settings)
        await self.write_desk(status=409,**self.settings)
        self.assertEqual((await self.enter())['desk']['pin'],'enquiries')
        self.assertEqual(await self.capture('A'),200)
        for value,status in [('bad',409),('12.50',204)]:
            r=await self.client.post('/api/contacts/edit',json=dict(reference='A',revision=1,label='Name',fields={'budget':value}))
            self.assertEqual(r.status_code,status)
        await self.write_desk(status=422,**dict(self.settings,lanes=['One','ONE','Two']))

    async def test_views(self):
        v=dict(name='Due now',bucket='today',high=True,lane=None)
        await self.write_desk(op='views',previous=[],views=[v])
        await self.write_desk(status=409,op='views',previous=[],views=[])
        self.assertEqual((await self.enter())['desk']['views'],[v])
        await self.join('admin')
        self.assertEqual((await self.other.get('/api/workspace')).json()['desk']['views'],[])
        await self.write_desk(op='views',previous=[v],views=[])

    async def test_scope(self):
        await self.schedule()
        await self.second_business()
        self.assertEqual((await self.queue(self.other))['total'],0)
        await self.write_desk(self.other,409,**self.schedule_action)
        await self.commit(dict(kind='lifecycle',account=self.account,status='suspended'))
        await self.queue(status=401)
        self.assertEqual((await self.queue(self.other))['total'],0)

    async def test_mask(self):
        await self.join('readonly')
        await self.queue(self.other,403)
        await self.write_desk(self.other,409,**self.settings)
        self.assertNotIn('desk',(await self.other.get('/api/workspace')).json())

    async def test_redaction(self):
        await self.schedule()
        res=await self.client.post('/api/contacts/privacy',json=dict(reference='A',action='restrict',revision=1))
        self.assertEqual(res.status_code,204)
        self.assertEqual((await self.queue(bucket='all'))['total'],0)
        await self.write_desk(status=409,**dict(self.schedule_action,version=1))


    async def test_supervisor(self):
        supervisor=await self.join('supervisor')
        self.other.cookies.clear()
        agent=await self.join()
        self.other.cookies.clear()
        outside=await self.join()
        await self.schedule()
        link=dict(viewer=supervisor,agent=agent,enabled=True)
        self.assertEqual((await self.client.post('/api/team/scope',json=link)).status_code,204)
        await self.enter(self.other,sub=supervisor)
        self.assertEqual((await self.queue(self.other))['total'],0)
        assign=dict(action='assign',id=self.key['id'],agent=agent,revision=1)
        self.assertEqual((await self.client.post('/api/deals/change',json=assign)).status_code,204)
        data=await self.queue(self.other)
        self.assertEqual(data['team'],[dict(assigned=agent,mine=False,pending=1,late=1,completed=0,won=0)])
        await self.write_desk(self.other,**dict(self.schedule_action,revision=2,version=1,due=str(self.today)))
        move=dict(assign,agent=outside,revision=2)
        self.assertEqual((await self.other.post('/api/deals/change',json=move)).status_code,409)
        self.assertEqual((await self.client.post('/api/team/scope',json=dict(link,agent=outside))).status_code,204)
        member=next(m for m in (await self.enter())['desk']['members'] if m['id']==supervisor)
        await self.write_desk(op='access',member=supervisor,epoch=member['epoch'],disabled=['assign'])
        await self.enter(self.other,sub=supervisor)
        self.assertEqual((await self.other.post('/api/deals/change',json=move)).status_code,409)
        await self.write_desk(op='access',config=1,member=supervisor,epoch=member['epoch'],disabled=[])
        await self.enter(self.other,sub=supervisor)
        self.assertEqual((await self.other.post('/api/deals/change',json=move)).status_code,204)
        self.assertEqual((await self.client.post('/api/team/scope',json=dict(link,agent=outside,enabled=False))).status_code,204)
        self.assertEqual((await self.queue(self.other))['total'],0)
        await self.write_desk(self.other,409,**dict(self.schedule_action,config=2,revision=3,version=2))

    async def test_policy(self):
        await self.schedule()
        await self.commit(dict(kind='flag',scope='account',ref=self.account,feature='Reports',block=True))
        await self.enter()
        self.assertIsNone((await self.queue())['team'])
        await self.invoice(1)
        await self.event('payment')
        await self.invoice(2)
        await self.event('failure')
        self.assertEqual((await self.enter())['service_phase'],'grace')
        self.assertEqual((await self.queue())['total'],1)
        await self.write_desk(status=403,**self.settings)
        await self.write_desk(status=403,**dict(self.schedule_action,version=1))

    async def test_concurrent(self):
        await self.schedule()
        async def save(**data):
            return (await self.client.post('/api/desk/change',json=data)).status_code
        results=await asyncio.gather(*(save(**dict(self.schedule_action,config=0,version=1,task=t)) for t in ['Call','Review']))
        self.assertEqual(sorted(results),[204,409])
        self.assertEqual(len((await self.queue())['rows'][0]['history']),2)
        results=await asyncio.gather(save(**self.settings),save(**dict(self.settings,pin='team')))
        self.assertEqual(sorted(results),[204,409])

    async def test_boundaries(self):
        await self.schedule()
        await self.write_desk(status=409,**dict(self.schedule_action,version=1,due=str(self.today+timedelta(days=731))))
        await self.write_desk(status=422,**dict(self.schedule_action,version=1,urgent=1))
        await self.write_desk(status=409,op='views',previous=[],views=[dict(name='Unknown',lane=5)])
        await self.write_desk(status=422,**dict(self.settings,tenant=str(uuid4())))
        await self.queue(status=422,offset=-1)
        await self.write_desk(**dict(self.schedule_action,version=1,due=str(self.today)))
        self.assertEqual((await self.queue(bucket='today'))['total'],1)
        self.assertFalse(await self.db.fetchval("SELECT has_table_privilege('of_api','private.desk_action','SELECT')"))
        self.assertFalse(await self.db.fetchval("SELECT has_function_privilege('of_identity','crm.desk_change(jsonb)','EXECUTE')"))


if __name__=='__main__':
    unittest.main(argv=sys.argv[:1])

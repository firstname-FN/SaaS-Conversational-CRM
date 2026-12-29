"""Local queue contract. Seed through scoped APIs, consume as a restricted peer."""
import asyncio
import json
import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import asyncpg
import test_access as fixture

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'services/workers'))
import local as worker

operate = runpy.run_path(str(ROOT / 'ops/console.py'))['operate']


class EventTests(unittest.IsolatedAsyncioTestCase):
    exchange = fixture.AccessTests.exchange
    read = fixture.AccessTests.read
    intent = fixture.AccessTests.intent
    member = fixture.AccessTests.member

    async def asyncSetUp(self):
        await fixture.AccessTests.asyncSetUp(self)
        self.socket = Path(sys.argv[1])
        self.peer = await self.connection()
        self.addAsyncCleanup(self.suspend, self.tenant)

    async def connection(self):
        peer = await worker.connect(self.socket)
        self.addAsyncCleanup(peer.close)
        return peer

    async def suspend(self, tenant):
        await self.db.execute('UPDATE private.tenants SET suspended=true WHERE id=$1', tenant)

    async def capture(self, client=None, **values):
        response = await (client or self.owner_client).post('/api/enquiries', json=self.intent(**values))
        self.assertEqual(response.status_code, 200)
        return response.json()

    async def claim(self, lane='outbox.v1', peer=None):
        claim = await (peer or self.peer).fetchrow('SELECT * FROM crm.claim_work()')
        self.assertIsNotNone(claim)
        self.assertEqual(claim['queue_name'], lane)
        self.assertIsNotNone(claim['fence'])
        return claim

    async def due(self, claim):
        # Advance only this disposable row's deadline for a lease or scheduled retry.
        await self.db.execute("""UPDATE private.work SET due=clock_timestamp()-interval '1 second',
            revision=revision+1 WHERE ticket=$1""", claim['job'])

    async def facts(self):
        return await self.db.fetchval('SELECT count(*) FROM private.stage_facts WHERE tenant=$1',self.tenant)

    async def test_transaction_and_duplicate_receipt(self):
        # Abort the business transaction, including the event trigger and queue audit.
        async with self.db.transaction():
            await self.db.execute("SELECT set_config('omni.session',encode(verifier,'hex'),true) FROM private.sessions WHERE tenant=$1",self.tenant)
            with self.assertRaisesRegex(RuntimeError,'fixture abort'):
                async with self.db.transaction():
                    self.assertIsNotNone(await self.db.fetchval("SELECT crm.capture($1,'TEMP','Trial','Test','normal',NULL)",uuid4()))
                    self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.work WHERE tenant=$1',self.tenant),1)
                    self.assertIsNone(await worker.once(self.peer))
                    raise RuntimeError('fixture abort')
        for table in ('work','work_log','enquiries','contacts'):
            self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.'+table+' WHERE tenant=$1',self.tenant),0)
        body = self.intent()
        first, second = await asyncio.gather(*(self.owner_client.post('/api/enquiries',json=body) for _ in range(2)))
        self.assertEqual((first.status_code,second.status_code),(200,200))
        self.assertEqual(first.json(),second.json())
        claim = await self.claim()
        self.assertEqual(await worker.transition(self.peer,claim,'ack'),'invalid')
        self.assertEqual(await worker.transition(self.peer,claim,'receive'),'received')
        self.assertEqual(await worker.transition(self.peer,claim,'receive'),'duplicate')
        self.assertEqual(await worker.transition(self.peer,claim,'ack'),'done')
        self.assertEqual(await worker.transition(self.peer,claim,'ack'),'stale')
        inbox = await self.claim('inbox.v1')
        self.assertEqual(await worker.project(self.peer,inbox),'done')
        self.assertEqual(await worker.project(self.peer,inbox),'stale')
        self.assertEqual(await self.facts(),1)
        self.assertIsNone(await worker.once(self.peer))

    async def test_interrupted_claim_and_ack(self):
        await self.capture()
        first = await self.claim()
        self.peer.terminate()
        self.peer = await self.connection()
        self.assertIsNone(await worker.once(self.peer))
        await self.due(first)
        second = await self.claim()
        self.assertEqual(first['job'],second['job'])
        self.assertNotEqual(first['fence'],second['fence'])
        self.assertEqual(await worker.forward(self.peer,first),'stale')
        self.assertEqual(await worker.transition(self.peer,second,'receive'),'received')
        self.peer.terminate()
        self.peer = await self.connection()
        await self.due(second)
        self.assertEqual(await worker.consume(self.peer,8,0),{'maintenance':1,'done':1})
        self.assertEqual(await self.facts(),1)
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM private.work WHERE tenant=$1 AND state='done'",self.tenant),2)

    async def test_parallel_fair_claim_and_fences(self):
        another = uuid4()
        self.addAsyncCleanup(self.suspend,another)
        self.assertEqual(await self.exchange(self.other,self.owner,'provision',another),204)
        await self.read(self.other)
        await self.capture()
        await self.capture()
        await self.capture(self.other)
        second = await self.connection()
        a,b = await asyncio.gather(self.claim(),self.claim(peer=second))
        self.assertNotEqual(a['job'],b['job'])
        self.assertEqual(await self.db.fetchval('SELECT count(DISTINCT tenant) FROM private.work WHERE ticket=ANY($1::uuid[])',
                                                [a['job'],b['job']]),2)
        self.assertEqual(await worker.forward(self.peer,dict(job=a['job'],fence=b['fence'])),'stale')
        self.assertEqual(await asyncio.gather(worker.forward(self.peer,a),worker.forward(second,b)),['done','done'])
        await asyncio.gather(worker.consume(self.peer,12,0),worker.consume(second,12,0))
        self.assertEqual(await self.facts(),2)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.stage_facts WHERE tenant=$1',another),1)

    async def test_out_of_order_progress(self):
        item = await self.capture()
        for previous in ('new','qualified'):
            result = await self.owner_client.post('/api/enquiries/advance',json=dict(item,previous=previous))
            self.assertEqual(result.status_code,204)
        claims = [await self.claim() for _ in range(3)]
        for claim in reversed(claims):
            self.assertEqual(await worker.forward(self.peer,claim),'done')
            self.assertEqual(await worker.once(self.peer),'done')
            self.assertEqual(await self.db.fetchval('SELECT max(rank) FROM private.stage_facts WHERE tenant=$1',self.tenant),3)
        self.assertEqual(await self.facts(),3)

    async def test_backoff_expiry_and_dead_letter(self):
        await self.capture()
        with patch.object(worker,'HANDLERS',{'outbox.v1':unittest.mock.AsyncMock(side_effect=asyncpg.SerializationError())}):
            self.assertEqual(await worker.once(self.peer),'retry')
        row = await self.db.fetchrow("SELECT ticket AS job,due>clock_timestamp() AS delayed FROM private.work WHERE tenant=$1",self.tenant)
        self.assertTrue(row['delayed'])
        self.assertIsNone(await worker.once(self.peer))
        await self.due(row)
        second = await self.claim()
        self.assertEqual(await worker.transition(self.peer,second,'retry',60),'retry')
        self.assertTrue(await self.db.fetchval("SELECT due>clock_timestamp()+interval '55 seconds' FROM private.work WHERE ticket=$1",second['job']))
        await self.due(second)
        self.assertEqual(await worker.transition(self.peer,await self.claim(),'retry'),'dead')
        await self.capture()
        self.assertEqual(await worker.transition(self.peer,await self.claim(),'retry',100000),'cancelled')
        await self.capture()
        for _ in range(3):
            lost = await self.claim()
            await self.due(lost)
        self.assertEqual(await worker.once(self.peer),'maintenance')
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM private.work WHERE tenant=$1 AND state='dead'",self.tenant),2)
        self.assertIsNone(await worker.once(self.peer))
        self.assertEqual(await self.facts(),0)

    async def test_authority_change_after_lease(self):
        agent = await self.member('sales_agent', self.other)
        item = await self.capture(assigned=str(agent))
        self.assertEqual(await worker.once(self.peer),'done')
        inbox = await self.claim('inbox.v1')
        move = dict(item,revision=1,action='assign',agent=str(await self.member('sales_agent')))
        self.assertEqual((await self.owner_client.post('/api/deals/change',json=move)).status_code,204)
        self.assertEqual(await worker.project(self.peer,inbox),'stale')
        await self.capture()
        claim = await self.claim()
        body = dict(reference='TEST-1',action='restrict',revision=1)
        self.assertEqual((await self.owner_client.post('/api/contacts/privacy',json=body)).status_code,204)
        self.assertEqual(await worker.forward(self.peer,claim),'stale')
        item=await self.capture(reference='AGENT',assigned=str(agent))
        self.assertEqual(await worker.once(self.peer),'done')
        self.assertEqual((await self.other.post('/api/enquiries/advance',json=dict(item,previous='new'))).status_code,204)
        self.assertEqual(await worker.once(self.peer),'done')
        claim=await self.claim()
        await self.db.execute('UPDATE private.members SET active=false WHERE tenant=$1 AND subject=$2',self.tenant,agent)
        self.assertEqual(await worker.forward(self.peer,claim),'cancelled')
        self.assertEqual(await self.facts(),1)
        await self.capture(reference='PAUSED')
        claim=await self.claim()
        await self.suspend(self.tenant)
        self.assertEqual(await worker.forward(self.peer,claim),'stale')
        self.assertIsNone(await worker.once(self.peer))

    async def test_uncommitted_projection_disconnect(self):
        await self.capture()
        self.assertEqual(await worker.once(self.peer),'done')
        inbox = await self.claim('inbox.v1')
        await self.peer.execute('BEGIN')
        self.assertEqual(await self.peer.fetchval("SELECT crm.run_work($1,$2,'project')",
                                                  inbox['job'],inbox['fence']),'done')
        self.assertEqual(await self.facts(),0)
        self.peer.terminate()
        self.peer = await self.connection()
        await self.due(inbox)
        self.assertEqual(await self.facts(),0)
        self.assertEqual(await worker.consume(self.peer,4,0),{'done':1})
        self.assertEqual(await self.facts(),1)

    async def test_withdrawal_and_expiry(self):
        await self.capture()
        claim = await self.claim()
        response = await self.owner_client.post('/api/contacts/privacy',json=dict(reference='TEST-1',revision=1,action='withdraw'))
        self.assertEqual(response.status_code,204)
        self.assertEqual(await worker.forward(self.peer,claim),'stale')
        await self.capture()
        self.assertIsNone(await worker.once(self.peer))
        await self.capture(reference='TIME')
        await self.db.execute("UPDATE private.work SET deadline=now(),revision=revision+1 WHERE tenant=$1 AND state='pending'",self.tenant)
        self.assertEqual(await worker.once(self.peer),'maintenance')
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM private.work WHERE tenant=$1 AND state='cancelled'",self.tenant),3)
        self.assertEqual(await self.facts(),0)

    async def test_queue_incident_triage(self):
        await self.db.execute('CREATE ROLE triage LOGIN; GRANT of_operator TO triage')

        async def signals():
            try:
                await self.db.execute('SET SESSION AUTHORIZATION triage')
                report = await operate(self.db,self.tenant,'queues')
                return report['signals']
            finally:
                await self.db.execute('RESET SESSION AUTHORIZATION')

        await self.capture()
        self.assertEqual(await signals(),[])
        await self.db.execute("""UPDATE private.work SET created=now()-interval '31 seconds',revision=revision+1
                                WHERE tenant=$1""",self.tenant)
        self.assertEqual(await signals(),['age-review'])
        lost = await self.claim()
        await self.due(lost)
        await self.db.execute("""UPDATE private.work SET created=now()-interval '301 seconds',revision=revision+1
                                WHERE tenant=$1""",self.tenant)
        self.assertEqual(await signals(),['age-review','backlog-escalate','lease-overdue'])
        self.assertEqual(await self.facts(),0)
        self.assertEqual(await worker.consume(self.peer,5,0),{'done':2})
        self.assertEqual(await self.facts(),1)
        self.assertEqual(await signals(),[])
        await self.suspend(self.tenant)
        self.assertEqual(await signals(),['workspace-suspended'])

    async def test_review_and_replay(self):
        await self.capture()
        claim=await self.claim()
        self.assertEqual(await worker.transition(self.peer,claim,'reject'),'dead')
        await self.db.execute('CREATE ROLE queue_a LOGIN; CREATE ROLE queue_b LOGIN; GRANT of_operator TO queue_a,queue_b')
        async def review(action, revision, t=None):
            return await operate(self.db,t or self.tenant,action,ticket=claim['job'],revision=revision)
        try:
            await self.db.execute('SET SESSION AUTHORIZATION queue_a')
            report = await operate(self.db,self.tenant,'queues')
            self.assertEqual(report['signals'],['dead-letter'])
            dead = report['dead'][0]
            self.assertEqual(dead['ticket'],str(claim['job']))
            self.assertNotIn('actor',dead)
            with self.assertRaises(ValueError):
                await review('request-replay',dead['revision'],uuid4())
            req = await review('request-replay',dead['revision'])
            with self.assertRaises(ValueError):
                await review('approve-replay',req['revision'])
            await self.db.execute('RESET SESSION AUTHORIZATION; SET SESSION AUTHORIZATION queue_b')
            with self.assertRaises(ValueError):
                await review('approve-replay',dead['revision'])
            await self.db.execute('RESET SESSION AUTHORIZATION; REVOKE of_operator FROM queue_a; SET SESSION AUTHORIZATION queue_b')
            with self.assertRaises(ValueError):
                await review('approve-replay',req['revision'])
            await self.db.execute('RESET SESSION AUTHORIZATION; GRANT of_operator TO queue_a')
            await self.db.execute('UPDATE private.work SET review_until=now(),revision=revision+1 WHERE ticket=$1',claim['job'])
            await self.db.execute('SET SESSION AUTHORIZATION queue_b')
            with self.assertRaises(ValueError):
                await review('approve-replay',req['revision']+1)
            req = await review('request-replay',req['revision']+1)
            await self.db.execute('RESET SESSION AUTHORIZATION; SET SESSION AUTHORIZATION queue_a')
            await review('approve-replay',req['revision'])
            with self.assertRaises(ValueError):
                await review('approve-replay',req['revision'])
        finally:
            await self.db.execute('RESET SESSION AUTHORIZATION')
        self.assertEqual(await worker.consume(self.peer,10,0),{'done':2})
        self.assertEqual(await self.facts(),1)
        history=await self.db.fetch('SELECT principal FROM private.work_log WHERE ticket=$1 ORDER BY revision',claim['job'])
        self.assertEqual([r['principal'] for r in history][5:7],['queue_b','queue_a'])

    async def test_last_replay_cannot_reset_attempts_again(self):
        await self.capture()
        claim = await self.claim()
        self.assertEqual(await worker.transition(self.peer,claim,'reject'),'dead')
        await self.db.execute('CREATE ROLE replay_a LOGIN; CREATE ROLE replay_b LOGIN; GRANT of_operator TO replay_a,replay_b')
        async def act(role, action, revision):
            try:
                await self.db.execute('SET SESSION AUTHORIZATION '+role)
                return await operate(self.db,self.tenant,action,ticket=claim['job'],revision=revision)
            finally:
                await self.db.execute('RESET SESSION AUTHORIZATION')
        await act('replay_a','request-replay',3)
        await act('replay_b','approve-replay',4)
        again = await self.claim()
        self.assertEqual(again['job'],claim['job'])
        self.assertEqual(await worker.transition(self.peer,again,'reject'),'dead')
        with self.assertRaises(ValueError):
            await act('replay_a','request-replay',7)
        self.assertIsNone(await worker.once(self.peer))

    async def test_worker_separation_and_cli(self):
        with self.assertRaises(PermissionError):
            await worker.verify(self.db)
        with patch.object(worker,'HANDLERS',{}), self.assertRaises(RuntimeError):
            await worker.verify(self.peer)
        for query in ('SELECT * FROM private.work','SELECT crm.console_state()', 'SELECT crm.work_report(NULL,NULL)'):
            with self.assertRaises(asyncpg.InsufficientPrivilegeError):
                await self.peer.fetch(query)
        for role in ('of_api','of_identity','of_operator'):
            try:
                await self.db.execute('SET ROLE '+role)
                with self.assertRaises(asyncpg.InsufficientPrivilegeError):
                    await self.db.fetch('SELECT * FROM crm.claim_work()')
            finally:
                await self.db.execute('RESET ROLE')
        await self.capture()
        proc=await asyncio.create_subprocess_exec(sys.executable,'-B',str(ROOT/'services/workers/local.py'),str(self.socket),
                                                   '--limit','5',stdout=asyncio.subprocess.PIPE)
        out,_=await asyncio.wait_for(proc.communicate(),10)
        self.assertEqual(proc.returncode,0)
        self.assertEqual(json.loads(out),{'done':2})
        self.assertEqual(await self.facts(),1)


if __name__=='__main__':
    unittest.main(argv=[sys.argv[0]],verbosity=2)

"""Opt-in local ASGI measurements; use run_local.py with a fresh disposable cluster."""
import asyncio
from collections import Counter, defaultdict
from contextlib import asynccontextmanager
from contextvars import ContextVar
from datetime import datetime
import json
import resource
from math import ceil
from pathlib import Path
import sys
from time import monotonic
import unittest
from uuid import UUID, uuid4

import httpx
import test_access as fixture

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'services/workers'))
import local as worker


def percentiles(samples):
    ordered = sorted(samples)
    return [round(ordered[ceil(len(samples)*q/100)-1]*1000, 2) for q in (50,95,99)]


def report(**values):
    print(json.dumps(values, sort_keys=True), file=sys.stderr, flush=True)


# Label concurrent samples without retaining queries, arguments or session data.
route_name = ContextVar('route_name', default='setup')


class CountedConnection:
    def __init__(self, db):
        self.db = db
        self.calls = 0

    def __getattr__(self, name):
        if name in ('execute', 'fetch', 'fetchval', 'fetchrow', 'fetchmany'):
            self.calls += 1
        return getattr(self.db, name)


class Readiness(unittest.IsolatedAsyncioTestCase):
    exchange = fixture.AccessTests.exchange
    read = fixture.AccessTests.read
    intent = fixture.AccessTests.intent

    async def asyncSetUp(self):
        await fixture.AccessTests.asyncSetUp(self)
        self.scale = sys.argv[2] == '--scale'
        self.contacts, self.seed = (500,1000) if self.scale else (100,500)
        self.tenants = (self.tenant, uuid4())
        self.assertEqual(await self.exchange(self.other, self.owner, 'provision', self.tenants[1]),204)
        await self.read(self.other)
        self.clients = [self.owner_client, self.other]
        for i, tenant in enumerate(self.tenants):
            await self.db.executemany('INSERT INTO private.members(tenant,subject,capability) VALUES($1,$2,$3)',
                [(tenant,uuid4(),role) for role in ('admin','sales_agent','supervisor','readonly','content_manager')])
            if self.scale:
                # Larger disposable team fixture only. Keep the actual cap enforced.
                await self.db.execute("UPDATE private.tenants SET plan='team',contact_limit=$2 WHERE id=$1",
                                      tenant,self.contacts)
            async with self.db.transaction():
                await self.db.execute("SELECT set_config('omni.session',encode(verifier,'hex'),true) FROM private.sessions WHERE tenant=$1",tenant)
                count = await self.db.fetchval("""SELECT count(crm.capture(gen_random_uuid(),
                    'P'||$1::text||'-'||(n%$2::int),'Synthetic contact','Item '||n,'normal',NULL))
                    FROM generate_series(1,$3::int) n""", str(i),self.contacts,self.seed)
                self.assertEqual(count,self.seed)
            self.assertEqual(await self.db.fetchval('SELECT contact_count FROM private.tenants WHERE id=$1',tenant),self.contacts)
        for _ in range(4 if self.scale else 1):
            for tenant in self.tenants:
                client = await self.enterAsyncContext(httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),
                    base_url=self.origin,headers={'Origin':self.origin,'X-Omni-Request':'1','Content-Type':'application/json'}))
                self.clients.append(client)
                self.assertEqual(await self.exchange(client,self.owner,'session',tenant),204)
                await self.read(client)
        await self.db.execute('ANALYZE private.enquiries; ANALYZE private.contacts; ANALYZE private.work')
        self.receipts = set()
        self.snapshots = []
        self.waits = []
        self.holds = defaultdict(list)
        self.calls = defaultdict(list)
        pool = self.app.app.state.runtime

        @asynccontextmanager
        async def timed(**kwargs):
            start = monotonic()
            async with pool.acquire(**kwargs) as connection:
                acquired = monotonic()
                self.waits.append(acquired-start)
                counted = CountedConnection(connection)
                try:
                    yield counted
                finally:
                    route = route_name.get()
                    self.holds[route].append(monotonic()-acquired)
                    self.calls[route].append(counted.calls)
        self.app.app.state.runtime = type('Measured', (), {'acquire':staticmethod(timed)})()
        self.pool = pool

    async def request(self, n, sessions=4):
        # Each 50 offers covers all four routes on both tenants at 80:20.
        if self.scale:
            # Balanced across paired sessions; every tier covers both tenants.
            index = (n + n//10) % sessions
            i = index % 2
        else:
            i = int(n//10 % 5 == 4)
            index = 2*(n%2)+i
        client = self.clients[index]
        route = {9:'capture', 8:'workspace'}.get(n%10, 'search' if n%2 else 'list')
        token = route_name.set(route)
        start = monotonic()
        try:
            if route == 'capture':
                r = await client.post('/api/enquiries',json=self.intent(reference=f'P{i}-1'))
            elif route == 'workspace':
                r = await client.get('/api/workspace')
            else:
                r = await client.post('/api/enquiries/page',json={'term':'Item 49' if n%2 else ''})
            elapsed = monotonic()-start
        finally:
            route_name.reset(token)
        if r.status_code == 200 and route == 'workspace':
            view = r.json()
            self.assertTrue(view['view_id'] == client.headers['X-Omni-Context'])
            self.assertEqual(view['analytics']['contacts'], self.contacts)
            # Intake is bounded by transaction time; pipeline is not. A newer
            # capture can already be visible under READ COMMITTED.
            self.snapshots.append((self.tenants[i], datetime.fromisoformat(view['as_of']),
                                   view['pipeline']['new'], sum(row['total'] for row in view['intake'])))
        if r.status_code == 200 and route == 'capture':
            key = self.tenants[i], UUID(r.json()['id'])
            self.assertTrue(key not in self.receipts)
            self.receipts.add(key)
        if r.status_code == 200 and route in ('list','search'):
            entries = r.json()['entries']
            self.assertEqual(len(entries),10)
            self.assertTrue(all(e['reference'].startswith(f'P{i}-') for e in entries))
        return route,r.status_code,elapsed

    async def drain(self):
        peers = [await worker.connect(Path(sys.argv[1])) for _ in range(2)]
        for peer in peers:
            self.addAsyncCleanup(peer.close)
        pending = await self.db.fetchval("SELECT count(*) FROM private.work WHERE state='pending'")
        self.assertEqual(pending,2*self.seed)
        start = monotonic()
        async with asyncio.timeout(300):
            results = await asyncio.gather(*(worker.consume(peer,2*pending,0) for peer in peers))
        duration = monotonic()-start
        self.assertEqual(sum((Counter(r) for r in results),Counter()),{'done':2*pending})
        for t in self.tenants:
            self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.stage_facts WHERE tenant=$1',t),self.seed)
        ages = await self.db.fetch('''SELECT extract(epoch FROM f.recorded-w.created)::float8
            FROM private.stage_facts f JOIN private.work w USING(tenant,source) WHERE lane='outbox.v1' ''')
        age = percentiles([a[0] for a in ages])
        report(backlog=pending,seconds=round(duration,3),facts_per_s=round(pending/duration,1),age_ms=age)
        self.assertLessEqual(age[1],30000)
        return peers

    async def reconcile(self):
        # Check exact identities, not just the size of an aggregate. Never print them.
        records = await self.db.fetch("""SELECT tenant,id,created_at FROM private.enquiries
            WHERE tenant=ANY($1::uuid[]) AND interest='First enquiry'""", self.tenants)
        self.assertTrue({(r['tenant'],r['id']) for r in records} == self.receipts)
        for tenant, as_of, total, intake in self.snapshots:
            newer = sum(r['tenant']==tenant and r['created_at']>as_of for r in records)
            self.assertGreaterEqual(intake,self.seed)
            self.assertLessEqual(0,total-intake)
            self.assertLessEqual(total-intake,newer)
        for tenant, client in zip(self.tenants,self.clients[:2]):
            expected = self.seed + sum(t==tenant for t,_ in self.receipts)
            view = await self.read(client)
            self.assertEqual(view['pipeline'], {'new':expected})
            self.assertEqual(sum(row['total'] for row in view['intake']),expected)
        report(committed=len(records), live_window_differences=sum(t!=i for _,_,t,i in self.snapshots))

    async def recover(self, peers, expected):
        # After HTTP timing, lose an acknowledgement after durable receipt. Do not
        # edit deadlines: the remaining peer must wait out the actual lease.
        first, survivor = peers
        claim = await first.fetchrow('SELECT * FROM crm.claim_work()')
        self.assertEqual(claim['queue_name'], 'outbox.v1')
        self.assertEqual(await worker.transition(first,claim,'receive'), 'received')
        start = monotonic()
        first.terminate()
        async with asyncio.timeout(60):
            # The worker limit includes idle polls. Drain ready work first, then
            # let the database clock determine when the abandoned lease is due.
            result = await worker.consume(survivor, 2*expected, 0)
            self.assertEqual(result, {'done': 2*expected-1})
            delay = await self.db.fetchval("""SELECT extract(epoch FROM due-clock_timestamp())::float8
                FROM private.work WHERE ticket=$1 AND state='leased'""", claim['job'])
            self.assertGreater(delay,0)
            await asyncio.sleep(delay)
            self.assertEqual(await worker.once(survivor),'maintenance')
        elapsed = monotonic()-start
        self.assertEqual(await worker.transition(survivor,claim,'ack'), 'stale')
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM private.work WHERE state<>'done'"),0)
        facts = await self.db.fetch('SELECT tenant,entity FROM private.stage_facts WHERE entity=ANY($1::uuid[])',
                                    [entity for _,entity in self.receipts])
        self.assertEqual(len(facts),expected)
        self.assertTrue({tuple(f) for f in facts} == self.receipts)
        self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.stage_facts'),2*self.seed+expected)
        report(reconciled=len(facts), stale_ack_rejected=True, recovery_s=round(elapsed,3))

    def reset_samples(self):
        self.waits.clear()
        self.calls.clear()
        self.holds.clear()

    def sample_process(self, offers):
        # Linux disposable runner: the Python process includes clients and API,
        # but not the PostgreSQL cluster. No forced collections between windows.
        fields = Path('/proc/self/status').read_text().splitlines()
        rss = next(int(line.split()[1]) for line in fields if line.startswith('VmRSS:'))
        report(offers=offers, rss_kib=rss, peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               tasks=len(asyncio.all_tasks()), pool=self.pool.get_size(), idle=self.pool.get_idle_size())
        self.assertEqual(self.pool.get_idle_size(),self.pool.get_size())

    async def paced(self, warm, measured):
        # Bound retained Task objects rather than keeping their contexts for
        # the entire run. Only the small route/status/duration tuples survive.
        start = monotonic()
        tasks, rows, lag = [], [], []
        refreshes = 0
        for n in range(-warm, measured):
            if n == 0:
                self.assertTrue(all(code==200 for _,code,_ in await asyncio.gather(*tasks)))
                tasks.clear()
                self.reset_samples()
                self.sample_process(0)
            await asyncio.sleep(max(0,start+(n+warm)/2-monotonic()))
            if n>0 and n%400==0:
                rows.extend(await asyncio.gather(*tasks))
                tasks.clear()
                self.sample_process(n)
                refreshes += 1
                for j,client in enumerate(self.clients):
                    self.assertEqual(await self.exchange(client,self.owner,'session',self.tenants[j%2]),204)
                    await self.read(client)
            if n>=0:
                lag.append(monotonic()-start-(n+warm)/2)
            tasks.append(asyncio.create_task(self.request(n)))
        rows.extend(await asyncio.gather(*tasks))
        self.assertEqual(len(rows),measured)
        report(elapsed_s=round(monotonic()-start-warm/2,2),refresh_rounds=refreshes,lag_ms=percentiles(lag))
        self.assertLess(max(lag),0.5)
        self.sample_process(measured)
        return rows

    async def burst(self, offers, sessions):
        self.reset_samples()
        rows = await asyncio.gather(*(self.request(n,sessions) for n in range(offers)))
        self.assertEqual(self.pool.get_idle_size(),self.pool.get_size())
        report(offers=offers,sessions=sessions,burst_status=dict(Counter(code for _,code,_ in rows)),
               pool_ms=percentiles(self.waits),idle_after_burst=self.pool.get_idle_size(),
               burst_ms=percentiles([t for _,_,t in rows]))
        self.assertTrue(all(code==200 for _,code,_ in rows))
        if self.scale:
            start = monotonic()
            async with asyncio.timeout(60):
                for client in self.clients[:2]:
                    await self.read(client)
            report(recheck_ms=round((monotonic()-start)*1000,2))
        return rows

    async def test_readiness(self):
        warm, measured = {'--probe':(0,20),'--pilot':(20,100),'--soak':(120,1200),'--scale':(0,20)}[sys.argv[2]]
        peers = await self.drain()
        burst = []
        tiers = [(10,2),(20,4),(50,10)] if self.scale else [(50,4)]
        for offers, sessions in tiers:
            burst.extend(await self.burst(offers,sessions))
        if warm:
            rows = await self.paced(warm, measured)
        else:
            self.reset_samples()
            rows = [await self.request(n) for n in range(measured)]
        report(mode=sys.argv[2],pool_ms=percentiles(self.waits),status=dict(Counter(c for _,c,_ in rows)))
        for name in ('list','search','workspace','capture'):
            times = [t for route,_,t in rows if route==name]
            report(route=name,count=len(times),ms=percentiles(times),
                   hold_ms=percentiles(self.holds[name]),db_calls=sorted(set(self.calls[name])))
            self.assertLessEqual(percentiles(times)[1],600 if name=='capture' else 300)
        self.assertLess(sum(code!=200 for _,code,_ in rows)/measured,0.01)
        self.assertEqual(self.pool.get_idle_size(),self.pool.get_size())
        # Reconcile queued intent before the optional post-timing interruption.
        expected = sum(route=='capture' and code==200 for route,code,_ in burst+rows) + warm//10
        self.assertEqual(len(self.receipts),expected)
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM private.work WHERE state='pending'"),expected)
        await self.reconcile()
        if sys.argv[2] != '--probe':
            await self.recover(peers, expected)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]],verbosity=2)

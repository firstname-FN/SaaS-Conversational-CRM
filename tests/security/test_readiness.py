"""Opt-in local ASGI measurements; use run_local.py with a fresh disposable cluster."""
import asyncio
from collections import Counter
from contextlib import asynccontextmanager
import json
from math import ceil
from pathlib import Path
import sys
from time import monotonic
import unittest
from uuid import uuid4

import httpx
import test_access as fixture

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'services/workers'))
import local as worker


def percentiles(samples):
    ordered = sorted(samples)
    return [round(ordered[ceil(len(samples)*q/100)-1]*1000, 2) for q in (50,95,99)]


def report(**values):
    print(json.dumps(values, sort_keys=True), file=sys.stderr, flush=True)


class Readiness(unittest.IsolatedAsyncioTestCase):
    exchange = fixture.AccessTests.exchange
    read = fixture.AccessTests.read
    intent = fixture.AccessTests.intent

    async def asyncSetUp(self):
        await fixture.AccessTests.asyncSetUp(self)
        self.tenants = (self.tenant, uuid4())
        self.assertEqual(await self.exchange(self.other, self.owner, 'provision', self.tenants[1]),204)
        await self.read(self.other)
        self.clients = [self.owner_client, self.other]
        for i, tenant in enumerate(self.tenants):
            await self.db.executemany('INSERT INTO private.members(tenant,subject,capability) VALUES($1,$2,$3)',
                [(tenant,uuid4(),role) for role in ('admin','sales_agent','supervisor','readonly','content_manager')])
            async with self.db.transaction():
                await self.db.execute("SELECT set_config('omni.session',encode(verifier,'hex'),true) FROM private.sessions WHERE tenant=$1",tenant)
                count = await self.db.fetchval("""SELECT count(crm.capture(gen_random_uuid(),
                    'P'||$1::text||'-'||(n%100),'Synthetic contact','Item '||n,'normal',NULL))
                    FROM generate_series(1,500) n""", str(i))
                self.assertEqual(count,500)
            self.assertEqual(await self.db.fetchval('SELECT contact_count FROM private.tenants WHERE id=$1',tenant),100)
            client = await self.enterAsyncContext(httpx.AsyncClient(transport=httpx.ASGITransport(app=self.app),
                base_url=self.origin,headers={'Origin':self.origin,'X-Omni-Request':'1','Content-Type':'application/json'}))
            self.clients.append(client)
            self.assertEqual(await self.exchange(client,self.owner,'session',tenant),204)
            await self.read(client)
        await self.db.execute('ANALYZE private.enquiries; ANALYZE private.contacts; ANALYZE private.work')
        self.waits = []
        pool = self.app.app.state.runtime

        @asynccontextmanager
        async def timed(**kwargs):
            start = monotonic()
            async with pool.acquire(**kwargs) as connection:
                self.waits.append(monotonic()-start)
                yield connection
        self.app.app.state.runtime = type('Measured', (), {'acquire':staticmethod(timed)})()
        self.pool = pool

    async def request(self, n):
        # Each 50 offers includes all three routes on both tenants at 80:20.
        i = int(n//10 % 5 == 4)
        client = self.clients[2*(n%2)+i]
        start = monotonic()
        if n%10 == 9:
            route = 'capture'
            r = await client.post('/api/enquiries',json=self.intent(reference=f'P{i}-1'))
        elif n%10 == 8:
            route = 'workspace'
            r = await client.get('/api/workspace')
        else:
            route = 'search' if n%2 else 'list'
            r = await client.post('/api/enquiries/page',json={'term':'Item 49' if n%2 else ''})
        elapsed = monotonic()-start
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
        self.assertEqual(pending,1000)
        start = monotonic()
        async with asyncio.timeout(300):
            results = await asyncio.gather(*(worker.consume(peer,2000,0) for peer in peers))
        duration = monotonic()-start
        self.assertEqual(sum((Counter(r) for r in results),Counter()),{'done':2000})
        for t in self.tenants:
            self.assertEqual(await self.db.fetchval('SELECT count(*) FROM private.stage_facts WHERE tenant=$1',t),500)
        ages = await self.db.fetch('''SELECT extract(epoch FROM f.recorded-w.created)::float8
            FROM private.stage_facts f JOIN private.work w USING(tenant,source) WHERE lane='outbox.v1' ''')
        age = percentiles([a[0] for a in ages])
        report(backlog=pending,seconds=round(duration,3),facts_per_s=round(pending/duration,1),age_ms=age)
        self.assertLessEqual(age[1],30000)

    async def test_readiness(self):
        warm, measured = {'--probe':(0,20),'--pilot':(20,100),'--soak':(120,1200)}[sys.argv[2]]
        await self.drain()
        # A separate burst forces checkout contention without changing pool size.
        burst = await asyncio.gather(*(self.request(n) for n in range(50)))
        report(burst_status=dict(Counter(code for _,code,_ in burst)),pool_ms=percentiles(self.waits),
               burst_ms=percentiles([t for _,_,t in burst]))
        self.assertTrue(all(code==200 for _,code,_ in burst))
        if warm:
            start = monotonic()
            tasks = []
            refreshes = 0
            lag = []
            for n in range(-warm,measured):
                if n == 0:
                    self.assertTrue(all(code==200 for _,code,_ in await asyncio.gather(*tasks)))
                    tasks.clear()
                    self.waits.clear()
                await asyncio.sleep(max(0,start+(n+warm)/2-monotonic()))
                if n>0 and n%400==0:
                    await asyncio.gather(*tasks)
                    refreshes += 1
                    for j,client in enumerate(self.clients):
                        self.assertEqual(await self.exchange(client,self.owner,'session',self.tenants[j%2]),204)
                        await self.read(client)
                if n>=0:
                    lag.append(monotonic()-start-(n+warm)/2)
                tasks.append(asyncio.create_task(self.request(n)))
            rows = await asyncio.gather(*tasks)
            report(elapsed_s=round(monotonic()-start-warm/2,2),refresh_rounds=refreshes,lag_ms=percentiles(lag))
            self.assertLess(max(lag),0.5)
        else:
            self.waits.clear()
            rows = [await self.request(n) for n in range(measured)]
        report(mode=sys.argv[2],pool_ms=percentiles(self.waits),status=dict(Counter(c for _,c,_ in rows)))
        for name in ('list','search','workspace','capture'):
            times = [t for route,_,t in rows if route==name]
            report(route=name,count=len(times),ms=percentiles(times))
            self.assertLessEqual(percentiles(times)[1],600 if name=='capture' else 300)
        self.assertLess(sum(code!=200 for _,code,_ in rows)/measured,0.01)
        self.assertEqual(self.pool.get_idle_size(),self.pool.get_size())
        # The load phase deliberately leaves its new captures queued. Reconcile
        # durable intent against successes before the harness destroys the cluster.
        expected = sum(route=='capture' and code==200 for route,code,_ in burst+rows) + warm//10
        self.assertEqual(await self.db.fetchval("SELECT count(*) FROM private.work WHERE state='pending'"),expected)


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]],verbosity=2)

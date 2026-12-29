"""Step V. Current subscriptions and issue-date cohorts; no access to CRM entities."""
from collections import Counter
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, model_validator


class Report(BaseModel):
    model_config = ConfigDict(extra='forbid')
    command: Literal['report']
    view: UUID
    start: str | None = None
    end: str | None = None

    @model_validator(mode='after')
    def window(self):
        if self.start is None and self.end is None:
            return self
        if not self.start or not self.end:
            raise ValueError('Both dates required')
        first, last = date.fromisoformat(self.start), date.fromisoformat(self.end)
        if (first.isoformat()!=self.start or last.isoformat()!=self.end or not 0 <= (last-first).days <= 365):
            raise ValueError('Use up to 366 consecutive days')
        return self


# Illustrative variable cost per unit, paise. Unknown rate versions suppress estimates.
COSTS = {('AI',1):1, ('Voice',1):80, ('Messaging',1):20, ('Storage',1):40, ('API',1):Decimal('0.4')}
AMOUNTS = ('fee','usage','discount','tax','total','credited','due','paid','refunded','lost','fees',
           'net_revenue','held','unsettled','settled','overdue')


def rounded(value):
    return int(Decimal(value).quantize(Decimal('1'), rounding=ROUND_HALF_UP))


def percent(n, d):
    return rounded(Decimal(n)*10000/d)/100 if d>0 else None


def summarize(source, query):
    rows = source['rows']
    last = query.end or max((r['today'] for r in rows), default=source['generated'][:10])
    year, month = divmod(int(last[:4])*12 + int(last[5:7])-6, 12)
    first = query.start or f'{year:04}-{month+1:02}-01'
    trend = {}
    year, month = int(first[:4]), int(first[5:7])
    while (key:=f'{year:04}-{month:02}') <= last[:7]:
        trend[key] = dict(month=key, invoices=0, billed=0, paid=0, settled=0)
        year, month = (year+1,1) if month==12 else (year,month+1)
    totals = dict.fromkeys(AMOUNTS,0)
    phases = dict.fromkeys(('trial','current','ready','open','grace','suspended','cancelled'),0)
    plans = {}
    directory = []
    units, charges = Counter(), Counter()
    cost = Decimal(0)
    known = True
    trials = converted = opening = churned = tickets = coupons = invoices = paid_active = 0
    for r in rows:
        phase = r['phase']
        phases[phase] += 1
        tickets += r['tickets']
        coupons += r['coupon']
        events = r['events']
        if events[0][1]=='trial' and first <= events[0][0] <= last:
            trials += 1
            converted += any(paid and day<=last for day,_,paid in events)
        prior = [state for day,state,_ in events if day<first]
        if prior and prior[-1]=='current':
            opening += 1
            churned += any(state=='cancelled' and first<=day<=last for day,state,_ in events)
        plan = f"{r['plan']} · v{r['version']}"
        mix = plans.setdefault(plan,dict(plan=plan,count=0,active=0,arr=0))
        mix['count'] += 1
        arr = 0
        if phase=='current' and r['status']=='active':
            current = r['invoices'][-1]
            arr = (current['fee']-current['discount'])*(12 if r['cadence']=='monthly' else 1)
            paid_active += current['paid']>0
            mix['active'] += 1
            mix['arr'] += arr
        detail = []
        for item in r['invoices']:
            if not first <= item['issued'] <= last:
                continue
            invoices += 1
            item['overdue'] = item['due'] if phase=='suspended' and item['cycle']==r['cycle'] else 0
            for name in AMOUNTS:
                totals[name] += item[name]
            bucket = trend[item['issued'][:7]]
            bucket['invoices'] += 1
            bucket['billed'] += item['total']
            bucket['paid'] += item['paid']
            bucket['settled'] += item['settled']
            known &= sum(m[3] for m in item['meters'])==item['usage']
            for category,version,count,amount in item['meters']:
                units[category] += count
                charges[category] += amount
                rate = COSTS.get((category,version))
                if rate is None:
                    known = False
                else:
                    cost += rate*count
            detail.append({k:item[k] for k in ('issued','cycle','discount','total','paid','due','settled')})
        directory.append(dict(name=r['name'],plan=plan,phase=phase,status=r['status'],today=r['today'],
                              cadence=r['cadence'],arr=arr,invoices=detail))
    arr = sum(row['arr'] for row in plans.values())
    estimate = rounded(cost) if known and invoices else None
    contribution = totals['net_revenue']-estimate if estimate is not None else None
    return dict(start=first,end=last,generated=source['generated'],currency='INR',phases=phases,
                plans=sorted(plans.values(),key=lambda r:(-r['count'],r['plan'])),directory=directory,
                active=sum(row['active'] for row in plans.values()),paidActive=paid_active,coupons=coupons,
                tickets=tickets,arr=arr,mrr=rounded(Decimal(arr)/12),trials=trials,converted=converted,
                conversion=percent(converted,trials),opening=opening,churned=churned,churn=percent(churned,opening),
                invoices=invoices,totals=totals,trend=list(trend.values()),units=units,charges=charges,
                cost=estimate,contribution=contribution,
                margin=percent(contribution,totals['net_revenue']) if contribution is not None else None)

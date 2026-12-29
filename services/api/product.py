"""Local CRM actions. No platform credentials, delivery or payment endpoints."""
import json
from typing import Annotated, Literal
from uuid import UUID

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator

Code = Annotated[str, Field(pattern=r'^[A-Z0-9][A-Z0-9_-]{0,31}$')]
Label = Annotated[str, Field(min_length=1, max_length=80, pattern=r'^[^\p{C}]+$')]
Key = Annotated[str, Field(pattern=r'^[A-Za-z][A-Za-z0-9_]{0,23}$')]
Value = Annotated[str, Field(min_length=1, max_length=100, pattern=r'^[^\p{C}]+$')]
Revision = Annotated[int, Field(strict=True, ge=1, lt=2147483647)]
MANAGERS = ('workspace_owner', 'admin')
PIPELINE = (*MANAGERS, 'sales_agent', 'supervisor')


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


class Search(Input):
    term: str = Field(default='', max_length=80, pattern=r'^[^\p{C}]*$')
    after: Code | None = None


class Contact(Input):
    reference: Code


class Edit(Contact):
    revision: Revision
    label: Label
    fields: dict[Key, Value] = Field(max_length=5)

    @model_validator(mode='after')
    def unique_names(self):
        if len({k.lower() for k in self.fields}) != len(self.fields):
            raise ValueError('Duplicate field names')
        return self


class Privacy(Contact):
    revision: Revision
    action: Literal['grant','withdraw','restrict','erase']
    evidence: UUID | None = None

    @model_validator(mode='after')
    def check_proof(self):
        if (self.action == 'grant') != (self.evidence is not None) or (self.evidence and not self.evidence.int):
            raise ValueError('Grant requires an evidence reference')
        return self


class Imported(Contact):
    label: Label


class Batch(Input):
    rows: list[Imported] = Field(min_length=1, max_length=10)


class Selection(Input):
    references: list[Code] = Field(min_length=1, max_length=10)


class Decision(Input):
    ticket: UUID
    action: Literal['cancel','collect']


class Link(Input):
    viewer: UUID
    agent: UUID
    enabled: bool = Field(strict=True)


class Opportunity(Input):
    id: UUID


class Transition(Opportunity):
    revision: Revision
    action: Literal['assign','open','proposal','won','lost']
    agent: UUID | None = None
    amount_minor: int | None = Field(default=None, strict=True, ge=1, le=100_000_000_000)

    @model_validator(mode='after')
    def check_fields(self):
        if ((self.action == 'assign') != (self.agent is not None)
                or (self.action == 'open') != (self.amount_minor is not None)):
            raise ValueError('Unexpected transition parameters')
        return self


class Brand(Input):
    revision: Revision
    agency: str = Field(pattern=r'^([A-Za-z0-9][A-Za-z0-9 -]{0,47})?$')
    units: list[Annotated[str, Field(pattern=r'^[a-z0-9][a-z0-9-]{0,30}[a-z0-9]$')]] = Field(max_length=8)
    slug: str = Field(pattern=r'^([a-z0-9][a-z0-9-]{0,30}[a-z0-9])?$')


class ClientRequest(Input):
    kind: Literal['key','hook']
    label: str = Field(pattern=r'^[A-Za-z0-9][A-Za-z0-9 -]{0,35}$')
    scope: Literal['pipeline:read','totals:read','enquiry.created','deal.won']
    target: Literal['none','local-receipt','local-rejection']
    days: int = Field(strict=True)

    @model_validator(mode='after')
    def validate_client(self):
        key = self.kind == 'key'
        if self.days not in (1, 7, 30) or key != self.scope.endswith(':read') or key != (self.target == 'none'):
            raise ValueError('Invalid local grant')
        return self


class ClientVersion(Opportunity):
    revision: Revision


class ClientDecision(ClientVersion):
    action: Literal['pause','test','revoke']
    probe: Literal['totals:read','pipeline:read'] | None = None


class Empty(Input):
    pass


async def require(db, roles=MANAGERS, *, write=False):
    actor = await db.fetchrow('SELECT capability,fresh FROM crm.principal()')
    if not actor or actor['capability'] not in roles or (write and not actor['fresh']):
        raise HTTPException(403)


def checked(result):
    if not result:
        raise HTTPException(409)
    return result


def install(api, transaction):
    @api.post('/api/contacts/page')
    async def contacts(request: Request, page: Search):
        async with transaction(request, read_only=True) as db:
            await require(db)
            rows = await db.fetch('SELECT * FROM crm.contacts($1,$2) ORDER BY reference', page.term, page.after or '')
            return {'entries':[dict(r) for r in rows[:10]], 'next':rows[9]['reference'] if len(rows)>10 else None}

    @api.post('/api/contacts/detail')
    async def detail(request: Request, contact: Contact):
        async with transaction(request, read_only=True) as db:
            await require(db)
            return json.loads(checked(await db.fetchval('SELECT crm.contact_detail($1)', contact.reference)))

    @api.post('/api/contacts/edit', status_code=204)
    async def edit(request: Request, change: Edit):
        async with transaction(request) as db:
            await require(db, write=True)
            checked(await db.fetchval("SELECT crm.contact_change($1,$2,'edit',$3,$4,NULL)",
                                      change.reference,change.revision,change.label,json.dumps(change.fields)))

    @api.post('/api/contacts/privacy', status_code=204)
    async def privacy(request: Request, change: Privacy):
        async with transaction(request) as db:
            await require(db, write=True)
            checked(await db.fetchval('SELECT crm.contact_change($1,$2,$3,NULL,NULL,$4)',
                                      change.reference,change.revision,change.action,change.evidence))

    @api.post('/api/contacts/import', status_code=204)
    async def import_contacts(request: Request, batch: Batch):
        async with transaction(request) as db:
            await require(db, ('workspace_owner',), write=True)
            for row in batch.rows:
                checked(await db.fetchval('SELECT crm.import_contact($1,$2)',row.reference,row.label))

    @api.post('/api/contacts/export')
    async def request_export(request: Request, selection: Selection):
        async with transaction(request) as db:
            await require(db, ('workspace_owner',), write=True)
            return {'ticket':checked(await db.fetchval('SELECT crm.prepare_export($1)',selection.references))}

    @api.post('/api/contacts/decision')
    async def decide(request: Request, decision: Decision):
        async with transaction(request) as db:
            await require(db, ('workspace_owner',), write=True)
            return json.loads(checked(await db.fetchval('SELECT crm.export_action($1,$2)',decision.ticket,decision.action)))

    @api.post('/api/team/scope', status_code=204)
    async def scope(request: Request, link: Link):
        async with transaction(request) as db:
            await require(db, ('workspace_owner',), write=True)
            checked(await db.fetchval('SELECT crm.link_scope($1,$2,$3)',link.viewer,link.agent,link.enabled))

    @api.post('/api/deals/detail')
    async def opportunity(request: Request, item: Opportunity):
        async with transaction(request, read_only=True) as db:
            await require(db, PIPELINE)
            return json.loads(checked(await db.fetchval('SELECT crm.opportunity($1)',item.id)))

    @api.post('/api/deals/change', status_code=204)
    async def transition(request: Request, change: Transition):
        async with transaction(request) as db:
            roles = (*MANAGERS, 'supervisor' if change.action=='assign' else 'sales_agent')
            await require(db, roles, write=True)
            checked(await db.fetchval('SELECT crm.opportunity_change($1,$2,$3,$4,$5)',change.id,
                                      change.revision,change.action,change.agent,change.amount_minor))

    @api.post('/api/console/state')
    async def state(request: Request, body: Empty):
        async with transaction(request, read_only=True) as db:
            await require(db)
            return json.loads(checked(await db.fetchval('SELECT crm.console_state()')))

    @api.post('/api/console/brand', status_code=204)
    async def brand(request: Request, change: Brand):
        async with transaction(request) as db:
            await require(db, ('workspace_owner',), write=True)
            checked(await db.fetchval('SELECT crm.brand_edit($1,$2,$3,$4)', change.revision, change.agency, change.slug, change.units))

    @api.post('/api/console/request')
    async def propose(request: Request, grant: ClientRequest):
        async with transaction(request) as db:
            await require(db, ('workspace_owner',), write=True)
            item = await db.fetchval('SELECT crm.activate_client($1,$2,$3,$4,$5)', grant.kind, grant.label,
                                     grant.scope, grant.target, grant.days)
            return {'id':checked(item)}

    @api.delete('/api/console/key', status_code=204)
    async def delete_key(request: Request, key: ClientVersion):
        async with transaction(request) as db:
            await require(db, ('workspace_owner',), write=True)
            checked(await db.fetchval('SELECT crm.delete_key($1,$2)', key.id, key.revision))

    @api.post('/api/console/decision', status_code=204)
    async def decide_client(request: Request, decision: ClientDecision):
        async with transaction(request) as db:
            await require(db, ('workspace_owner',), write=True)
            checked(await db.fetchval('SELECT crm.client_decision($1,$2,$3,$4)', decision.id,
                                      decision.revision, decision.action, decision.probe))

"""Local workspace access. No external identity discovery or delivery."""
import hashlib
import logging
import secrets
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from fastapi import HTTPException, Request, Response
from fido2.server import Fido2Server, reject_cross_origin
from fido2.webauthn import (AttestedCredentialData, AuthenticationResponse,
                            PublicKeyCredentialRpEntity, PublicKeyCredentialUserEntity,
                            ResidentKeyRequirement, UserVerificationRequirement)
from pydantic import BaseModel, ConfigDict, Field

# The library logs credential identifiers at INFO; keep ceremony data out of diagnostics.
logging.getLogger("fido2.server").disabled = True
BINDING = '__Host-omni-ceremony'
VERIFY = UserVerificationRequirement.REQUIRED


class DirectoryPage(BaseModel):
    model_config = ConfigDict(extra='forbid')
    kind: Literal['members', 'invitations']
    after: UUID | None = None


TeamRole = Literal['admin', 'readonly', 'sales_agent', 'supervisor', 'content_manager']


class RoleChange(BaseModel):
    model_config = ConfigDict(extra='forbid')
    person: UUID
    previous: TeamRole
    role: TeamRole


class TeamAction(BaseModel):
    model_config = ConfigDict(extra='forbid')
    action: Literal['invite', 'cancel', 'remove']
    person: UUID
    role: TeamRole = 'readonly'


class Device(BaseModel):
    model_config = ConfigDict(extra='forbid')
    kind: Literal['session', 'passkey']
    ref: UUID


def digest(value):
    return hashlib.sha256(value.encode()).digest()


async def admit(api, action):
    if not await api.state.issuer.fetchval('SELECT crm.admit($1)', action, timeout=2):
        raise HTTPException(429)


class Enquiry(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    operation: UUID
    reference: str = Field(pattern=r'^[A-Z0-9][A-Z0-9_-]{0,31}$')
    label: str = Field(min_length=1, max_length=80, pattern=r'^[^\p{C}]+$')
    interest: str = Field(min_length=1, max_length=160, pattern=r'^[^\p{C}]+$')
    priority: Literal['normal','high']
    assigned: UUID | None = None


class EnquirySearch(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    term: str = Field(default='', max_length=80, pattern=r'^[^\p{C}]*$')
    phase: Literal['new','qualified','closed'] | None = None
    reference: str | None = Field(default=None, pattern=r'^[A-Z0-9][A-Z0-9_-]{0,31}$')
    days: Literal[1,7,30] | None = None
    priority: Literal['normal','high'] | None = None
    deal: Literal['open','proposal','won','lost'] | None = None
    after: UUID | None = None


class Advance(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: UUID
    previous: Literal['new','qualified']


async def require_pipeline(db, *, manager=False, write=False):
    p = await db.fetchrow('SELECT capability,fresh FROM crm.principal()')
    if p and not write and not manager and p['capability'] in ('supervisor','readonly') and await db.fetchval('SELECT crm.has_scope()'):
        return
    if not p or (write and not p['fresh']) or not (
            p['capability'] in ('workspace_owner', 'admin') or (not manager and p['capability']=='sales_agent')):
        raise HTTPException(403)


def install_pipeline(api, transaction):
    @api.post('/api/enquiries')
    async def capture(request: Request, item: Enquiry):
        async with transaction(request) as db:
            await require_pipeline(db, manager=True, write=True)
            receipt = await db.fetchval('SELECT crm.capture($1,$2,$3,$4,$5,$6)', item.operation,
                                        item.reference,item.label,item.interest,item.priority,item.assigned)
            if not receipt:
                raise HTTPException(409)
            return {'id':receipt}

    @api.post('/api/enquiries/page')
    async def enquiries(request: Request, page: EnquirySearch):
        async with transaction(request, read_only=True) as db:
            await require_pipeline(db)
            rows = await db.fetch('''SELECT id,reference,label,interest,priority,stage,assigned,mine,
                                     current_owner,created_at,deal_stage,value_minor
                                     FROM crm.enquiries($1,$2,$3,$4,$5,$6,$7) ORDER BY sequence_no DESC''',
                                  page.term,page.phase,page.after,page.deal,page.reference,page.days,page.priority)
            return {'entries':[dict(r) for r in rows[:10]],'next':rows[9]['id'] if len(rows)>10 else None}

    @api.post('/api/enquiries/advance', status_code=204)
    async def advance(request: Request, change: Advance):
        async with transaction(request) as db:
            await require_pipeline(db, write=True)
            if not await db.fetchval('SELECT crm.advance($1,$2)',change.id,change.previous):
                raise HTTPException(409)


def install(api, trust, transaction, attach):
    install_pipeline(api, transaction)
    server = Fido2Server(
        PublicKeyCredentialRpEntity(id=urlsplit(trust.origin).hostname, name='OmniFlow'),
        verify_origin=lambda origin: origin == trust.origin, verify_top_origin=reject_cross_origin,
        timeout=90000, allowed_algorithms=[-7, -257],
    )

    @api.post('/api/team/page')
    async def directory(request: Request, page: DirectoryPage):
        async with transaction(request, read_only=True) as db:
            if not await db.fetchval("SELECT capability IN ('admin','workspace_owner') FROM crm.principal()"):
                raise HTTPException(403)
            rows = await db.fetch('SELECT * FROM crm.team($1,$2) ORDER BY person',
                                  page.kind == 'invitations', page.after)
            return {'entries': [dict(r) for r in rows[:25]],
                    'next': rows[24]['person'] if len(rows) > 25 else None}

    @api.post('/api/team/role', status_code=204)
    async def change_role(request: Request, change: RoleChange):
        async with transaction(request) as db:
            if not await db.fetchval('SELECT crm.change_role($1,$2,$3)',change.person,change.previous,change.role):
                raise HTTPException(403)

    @api.post('/api/team', status_code=204)
    async def manage(request: Request, change: TeamAction):
        async with transaction(request) as db:
            if not await db.fetchval('SELECT crm.manage($1,$2,$3)',change.action,change.person,change.role):
                raise HTTPException(403)

    @api.post('/api/devices/revoke', status_code=204)
    async def revoke(request: Request, item: Device):
        async with transaction(request) as db:
            if not await db.fetchval('SELECT crm.revoke_device($1,$2)',item.kind,item.ref):
                raise HTTPException(403)

    @api.post('/api/passkeys/{operation}/begin')
    async def begin(operation: Literal['register','login'], request: Request, response: Response):
        await admit(api, 'start')
        view = ref = None
        if operation == 'register':
            async with transaction(request) as db:
                view = await db.fetchval('SELECT view_id FROM crm.principal() WHERE fresh')
                if not view:
                    raise HTTPException(403)
            ref = uuid4()
            options,state = server.register_begin(
                PublicKeyCredentialUserEntity(id=ref.bytes, name=f'Workspace {ref.hex[:8]}',display_name='OmniFlow'),
                resident_key_requirement=ResidentKeyRequirement.REQUIRED, user_verification=VERIFY)
        else:
            options,state = server.authenticate_begin(user_verification=VERIFY)
        binding = secrets.token_urlsafe(32)
        await api.state.issuer.execute('SELECT crm.challenge($1,$2,$3,$4)',digest(binding),state['challenge'],ref,view)
        response.set_cookie(BINDING,binding,max_age=120,httponly=True,secure=True,samesite='strict')
        return dict(options)['publicKey']

    @api.post('/api/passkeys/{operation}/finish', status_code=204)
    async def finish(operation: Literal['register','login'], request: Request, response: Response, credential: dict):
        await admit(api, 'finish')
        # Consume before verification, even on denial. Never hold DB locks during the prompt.
        row = await api.state.issuer.fetchrow('SELECT * FROM crm.consume($1)',digest(request.cookies.get(BINDING,'')))
        if not row or (operation=='register') != bool(row['registration']):
            raise HTTPException(401)
        state = {'challenge':row['value'],'user_verification':VERIFY}
        response.delete_cookie(BINDING,httponly=True,secure=True,samesite='strict')
        if operation=='register':
            try:
                auth = server.register_complete(state,credential)
                data = auth.credential_data
                if not data or data.public_key[3] not in (-7,-257):
                    raise ValueError()
            except Exception:
                raise HTTPException(401) from None
            async with transaction(request) as db:
                if row['owner_view'] != await db.fetchval('SELECT view_id FROM crm.principal() WHERE fresh'):
                    raise HTTPException(403)
                if not await db.fetchval('SELECT crm.enroll($1,$2,$3,$4)',row['registration'],
                                         data.credential_id,bytes(data),auth.counter):
                    raise HTTPException(409)
            return
        try:
            auth = AuthenticationResponse.from_dict(credential)
        except Exception:
            raise HTTPException(401) from None
        key = await api.state.issuer.fetchrow('SELECT * FROM crm.key_info($1)',auth.raw_id)
        if not key or auth.response.user_handle != key['ref'].bytes:
            raise HTTPException(401)
        try:
            server.authenticate_complete(state,[AttestedCredentialData(key['pub'])],auth)
        except Exception:
            raise HTTPException(401) from None
        secret = secrets.token_urlsafe(32)
        async with api.state.issuer.acquire(timeout=2) as db, db.transaction():
            ok = await db.fetchval('SELECT crm.passkey_session($1,$2,$3,$4)',auth.raw_id,key['ref'],
                                   auth.response.authenticator_data.counter,digest(secret))
            if not ok:
                raise HTTPException(401)
        attach(response,secret)

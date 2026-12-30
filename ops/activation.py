"""Isolated Step Z workspace adapter. Never accepts a hosted issuer or a browser-selected identity."""
import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
from pathlib import Path
import secrets
from typing import Literal
from uuid import UUID

from fastapi import HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
import jwt
from pydantic import BaseModel, ConfigDict, model_validator

import access
import desk
import foundation
import owner_support

COOKIE = '__Host-omni-claim'


@dataclass(frozen=True)
class Membership:
    tenant: UUID
    generation: UUID
    epoch: UUID
    business: str
    role: str

    def choice(self, subject: UUID) -> str:
        # Correlation only. Never use this selector as authentication.
        return hashlib.sha256(subject.bytes + self.tenant.bytes + self.generation.bytes + self.epoch.bytes).hexdigest()


# The isolated issuer consumes the nonce and checks recovery cutoff before resolving.
Directory = Callable[[UUID, UUID, datetime], Awaitable[list[Membership] | None]]


class Action(BaseModel):
    model_config = ConfigDict(extra='forbid')
    op: Literal['review', 'reissue', 'claim', 'apply', 'remove', 'recover', 'team', 'workspaces']
    generation: UUID | None = None
    operation: UUID | None = None
    zone: Literal['Asia/Kolkata', 'UTC', 'Europe/London', 'America/New_York'] | None = None
    accent: Literal['ocean', 'grove', 'iris', 'slate'] | None = None

    @model_validator(mode='after')
    def exact(self):
        required = {'op'}
        if self.op in ('claim', 'apply', 'remove'):
            required.update(('generation', 'operation'))
        if self.op == 'claim':
            required.update(('zone', 'accent'))
        if required != self.model_fields_set or any(getattr(self, k) is None for k in required):
            raise ValueError('Invalid action')
        return self


def proof(request, trust, audience):
    headers = request.headers.getlist('authorization')
    if len(headers) != 1 or not headers[0].startswith('Bearer ') or len(headers[0]) > 4096:
        raise HTTPException(401)
    token = headers[0][7:]
    identity = foundation.verified(token, trust, audience)
    try:
        claims = jwt.decode(token, trust.public_key, algorithms=['EdDSA'], issuer=trust.issuer, audience=audience)
    except jwt.InvalidTokenError:
        raise HTTPException(401) from None
    if claims['amr'] not in (['mfa', 'passkey'], ['mfa', 'pwd', 'totp']):
        raise HTTPException(401)
    if audience == 'omniflow-activation-recover' and claims.get('independent_factor') is not True:
        raise HTTPException(403)
    if audience in ('omniflow-session', 'omniflow-join'):
        try:
            request.state.generation = UUID(claims['generation'])
        except (KeyError, ValueError, TypeError, AttributeError):
            raise HTTPException(401) from None
    if audience == 'omniflow-session':
        request.state.selection = claims.get('selection')
    return identity


class Policy:
    @staticmethod
    def check_exchange(request, trust, audience):
        if audience == 'omniflow-provision':
            raise HTTPException(403)
        return proof(request, trust, audience)

    @staticmethod
    async def exchange(db, request, tenant, subject, audience):
        joining = audience == 'omniflow-join'
        invitation = None
        if joining:
            payload = await request.json()
            if not isinstance(payload, dict) or set(payload) != {'op', 'invitation'} or payload['op'] != 'join':
                raise HTTPException(422)
            try:
                invitation = UUID(payload['invitation'])
            except (AttributeError, TypeError, ValueError):
                raise HTTPException(422) from None
        else:
            payload = await request.json()
            selected = request.state.selection
            if selected is not None:
                if not isinstance(selected, str) or len(selected) != 64 or payload != {'choice': selected}:
                    raise HTTPException(401)
            elif payload != {}:
                raise HTTPException(422)
        if not await db.fetchval('SELECT crm.exchange_policy($1,$2,$3,$4,$5)', tenant, subject,
                                 request.state.generation, joining, invitation):
            raise HTTPException(401)

    @staticmethod
    async def authorize(db, request, read_only):
        raw = await db.fetchval('SELECT crm.entitlement($1)', not read_only)
        if not raw:
            raise HTTPException(401)
        policy = request.state.policy = json.loads(raw)
        path = request.url.path
        if path == '/api/workspace' and read_only:
            request.state.desk = json.loads(await db.fetchval('SELECT crm.desk_meta()') or 'null')
        if path.startswith('/api/console/') and path != '/api/console/brand' and 'API' not in policy['modules']:
            raise HTTPException(403)
        if policy['phase'] == 'grace' and not read_only:
            if path == '/api/team' and (await request.json()).get('action') in ('remove', 'cancel'):
                return
            if path == '/api/contacts/privacy' and (await request.json()).get('action') in ('withdraw', 'restrict'):
                return
            if path not in ('/api/contacts/edit', '/api/devices/revoke'):
                raise HTTPException(403)

    @staticmethod
    def project(request, result):
        policy = request.state.policy
        if request.state.desk:
            result['desk'] = request.state.desk
        result['service_phase'] = policy['phase']
        if 'Reports' not in policy['modules']:
            for key in ('analytics', 'intake'):
                result.pop(key, None)
        if 'controls' in result:
            result['controls'].update({k: policy[k] for k in ('plan', 'limit', 'seats', 'occupied', 'phase')})


async def workspaces(api, identity, directory: Directory | None):
    if directory is None:
        raise HTTPException(503)
    _, subject, nonce, verified = identity
    async with asyncio.timeout(3):
        memberships = await directory(subject, nonce, verified)
        if memberships is None:
            raise HTTPException(401)
        if len(memberships) > 20:
            raise HTTPException(503)
        choices = []
        async with api.state.issuer.acquire(timeout=2) as db, db.transaction():
            for member in memberships:
                if await db.fetchval('SELECT crm.exchange_policy($1,$2,$3,false,NULL)',
                                     member.tenant, subject, member.generation):
                    choices.append(dict(choice=member.choice(subject), business=member.business, role=member.role))
    return {'state': 'workspaces', 'choices': choices}


def create(trust: foundation.Trust, static: Path | None = None, *, directory: Directory | None = None):
    boundary = owner_support.create(trust)  # checks origin, issuer and private socket ownership
    api = boundary.app
    api.state.local_policy = Policy()
    desk.install(api)
    boundary.strict_json_paths += ('/api/desk/queue','/api/desk/change')
    boundary.strict_json_paths += ('/api/session', '/api/activation', '/api/invitations/accept', '/api/team', '/api/contacts/privacy')
    assets = Path(__file__).parent / 'owner'

    @api.get('/activate')
    async def page():
        return FileResponse(assets/'activate.html')

    @api.get('/activate.js')
    async def script():
        return FileResponse(assets/'activate.js')

    @api.get('/activate.css')
    async def style():
        return FileResponse(assets/'activate.css')

    @api.post('/api/activation')
    async def activate(request: Request, action: Action, response: Response):
        await access.admit(api, 'exchange')
        identity = proof(request, trust, 'omniflow-activation-' + action.op)
        if action.op == 'workspaces':
            return await workspaces(api, identity, directory)
        async with api.state.issuer.acquire(timeout=2) as db:
            if action.op == 'recover':
                if not await db.fetchval('SELECT crm.recover_identity($1,$2,$3)', *identity[1:]):
                    raise HTTPException(403)
                for cookie in (foundation.COOKIE, COOKIE, access.BINDING):
                    response.delete_cookie(cookie, secure=True, httponly=True, samesite='strict')
                return {'state': 'revoked'}
            challenge = secrets.token_urlsafe(32) if action.op == 'review' else request.cookies.get(COOKIE, '')
            digest = hashlib.sha256(challenge.encode()).digest() if challenge else None
            raw = await db.fetchval('SELECT crm.activation($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)',
                                    *identity, action.op, digest, action.generation, action.operation,
                                    action.zone, action.accent)
            if not raw:
                raise HTTPException(409)
            result = json.loads(raw)
            if action.op == 'review' and result['state'] == 'pending':
                response.set_cookie(COOKIE, challenge, max_age=600, secure=True, httponly=True, samesite='strict')
            else:
                response.delete_cookie(COOKIE, secure=True, httponly=True, samesite='strict')
            return result

    if static:
        api.mount('/', StaticFiles(directory=static, html=True))
    return boundary

"""In-process platform console. No listener, default principal or CRM mount."""
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import time
from typing import Annotated, Literal
from uuid import UUID

import asyncpg
from fastapi import Body, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
import jwt
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, model_validator

import reporting
import sim_billing as billing
from foundation import Boundary, Trust, error

ORIGIN = 'https://platform.test'
ISSUER = 'local-platform-mfa'
AUDIENCE = 'omniflow-platform'
COOKIE = '__Host-omni-platform'


class PlatformBoundary(Boundary):
    strict_json_paths = ('/api/platform',)


class Read(BaseModel):
    model_config = ConfigDict(extra='forbid')
    command: Literal['state']


class Bound(BaseModel):
    model_config = ConfigDict(extra='forbid')
    command: Literal['history', 'logout']
    view: UUID


class Change(BaseModel):
    model_config = ConfigDict(extra='forbid')
    command: Literal['change']
    view: UUID
    target: UUID
    revision: UUID
    permission: Literal['session', 'personal_history', 'disabled']
    hours: StrictInt | None
    reason: Literal['assignment', 'review', 'offboarding']

    @model_validator(mode='after')
    def duration(self):
        if self.permission == 'disabled' and self.hours is None:
            return self
        if self.permission != 'disabled' and self.hours in (1, 8, 24):
            return self
        raise ValueError('Invalid grant duration')


class Terms(BaseModel):
    model_config = ConfigDict(extra='forbid')


Name = Annotated[str, Field(min_length=1, max_length=48, pattern=r'^[\p{L}\p{N}][\p{L}\p{M}\p{N} .&_-]*$')]
Rate = Annotated[str, Field(pattern=r'^(0|[1-9][0-9]{0,2})(\.[0-9]{1,6})?$')]
Module = Literal['Inbox', 'Automation', 'Reports', 'API']
Price = Annotated[StrictInt, Field(ge=0, le=10_000_000_000)]


class Plan(Terms):
    kind: Literal['plan']
    name: Name
    monthly: Price
    annual: Price
    trial: StrictInt = Field(ge=0, le=365)
    seats: StrictInt = Field(ge=1, le=100000)
    contacts: StrictInt = Field(ge=1, le=100000000)
    features: list[Module] = Field(max_length=4)

    @model_validator(mode='after')
    def unique(self):
        if len(set(self.features)) != len(self.features):
            raise ValueError('Duplicate feature')
        return self


class Partner(Terms):
    kind: Literal['partner']
    ref: UUID | None
    name: Name
    type: Literal['Agency', 'Reseller']
    brand: Name
    commission: Rate

    @model_validator(mode='after')
    def valid_rate(self):
        if Decimal(self.commission) > 100:
            raise ValueError('Invalid commission')
        return self


class Contract(Terms):
    kind: Literal['contract']
    account: UUID
    plan: UUID
    cadence: Literal['monthly', 'annual']


class Create(Terms):
    kind: Literal['create']
    name: Name
    owner: UUID
    plan: UUID
    cadence: Literal['monthly', 'annual']


class Provision(Terms):
    kind: Literal['provision']
    name: Name
    owner: UUID
    plan: UUID
    cadence: Literal['monthly', 'annual']
    tax_bps: StrictInt = Field(ge=0, le=10000)
    fee_bps: StrictInt = Field(ge=0, le=10000)


class Switch(Terms):
    kind: Literal['switch']
    account: UUID
    plan: UUID
    cadence: Literal['monthly', 'annual']


class Transfer(Terms):
    kind: Literal['transfer']
    account: UUID
    owner: UUID


class Rename(Terms):
    kind: Literal['rename']
    account: UUID
    name: Name


class Link(Terms):
    kind: Literal['link']
    account: UUID
    ref: UUID | None


class Lifecycle(Terms):
    kind: Literal['lifecycle']
    account: UUID
    status: Literal['active', 'suspended', 'archived']


class Scope(Terms):
    scope: Literal['global', 'plan', 'account']
    ref: UUID | None

    @model_validator(mode='after')
    def valid_scope(self):
        if (self.scope == 'global') != (self.ref is None):
            raise ValueError('Invalid flag scope')
        return self


class Flag(Scope):
    kind: Literal['flag']
    feature: Module
    block: StrictBool


class Defaults(Terms):
    kind: Literal['defaults']
    accent: Literal['Ocean', 'Grove', 'Iris', 'Slate']
    density: Literal['Compact', 'Comfortable']


class Pin(Terms):
    kind: Literal['pin']
    account: UUID
    ref: UUID | None


class Notice(Scope):
    kind: Literal['notice']
    message: str = Field(min_length=1, max_length=160, pattern=r'^[\p{L}\p{N}][^\p{C}<>]*$')
    delay: StrictInt = Field(ge=0, le=720)
    hours: StrictInt = Field(ge=1, le=720)


class Retract(Terms):
    kind: Literal['retract']
    ref: UUID


class Coupon(Terms):
    kind: Literal['coupon', 'amend']
    account: UUID
    ref: UUID | None = None
    percent: Rate
    duration: Literal['once', 'recurring', 'ongoing']
    cycles: StrictInt | None = Field(default=None, ge=1, le=1200)

    @model_validator(mode='after')
    def validate_coupon(self):
        if (not 0 < Decimal(self.percent) <= 100 or (self.kind == 'amend') != (self.ref is not None)
                or (self.duration == 'recurring') != (self.cycles is not None)):
            raise ValueError('Invalid coupon')
        return self


class Retire(Terms):
    kind: Literal['revoke', 'delete']
    account: UUID
    ref: UUID


class Directory(Terms):
    command: Literal['directory']
    view: UUID


class Business(Terms):
    command: Literal['preview', 'confirm']
    view: UUID
    revision: UUID
    reason: Literal['setup', 'request', 'correction', 'policy']
    change: Annotated[Plan | Create | Contract | Transfer | Rename | Lifecycle | Link | Partner | Flag | Coupon | Retire
                      | Defaults | Pin | Notice | Retract | Provision | Switch | billing.Enrollment
                      | billing.Transition | billing.Invoice | billing.Meter | billing.Reverse | billing.Credit
                      | billing.Simulation | billing.Redeliver,
                      Field(discriminator='kind')]
    review: UUID | None = None

    @model_validator(mode='after')
    def valid_review(self):
        if (self.command == 'confirm') != (self.review is not None):
            raise ValueError('Expected review reference')
        return self


class Support(Terms):
    command: Literal['support']
    view: UUID
    op: Literal['queue', 'incident', 'preview', 'prepare', 'apply', 'pulse', 'exit', 'resolve',
                'backup', 'restore', 'reviews', 'review']
    account: UUID | None = None
    case: UUID | None = None
    lease: UUID | None = None
    choice: Literal['Compact', 'Comfortable', 'Reset', 'security', 'recovery'] | None = None
    reference: str | None = Field(default=None, pattern=r'^(SEC|REC)-[0-9]{6}$')
    member: str | None = Field(default=None, pattern=r'^Member [0-9]{2}$')
    snapshot: UUID | None = None

    @model_validator(mode='after')
    def exact_scope(self):
        fields = self.model_fields_set - {'command', 'view', 'op'}
        needed = {'account', 'case'}
        if self.op in ('queue', 'exit', 'reviews'):
            needed = set()
        elif self.op == 'incident':
            needed = {'account', 'member', 'reference', 'choice'}
        elif self.op == 'review':
            needed = {'case'}
        elif self.op in ('pulse', 'apply'):
            needed.add('lease')
            if self.op == 'apply' and self.snapshot is not None:
                needed.add('snapshot')
        elif self.op == 'prepare':
            needed.add('choice')
        elif self.op == 'restore':
            needed.add('snapshot')
        if fields != needed or any(getattr(self, key) is None for key in needed):
            raise ValueError('Invalid support scope')
        return self


def identity(request, trust):
    headers = request.headers.getlist('authorization')
    if len(headers) != 1 or not headers[0].startswith('Bearer ') or len(headers[0]) > 4096:
        raise HTTPException(401)
    try:
        claims = jwt.decode(headers[0][7:], trust.public_key, algorithms=['EdDSA'],
                            issuer=ISSUER, audience=AUDIENCE, options={'strict_aud': True,
                            'require': ['sub', 'jti', 'iat', 'exp', 'auth_time', 'amr', 'epoch']})
        now = time.time()
        if ('workspace' in claims or claims['amr'] not in (['mfa', 'passkey'], ['mfa', 'totp'])
                or any(type(claims[k]) is not int for k in ('iat', 'exp', 'auth_time'))
                or not now - 120 <= claims['auth_time'] <= claims['iat'] <= now < claims['exp']
                or claims['exp'] - claims['iat'] > 120):
            raise ValueError()
        return (UUID(claims['sub']), UUID(claims['epoch']), UUID(claims['jti']),
                datetime.fromtimestamp(claims['auth_time'], UTC), claims['amr'][1])
    except (jwt.InvalidTokenError, ValueError, OverflowError, KeyError, TypeError, AttributeError):
        raise HTTPException(401) from None


async def restricted(db):
    if not await db.fetchval('''SELECT current_user=session_user AND rolname IN ('of_platform_api','of_platform_auth')
        AND NOT (rolsuper OR rolbypassrls OR rolcreatedb OR rolcreaterole OR rolreplication OR rolinherit)
        AND NOT EXISTS(SELECT FROM pg_auth_members WHERE member=pg_roles.oid)
        AND inet_server_addr() IS NULL AND current_setting('listen_addresses')=''
        AND NOT has_schema_privilege(current_user,'private','USAGE')
        AND NOT has_schema_privilege(current_user,'crm','USAGE')
        AND NOT has_schema_privilege(current_user,'casework','USAGE')
        AND NOT EXISTS(SELECT FROM pg_class c WHERE relnamespace='platform'::regnamespace
            AND relkind='r' AND has_table_privilege(current_user,c.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE'))
        AND NOT has_function_privilege(current_user,'platform.command_internal(bytea,text,uuid,uuid,text,int,text,uuid)','EXECUTE')
        AND NOT has_function_privilege(current_user,'platform.business_internal(bytea,uuid,text,uuid,jsonb,uuid,text)','EXECUTE')
        AND NOT has_function_privilege(current_user,'platform.support_internal(bytea,uuid,text,uuid,uuid,uuid,text,text,text,uuid)','EXECUTE')
        AND has_function_privilege(current_user,'platform.support(bytea,uuid,text,uuid,uuid,uuid,text,text,text,uuid)','EXECUTE')
            =(rolname='of_platform_api')
        AND has_function_privilege(current_user,'platform.report(bytea,uuid)','EXECUTE')=(rolname='of_platform_api')
        AND NOT has_function_privilege(current_user,'platform.accept_simulation(uuid,jsonb)','EXECUTE')
        AND NOT has_function_privilege(current_user,'platform.issue(platform.subscription)','EXECUTE')
        AND NOT has_function_privilege(current_user,'platform.apply_business(jsonb)','EXECUTE')
        AND NOT has_function_privilege(current_user,'platform.directory()','EXECUTE')
        AND has_function_privilege(current_user,'platform.business(bytea,uuid,text,uuid,jsonb,uuid,text)','EXECUTE')
            =(rolname='of_platform_api')
        AND has_function_privilege(current_user,'platform.command(bytea,text,uuid,uuid,text,int,text,uuid)','EXECUTE')
            =(rolname='of_platform_api')
        AND has_function_privilege(current_user,'platform.bind_session(uuid,uuid,uuid,bytea,timestamptz,text)','EXECUTE')
            =(rolname='of_platform_auth') FROM pg_roles WHERE rolname=current_user'''):
        raise PermissionError('Platform role unavailable')


def create(trust: Trust):
    root = trust.socket.resolve(strict=True)
    if (trust.origin != ORIGIN or trust.issuer != ISSUER or os.geteuid() == 0
            or root.parent != Path('/tmp') or not root.name.startswith('of-pg-')
            or root.stat().st_uid != os.geteuid() or root.stat().st_mode & 0o077):
        raise ValueError('Isolated platform environment required')

    @asynccontextmanager
    async def lifespan(app):
        options = dict(host=str(root), port=5432, database='postgres', password='', ssl=False,
                       min_size=1, timeout=2, command_timeout=3, init=restricted, statement_cache_size=0,
                       server_settings={'statement_timeout': '2000', 'lock_timeout': '750'})
        receipt_options = {**options, 'init': billing.restricted}
        async with asyncpg.create_pool(user='of_sim_receipt', max_size=1, **receipt_options) as peer, \
                asyncpg.create_pool(user='of_platform_api', max_size=3, **options) as api, \
                asyncpg.create_pool(user='of_platform_auth', max_size=1, **options) as auth:
            app.state.api, app.state.auth = api, auth
            app.state.simulator = billing.Simulator(peer)
            yield

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)

    @app.exception_handler(RequestValidationError)
    async def invalid(_, exc):
        return error(422)

    @app.exception_handler(asyncpg.PostgresError)
    @app.exception_handler(TimeoutError)
    async def unavailable(_, exc):
        return error(503)

    @app.post('/api/session', status_code=204)
    async def session(request: Request, response: Response):
        # Only an independent trusted adapter exchanges a short-lived proof. No browser actor picker.
        if await request.body() != b'{}':
            raise HTTPException(422)
        actor, epoch, nonce, when, method = identity(request, trust)
        token = secrets.token_urlsafe(32)
        if not await app.state.auth.fetchval('SELECT platform.bind_session($1,$2,$3,$4,$5,$6)',
                actor, epoch, nonce, hashlib.sha256(token.encode()).digest(), when, method, timeout=3):
            raise HTTPException(401)
        response.set_cookie(COOKIE, token, secure=True, httponly=True, samesite='strict', max_age=900)

    @app.post('/api/platform')
    async def execute(request: Request, response: Response,
                      action: Annotated[Read | Bound | Change | Directory | Business | Support | reporting.Report, Body(discriminator='command')]):
        token = request.cookies.get(COOKIE, '')
        if not re.fullmatch(r'[A-Za-z0-9_-]{43}', token):
            raise HTTPException(401)
        digest = hashlib.sha256(token.encode()).digest()
        if isinstance(action, reporting.Report):
            raw = await app.state.api.fetchval('SELECT platform.report($1,$2)', digest, action.view, timeout=3)
        elif isinstance(action, Support):
            raw = await app.state.api.fetchval('SELECT platform.support($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)',
                digest, action.view, action.op, action.account, action.case, action.lease, action.choice,
                action.reference, action.member, action.snapshot, timeout=3)
        elif isinstance(action, (Directory, Business)):
            args = (action.revision, action.change.model_dump_json(), action.review, action.reason) \
                if isinstance(action, Business) else (None,) * 4
            raw = await app.state.api.fetchval('SELECT platform.business($1,$2,$3,$4,$5,$6,$7)',
                digest, action.view, action.command, *args, timeout=3)
        else:
            args = (action.target, action.revision, action.permission, action.hours, action.reason) \
                if isinstance(action, Change) else (None,) * 5
            raw = await app.state.api.fetchval('SELECT platform.command($1,$2,$3,$4,$5,$6,$7,$8)',
                digest, action.command, *args, None if isinstance(action, Read) else action.view, timeout=3)
        if not raw:
            raise HTTPException(401)
        data = json.loads(raw)
        if data.get('outcome') == 'denied':
            raise HTTPException(403)
        if data.get('outcome') == 'conflict':
            raise HTTPException(409)
        if isinstance(action, reporting.Report):
            return reporting.summarize(data, action)
        # A receipt is delivered only after the reviewed instruction commits. If interrupted,
        # the billing view exposes the same pending request for idempotent redelivery.
        if action.command == 'confirm' and action.change.kind in ('simulate', 'redeliver'):
            data['delivery'] = await app.state.simulator.deliver(UUID(data['resource']))
        if action.command == 'logout':
            response.delete_cookie(COOKIE, secure=True, httponly=True, samesite='strict')
        return data

    app.mount('/', StaticFiles(directory=Path(__file__).with_name('portal'), html=True))
    return PlatformBoundary(app, trust)

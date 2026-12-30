"""Phase 1 local ASGI boundary. No hosted database or identity discovery."""
import asyncio
import hashlib
import json
import logging
import os
import re
import secrets
import time
from collections import deque
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from uuid import UUID

import access
import managed
import product
import asyncpg
import jwt
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.datastructures import MutableHeaders
from starlette.exceptions import HTTPException as StarletteError

COOKIE = '__Host-omni'


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Ambiguous JSON')
        result[key] = value
    return result


def invalid_constant(_):
    raise ValueError('Non-finite JSON number')


@dataclass(frozen=True)
class Trust:
    origin: str
    issuer: str
    public_key: Ed25519PublicKey
    socket: Path

    def __post_init__(self):
        if not re.fullmatch(r'https://[a-z0-9.-]+(:\d+)?', self.origin) or not self.issuer:
            raise ValueError('Trusted origin and issuer required')
        if not self.socket.is_absolute() or self.socket.stat().st_mode & 0o077:
            raise ValueError('Require private local socket directory')


class Profile(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=60, pattern=r'^[^\p{C}]+$')
    zone: Literal['Asia/Kolkata', 'UTC', 'Europe/London', 'America/New_York']
    accent: str = Field(pattern=r'^(ocean|grove|iris|slate|#[0-9A-Fa-f]{6})$')
    version: int = Field(ge=1, lt=2147483647)


def error(code):
    return JSONResponse({'status': code}, status_code=code)


class Boundary:
    """Bound API input before parsing. Single-process circuit breaker, not distributed quotas."""
    strict_json_paths = ('/api/contacts/import', '/api/enquiries')

    def __init__(self, app, trust):
        self.app, self.trust = app, trust
        self.active = 0
        self.requests, self.logins = deque(), deque()

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        started = False
        start_time = time.monotonic()
        correlation = secrets.token_hex(16)

        async def secured(message):
            nonlocal started
            if message['type'] == 'http.response.start':
                started = True
                headers = MutableHeaders(scope=message)
                headers.update({'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer',
                                'X-Content-Type-Options': 'nosniff', 'X-Request-ID': correlation,
                                'Content-Security-Policy': "default-src 'self'; object-src 'none'; "
                                "base-uri 'none'; form-action 'none'" +
                                ("; frame-ancestors 'none'" if self.trust or scope['path'].startswith('/api') else '')})
                if scope['path'].startswith('/api'):
                    route = getattr(scope.get('route'), 'path', 'boundary')
                    status = message['status']
                    # Only framework route templates, never request bodies, identifiers or headers.
                    logging.getLogger('omni.operations').log(
                        logging.WARNING if status == 429 or status >= 500 else logging.INFO,
                        'request=%s endpoint=%s status=%d response_start_ms=%d',
                        correlation, route, status, (time.monotonic()-start_time)*1000)
            await send(message)

        async def reject(code):
            await error(code)(scope, receive, secured)

        try:
            req = Request(scope)
            if scope['path'].startswith('/api'):
                if scope['query_string'] or req.headers.get('content-encoding'):
                    return await reject(400)
                if self.trust and req.headers.getlist('host') != [self.trust.origin[8:]]:
                    return await reject(400)
                now = time.monotonic()
                for queue, cap in [(self.requests, 240), (self.logins, 20)]:
                    if queue is self.logins and (req.method != 'POST' or scope['path'] != '/api/session'):
                        continue
                    while queue and now - queue[0] > 60:
                        queue.popleft()
                    if len(queue) >= cap:
                        return await reject(429)
                    queue.append(now)
                if req.method not in ('GET', 'HEAD'):
                    if not self.trust:
                        return await reject(503)
                    if (req.headers.getlist('origin') != [self.trust.origin]
                            or req.headers.get('sec-fetch-site', 'same-origin') != 'same-origin'
                            or req.headers.get('x-omni-request') != '1'):
                        return await reject(403)
                    if req.headers.get('content-type') != 'application/json':
                        return await reject(415)
                    body = bytearray()
                    try:
                        async with asyncio.timeout(5):
                            async for chunk in Request(scope, receive).stream():
                                limit = 16384 if scope['path'].startswith('/api/passkeys/') else 4096
                                if len(body) + len(chunk) > limit:
                                    return await reject(413)
                                body.extend(chunk)
                    except TimeoutError:
                        return await reject(408)

                    # Reject ambiguous input before framework parsing. Never log raw contact data.
                    if scope['path'] in self.strict_json_paths:
                        try:
                            json.loads(body.decode('utf-8'), object_pairs_hook=unique_object,
                                       parse_constant=invalid_constant)
                        except (ValueError, RecursionError):
                            return await reject(422)

                    async def replay():
                        return {'type': 'http.request', 'body': bytes(body), 'more_body': False}
                    receive = replay
                if isinstance(self.trust, managed.ManagedTrust) and scope['path'] != '/api/health/live':
                    if not getattr(self.app.state, 'serving', False) or self.active >= 4:
                        return await reject(503)
                    self.active += 1
                    try:
                        # Readiness performs its own admission check before querying either pool.
                        if scope['path'] != '/api/health/ready' and not await managed.admitted(self.trust):
                            return await reject(503)
                        if not self.app.state.serving:
                            return await reject(503)
                        async with asyncio.timeout(12):
                            return await self.app(scope, receive, secured)
                    except TimeoutError:
                        if not started:
                            return await reject(503)
                        raise
                    finally:
                        self.active -= 1
            return await self.app(scope, receive, secured)
        except Exception:
            # Starlette may re-raise after emitting its neutral 500 response.
            if not started:
                return await reject(500)


def verified(raw, trust, audience='omniflow-session'):
    try:
        claims = jwt.decode(raw, trust.public_key, algorithms=['EdDSA'], issuer=trust.issuer,
                            audience=audience, options={'strict_aud': True, 'require': [
                                'sub', 'iat', 'exp', 'jti', 'auth_time', 'workspace', 'amr', 'email_verified']})
        now = time.time()
        if (claims['email_verified'] is not True or not isinstance(claims['amr'], list)
                or 'mfa' not in claims['amr'] or any(type(claims[k]) is not int for k in ('iat','auth_time','exp'))
                or not now - 120 <= claims['auth_time'] <= claims['iat'] <= now
                or claims['exp'] - claims['iat'] > 120):
            raise ValueError()
        return (UUID(claims['workspace']), UUID(claims['sub']), UUID(claims['jti']),
                datetime.fromtimestamp(claims['auth_time'], UTC))
    except (jwt.InvalidTokenError, OverflowError, ValueError, TypeError, AttributeError, KeyError):
        raise HTTPException(401) from None


@asynccontextmanager
async def transaction(request, *, logout=False, read_only=False):
    token = request.cookies.get(COOKIE, '')
    runtime = getattr(request.app.state, 'runtime', None)
    if runtime is None or not re.fullmatch(r'[A-Za-z0-9_-]{43}', token):
        raise HTTPException(401)
    async with runtime.acquire(timeout=2) as db, db.transaction(readonly=read_only):
        await db.execute("SELECT set_config('omni.session',$1,true)", hashlib.sha256(token.encode()).hexdigest())
        if not logout and request.method in ('POST','PUT'):
            # Directory cursors travel in a request body, but reads must not extend idle time.
            context = await db.fetchval('SELECT view_id FROM crm.principal()' if read_only
                                        else 'SELECT crm.touch()')
            if not context:
                raise HTTPException(401)
            if request.headers.getlist('x-omni-context') != [str(context)]:
                raise HTTPException(409)
        if not logout and getattr(request.app.state, 'local_policy', None):
            await request.app.state.local_policy.authorize(db, request, read_only)
        yield db


# Evaluate the role and report functions in one statement snapshot. Keep
# disallowed projections absent from the response, not present as nulls.
WORKSPACE_SNAPSHOT = """
    WITH viewer AS MATERIALIZED (
        SELECT capability, fresh, view_id,
               capability IN ('workspace_owner','admin','sales_agent') OR crm.has_scope() AS pipeline_access
        FROM crm.principal()
    )
    SELECT name, accent, zone, version, capability, fresh, view_id, now() AS as_of,
           CASE WHEN capability IN ('workspace_owner','admin') THEN crm.workspace_controls() END AS controls,
           CASE WHEN pipeline_access AND capability <> 'readonly' THEN crm.intake_report() END AS intake,
           CASE WHEN pipeline_access AND capability IN ('workspace_owner','admin','supervisor')
                THEN crm.sales_choices() END AS agents,
           CASE WHEN pipeline_access AND capability <> 'readonly' THEN crm.analytics() END AS analytics,
           CASE WHEN pipeline_access THEN
                (SELECT coalesce(jsonb_object_agg(stage,total), '{}'::jsonb) FROM crm.pipeline())
           END AS pipeline
    FROM crm.profile CROSS JOIN viewer
"""


def install_workspace(api):
    @api.get('/api/workspace')
    async def workspace(request: Request):
        async with transaction(request, read_only=True) as db:
            row = await db.fetchrow(WORKSPACE_SNAPSHOT)
            if not row:
                raise HTTPException(401)
            result = dict(row)
            for key in ('controls','intake','agents','analytics','pipeline'):
                value = result.pop(key)
                if value is not None:
                    result[key] = json.loads(value)
            for key, table in (('events','activity'), ('devices','devices'), ('summary','summary')):
                result[key] = [dict(r) for r in await db.fetch(f'SELECT * FROM crm.{table}()')]
            if getattr(api.state, 'local_policy', None):
                api.state.local_policy.project(request, result)
            # A separate live check must still catch revocation during the reads.
            if not await db.fetchval('SELECT EXISTS(SELECT FROM crm.principal())'):
                raise HTTPException(401)
            return result

    @api.put('/api/workspace')
    async def change(request: Request, profile: Profile):
        async with transaction(request) as db:
            if not await db.fetchval("SELECT fresh AND capability='workspace_owner' FROM crm.principal()"):
                raise HTTPException(403)
            version = await db.fetchval('''UPDATE crm.profile SET name=$1, accent=$2, zone=$3
                                           WHERE version=$4 RETURNING version''',
                                        profile.name, profile.accent, profile.zone, profile.version)
            if not version:
                raise HTTPException(409)
            return {'version': version}


@asynccontextmanager
async def local_pools(trust: Trust):
    options = dict(host=str(trust.socket), database='postgres', min_size=1, max_size=4,
                   timeout=3, command_timeout=3, statement_cache_size=0, ssl=False,
                   server_settings={'statement_timeout': '2000', 'lock_timeout': '750',
                                    'idle_in_transaction_session_timeout': '3000'})
    async with asyncpg.create_pool(user='of_api', **options) as runtime, \
            asyncpg.create_pool(user='of_identity', **options) as issuer:
        yield runtime, issuer


def create(trust: Trust | managed.ManagedTrust | None = None, static: Path | None = None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.serving = False
        if trust is None:
            yield
            return
        pools = managed.connect(trust) if isinstance(trust, managed.ManagedTrust) else local_pools(trust)
        async with pools as (runtime, issuer):
            app.state.runtime, app.state.issuer = runtime, issuer
            app.state.serving = True
            try:
                yield
            finally:
                app.state.serving = False
                app.state.runtime = app.state.issuer = None

    api = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None,
                  redirect_slashes=False)

    @api.exception_handler(managed.DatabaseUnavailable)
    @api.exception_handler(asyncpg.PostgresConnectionError)
    @api.exception_handler(asyncpg.TooManyConnectionsError)
    @api.exception_handler(asyncpg.ReadOnlySQLTransactionError)
    @api.exception_handler(asyncpg.DiskFullError)
    @api.exception_handler(TimeoutError)
    async def unavailable(_, exc):
        return error(503)

    @api.exception_handler(asyncpg.PostgresError)
    async def database_error(_, exc):
        return error({'P4100':429,'P4101':409}.get(exc.sqlstate,500))

    @api.exception_handler(Exception)
    @api.exception_handler(RequestValidationError)
    @api.exception_handler(StarletteError)
    async def neutral(_, exc):
        return error(exc.status_code if isinstance(exc, StarletteError) else
                     422 if isinstance(exc, RequestValidationError) else 500)

    def attach(response, secret):
        response.set_cookie(COOKIE, secret, max_age=3300, httponly=True, secure=True, samesite='strict')

    async def exchange(request, response, audience, profile=None):
        await access.admit(api,'exchange')
        auth = request.headers.getlist('authorization')
        if len(auth) != 1 or len(auth[0]) > 4096 or not auth[0].startswith('Bearer '):
            raise HTTPException(401)
        policy = getattr(api.state, 'local_policy', None)
        if policy:
            tenant, subject, nonce, when = policy.check_exchange(request, trust, audience)
        else:
            tenant, subject, nonce, when = verified(auth[0][7:], trust, audience)
        secret = secrets.token_urlsafe(32)
        if isinstance(trust, managed.ManagedTrust):
            try:
                async with asyncio.timeout(1):
                    authorized = await trust.authorize_exchange(tenant, subject, nonce, audience)
            except Exception:
                raise HTTPException(503) from None
            if authorized is not True:
                raise HTTPException(401)
            # A delayed authorization must not extend the proof lifetime.
            verified(auth[0][7:], trust, audience)
        async with api.state.issuer.acquire(timeout=2) as db, db.transaction():
            if policy:
                await policy.exchange(db, request, tenant, subject, audience)
            if profile is not None:
                if profile.version != 1 or not await db.fetchval('SELECT crm.provision($1,$2,$3,$4,$5)',
                        tenant, subject, profile.name, profile.accent, profile.zone):
                    raise HTTPException(409)
            if audience == 'omniflow-join':
                if not await db.fetchval('SELECT crm.accept_invite($1,$2)',tenant,subject):
                    raise HTTPException(403)
            ok = await db.fetchval("SELECT crm.issue($1,$2,$3,$4,$5,now()+interval '55 minutes')",
                                   tenant, subject, nonce, access.digest(secret), when)
            if not ok:
                raise HTTPException(401)
        attach(response, secret)

    @api.post('/api/session', status_code=204)
    async def start(request: Request, response: Response):
        await exchange(request,response,'omniflow-session')

    @api.post('/api/organizations', status_code=204)
    async def provision(request: Request, response: Response, profile: Profile):
        await exchange(request,response,'omniflow-provision',profile)

    @api.post('/api/invitations/accept', status_code=204)
    async def accept(request: Request,response: Response):
        await exchange(request,response,'omniflow-join')

    @api.delete('/api/session', status_code=204)
    async def logout(request: Request, response: Response):
        async with transaction(request, logout=True) as db:
            await db.execute('SELECT crm.end_session()')
        response.delete_cookie(COOKIE, secure=True, httponly=True, samesite='strict')

    install_workspace(api)

    @api.get('/api/health/live')
    async def live():
        return {'live': True}

    @api.get('/api/health/ready')
    async def ready():
        ok = bool(trust and getattr(api.state, 'serving', False) and
                  await managed.dependencies_ready(trust, api.state.runtime, api.state.issuer))
        return JSONResponse({'ready': ok}, status_code=200 if ok else 503)

    @api.get('/api/status')
    async def status():
        if getattr(api.state, 'local_policy', None):
            return {'identity': 'configured', 'activation': True}
        return {'identity': 'configured' if trust else 'unavailable'}

    if trust:
        access.install(api, trust, transaction, attach)
        product.install(api, transaction)
    if static:
        api.mount('/', StaticFiles(directory=static, html=True))
    return Boundary(api, trust)


# Public preview serves only compiled assets and a locked shell. No implicit issuer or database.
app = create(static=Path(os.environ['OMNI_WEB_DIST']) if 'OMNI_WEB_DIST' in os.environ else None)

"""Standalone synthetic V25 ASGI factory. No listener, CRM mount or default identity."""
import asyncio
from contextlib import asynccontextmanager, suppress
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
from typing import Literal
from uuid import UUID

import asyncpg
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from foundation import Boundary, Trust, error, verified

ORIGIN = 'https://operator.test'
COOKIE = '__Host-omni-case'


class Exchange(BaseModel):
    model_config = ConfigDict(extra='forbid')
    ticket: UUID


class Action(BaseModel):
    model_config = ConfigDict(extra='forbid')
    command: Literal['state','request','approve','deny','read','end']
    view: UUID | None = None
    revision: int | None = Field(default=None, strict=True, ge=1, le=2147483647)


async def restricted(db):
    if not await db.fetchval('''SELECT current_user=session_user AND rolname IN ('of_case_api','of_case_auth')
        AND NOT (rolsuper OR rolbypassrls OR rolcreatedb OR rolcreaterole OR rolreplication OR rolinherit)
        AND NOT EXISTS(SELECT FROM pg_auth_members WHERE member=pg_roles.oid)
        AND inet_server_addr() IS NULL AND current_setting('listen_addresses')=''
        AND NOT has_schema_privilege(current_user,'private','USAGE')
        AND NOT has_schema_privilege(current_user,'crm','USAGE')
        AND NOT has_function_privilege(current_user,'casework.act_internal(bytea,uuid,int,text)','EXECUTE')
        AND NOT has_function_privilege(current_user,'casework.bind_internal(uuid,uuid,uuid,uuid,bytea,timestamptz)','EXECUTE')
        AND has_function_privilege(current_user,'casework.act(bytea,uuid,int,text)','EXECUTE')=(rolname='of_case_api')
        AND has_function_privilege(current_user,'casework.bind_case(uuid,uuid,uuid,uuid,bytea,timestamptz)','EXECUTE')
            =(rolname='of_case_auth') FROM pg_roles WHERE rolname=current_user'''):
        raise PermissionError('Case service role unavailable')


async def sweep(pool):
    while True:
        # No reliance on this timer for authorization. A failed sweep stops
        # new service requests; restart reconciles overdue rows in batches.
        await pool.fetchval('SELECT casework.expire_cases()', timeout=3)
        await asyncio.sleep(1)


def create(trust: Trust, static: Path | None = None):
    root = trust.socket.resolve(strict=True)
    if (trust.origin != ORIGIN or trust.issuer != 'local-case-mfa' or os.geteuid()==0
            or root.parent != Path('/tmp') or not root.name.startswith('of-pg-')
            or root.stat().st_uid != os.geteuid() or root.stat().st_mode & 0o077):
        raise ValueError('Isolated operator environment required')

    @asynccontextmanager
    async def lifespan(app):
        options = dict(host=str(root), port=5432, database='postgres', password='', ssl=False,
                       min_size=1, timeout=2, command_timeout=3, init=restricted, statement_cache_size=0,
                       server_settings={'statement_timeout':'2000','lock_timeout':'750'})
        async with asyncpg.create_pool(user='of_case_api',max_size=3,**options) as api, \
                asyncpg.create_pool(user='of_case_auth',max_size=1,**options) as auth:
            app.state.api, app.state.auth = api, auth
            task = app.state.clock = asyncio.create_task(sweep(api))
            try:
                yield
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)

    @app.exception_handler(RequestValidationError)
    async def invalid(_, exc):
        return error(422)

    @app.exception_handler(asyncpg.PostgresError)
    @app.exception_handler(TimeoutError)
    async def unavailable(_, exc):
        return error(503)

    @app.post('/api/session',status_code=204)
    async def session(request: Request, response: Response, body: Exchange):
        # A separate trusted adapter supplies a one-use MFA assertion. No
        # operator picker, token entry, caller-selected actor or tenant.
        headers = request.headers.getlist('authorization')
        if len(headers)!=1 or not headers[0].startswith('Bearer ') or len(headers[0])>4096:
            raise HTTPException(401)
        tenant,actor,nonce,proof = verified(headers[0][7:],trust,'omniflow-case:'+str(body.ticket))
        token = secrets.token_urlsafe(32)
        if app.state.clock.done() or not await app.state.auth.fetchval(
                'SELECT casework.bind_case($1,$2,$3,$4,$5,$6)',tenant,body.ticket,actor,nonce,
                hashlib.sha256(token.encode()).digest(),proof,timeout=3):
            raise HTTPException(401)
        response.set_cookie(COOKIE,token,secure=True,httponly=True,samesite='strict',max_age=1800)

    @app.post('/api/case')
    async def act(request: Request, body: Action):
        token = request.cookies.get(COOKIE,'')
        if not re.fullmatch(r'[A-Za-z0-9_-]{43}',token):
            raise HTTPException(401)
        if app.state.clock.done():
            raise HTTPException(503)
        raw = await app.state.api.fetchval('SELECT casework.act($1,$2,$3,$4)',
            hashlib.sha256(token.encode()).digest(),body.view,body.revision,body.command,timeout=3)
        if not raw:
            raise HTTPException(401)
        data = json.loads(raw)
        if data.get('conflict'):
            raise HTTPException(409)
        return data

    if static is not None:
        app.mount('/',StaticFiles(directory=static,html=True))
    return Boundary(app,trust)

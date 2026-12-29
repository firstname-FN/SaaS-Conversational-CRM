"""Explicit managed transport. No environment discovery, DDL or ambient credentials."""
import asyncio
import logging
import re
import time
import ssl
import tomllib
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal
from uuid import UUID

import asyncpg
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pydantic import BaseModel, ConfigDict, Field, model_validator

DNS = r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9][a-z0-9-]{0,62}'
ROLES = ('of_api', 'of_identity')


# Conservative sandbox ceilings in bytes, counts, CPU seconds and GB-seconds.
# Separate counters are never pooled. A trusted collector must include other workloads.
LIMITS = {
    'project_db': 500_000_000, 'organization_db': 500_000_000, 'average_db': 500_000_000,
    'disk': 2_000_000_000, 'uncached': 5_000_000_000, 'cached': 5_000_000_000,
    'files': 1_000_000_000, 'active_users': 50_000,
    'transfer': 100_000_000_000, 'origin_transfer': 10_000_000_000,
    'cdn_requests': 1_000_000, 'invocations': 1_000_000,
    'cpu_seconds': 14_400, 'memory_gb_seconds': 360 * 3600,
}


@dataclass(frozen=True)
class Usage:
    observed: int
    counters: dict[str, int]

    def decision(self):
        if (type(self.observed) is not int or not 0 <= time.time() - self.observed <= 60
                or not isinstance(self.counters, dict) or self.counters.keys() != LIMITS.keys()):
            return 'stop'
        review = False
        for key, limit in LIMITS.items():
            used = self.counters[key]
            if type(used) is not int or used < 0 or 5 * used >= 4 * limit:
                return 'stop'
            review |= 2 * used >= limit
        return 'review' if review else 'allow'


class Settings(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, frozen=True, hide_input_in_errors=True)
    environment: Literal['sandbox']
    origin: str
    assertion_issuer: str
    provider_issuer: str
    db_host: str
    db_port: int = Field(ge=1, le=65535)
    database: str = Field(pattern=r'^[a-z][a-z0-9_]{0,62}$')
    transport: Literal['direct', 'session']
    project_suffix: str = Field(pattern=r'^[a-z0-9]{0,63}$')
    pool_max: int = Field(ge=1, le=1)  # one connection per role and event loop
    peak_processes: int = Field(ge=1, le=2)
    client_budget: int = Field(ge=4, le=4)

    @model_validator(mode='after')
    def check_contract(self):
        for value in (self.origin, self.assertion_issuer, self.provider_issuer.removesuffix('/auth/v1')):
            if not value.startswith('https://') or not re.fullmatch(DNS, value[8:]):
                raise ValueError('Expected canonical HTTPS origin')
        if not self.provider_issuer.endswith('/auth/v1') or self.assertion_issuer == self.provider_issuer:
            raise ValueError('Expected distinct provider and application issuers')
        if not re.fullmatch(DNS, self.db_host):
            raise ValueError('Expected a single database host')
        if (self.transport == 'session') != bool(self.project_suffix):
            raise ValueError('Only session mode requires a project suffix')
        if 2 * self.pool_max * self.peak_processes > self.client_budget:
            raise ValueError('Insufficient client budget for peak process count')
        return self

    @classmethod
    def load(cls, path: Path):
        with path.open('rb') as stream:
            return cls.model_validate(tomllib.load(stream))


@dataclass(frozen=True)
class ManagedTrust:
    settings: Settings
    public_key: Ed25519PublicKey
    ca_file: Path
    password_for: Callable[[str], Awaitable[str]] = field(repr=False)
    controls_ready: Callable[[], Awaitable[bool]] = field(repr=False)
    usage: Callable[[], Awaitable[Usage]] = field(repr=False)
    authorize_exchange: Callable[[UUID, UUID, UUID, str], Awaitable[bool]] = field(repr=False)

    def __post_init__(self):
        if not isinstance(self.public_key, Ed25519PublicKey) or not self.ca_file.is_absolute():
            raise ValueError('Require pinned assertion key and explicit CA file')
        if not all(map(callable, (self.password_for, self.controls_ready, self.usage, self.authorize_exchange))):
            raise ValueError('Require workload bindings and control checks')

    @property
    def origin(self):
        return self.settings.origin

    @property
    def issuer(self):
        return self.settings.assertion_issuer

    def options(self, role):
        cfg = self.settings
        if role not in ROLES or any(name.removesuffix('/auth/v1').endswith('.invalid') for name in
                                    (cfg.db_host, cfg.origin, cfg.provider_issuer, cfg.assertion_issuer)):
            raise ValueError('Unbound sandbox configuration')
        context = ssl.create_default_context(cafile=str(self.ca_file))
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.hostname_checks_common_name = False

        async def password():
            value = await self.password_for(role)
            if not isinstance(value, str) or not value:
                raise RuntimeError('Missing database binding')
            return value

        async def validate(db):
            await check_connection(db, role, True)

        return dict(init=validate, max_inactive_connection_lifetime=15, host=cfg.db_host, port=cfg.db_port, database=cfg.database,
                    user=role + ('.' + cfg.project_suffix if cfg.project_suffix else ''),
                    password=password, ssl=context, min_size=1, max_size=cfg.pool_max,
                    timeout=3, command_timeout=3, statement_cache_size=0,
                    server_settings={'statement_timeout': '2000', 'lock_timeout': '750',
                                     'idle_in_transaction_session_timeout': '3000'})


async def admitted(trust: ManagedTrust):
    # Read a bounded, external snapshot, never in a database transaction.
    try:
        async with asyncio.timeout(0.5):
            if await trust.controls_ready() is not True:
                return False
            usage = await trust.usage()
            decision = usage.decision() if isinstance(usage, Usage) else 'stop'
            if decision == 'review':
                logging.getLogger('omni.operations').warning('sandbox capacity review required')
            return decision in ('allow', 'review')
    except Exception:
        return False


class DatabaseUnavailable(RuntimeError):
    """Refuse a changed binding before lending it to a request."""


async def check_connection(db, role, managed):
    ok = await db.fetchval('''SELECT current_user=$1 AND session_user=current_user
        AND NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication OR rolinherit)
        AND NOT EXISTS (SELECT FROM pg_auth_members WHERE member=pg_roles.oid)
        AND NOT has_schema_privilege(current_user, 'private', 'USAGE')
        AND has_table_privilege(current_user,'crm.profile','SELECT') = ($1='of_api')
        AND has_function_privilege(current_user,
          'crm.issue(uuid,uuid,uuid,bytea,timestamptz,timestamptz)','EXECUTE') = ($1='of_identity')
        AND (SELECT relrowsecurity AND relforcerowsecurity FROM pg_class WHERE oid='crm.profile'::regclass)
        AND (SELECT count(*)=5 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
             WHERE n.nspname='private' AND c.relname IN ('contacts','enquiries','clients','console_log','client_refs')
             AND relrowsecurity AND relforcerowsecurity)
        AND has_function_privilege(current_user,'crm.pipeline()','EXECUTE') = ($1='of_api')
        AND NOT has_function_privilege(current_user,'crm.release_hold(uuid,uuid)','EXECUTE')
        AND NOT has_function_privilege(current_user,'crm.confirm_policy(uuid,uuid,text,integer)','EXECUTE')
        AND NOT has_function_privilege(current_user,'crm.claim_work()','EXECUTE')
        AND NOT has_function_privilege(current_user,'crm.run_work(uuid,uuid,text,integer)','EXECUTE')
        AND NOT has_function_privilege(current_user,'crm.review_work(uuid,uuid,integer,text)','EXECUTE')
        AND NOT has_function_privilege(current_user,'crm.work_report(uuid,uuid)','EXECUTE')
        AND NOT has_function_privilege(current_user,'crm.platform_summary(uuid)','EXECUTE')
        AND has_function_privilege(current_user,'crm.delete_key(uuid,int)','EXECUTE') = ($1='of_api')
        AND has_function_privilege(current_user,'crm.prepare_export(text[])','EXECUTE') = ($1='of_api')
        AND has_function_privilege(current_user,'crm.activate_client(text,text,text,text,int)','EXECUTE') = ($1='of_api')
        AND has_function_privilege(current_user,'crm.console_state()','EXECUTE') = ($1='of_api')
        AND has_function_privilege(current_user,'crm.contact_detail(text)','EXECUTE') = ($1='of_api')
        AND current_setting('transaction_read_only')='off'
        AND (NOT $2::boolean OR rolconnlimit=2)
        FROM pg_roles WHERE rolname=current_user''', role, managed)
    if not ok or (managed and await db.fetchval('SELECT crm.revision()') != 'managed-v9'):
        raise DatabaseUnavailable('Incompatible database')


async def dependencies_ready(trust, runtime, issuer):
    managed = isinstance(trust, ManagedTrust)
    try:
        async with asyncio.timeout(5):
            if managed and not await admitted(trust):
                return False
            for pool, role in zip((runtime, issuer), ROLES):
                async with pool.acquire(timeout=2) as db:
                    await check_connection(db, role, managed)
            return True
    except Exception:
        return False


@asynccontextmanager
async def connect(trust: ManagedTrust):
    pools = []
    try:
        try:
            # Role connection limits bound direct PostgreSQL logins, not pooler clients.
            if trust.settings.transport != 'direct' or not await admitted(trust):
                raise RuntimeError
            for role in ROLES:
                pools.append(await asyncpg.create_pool(**trust.options(role)))
            if not await dependencies_ready(trust, *pools):
                raise RuntimeError
        except Exception:
            raise RuntimeError('Managed startup refused') from None
        yield tuple(pools)
    finally:
        # The ASGI server drains requests before lifespan shutdown. Never wait for a
        # lease here; PostgreSQL rolls back uncommitted transactions on disconnect.
        for pool in pools:
            pool.terminate()

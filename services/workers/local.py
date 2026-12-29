"""Bounded local PostgreSQL consumers. No provider adapters or public listener."""
import argparse
import asyncio
from collections import Counter
import json
import os
from pathlib import Path
from types import MappingProxyType

import asyncpg


async def connect(socket):
    root = Path(socket).resolve(strict=True)
    if (root.parent != Path('/tmp') or not root.name.startswith('of-pg-') or os.geteuid() == 0
            or root.stat().st_uid != os.geteuid() or root.stat().st_mode & 0o077):
        raise PermissionError()
    # Dedicated, non-pooled peer connection. Cache only a bounded set of query
    # plans, never results. Empty password prevents fallback to user files.
    db = await asyncpg.connect(host=str(root), port=5432, database='postgres', user='of_worker',
                               ssl=False, password='', timeout=2, command_timeout=4, statement_cache_size=8,
                               server_settings={'statement_timeout':'3000', 'lock_timeout':'750',
                                                'idle_in_transaction_session_timeout':'3000'})
    try:
        await verify(db)
    except BaseException:
        db.terminate()
        raise
    return db


async def verify(db):
    allowed = await db.fetchval('''SELECT session_user='of_worker' AND current_user=session_user
        AND inet_server_addr() IS NULL AND current_setting('listen_addresses')=''
        AND NOT (rolsuper OR rolbypassrls OR rolcreatedb OR rolcreaterole OR rolreplication OR rolinherit)
        AND rolconnlimit=2 AND NOT EXISTS(SELECT FROM pg_auth_members WHERE member=pg_roles.oid)
        AND NOT EXISTS(SELECT FROM pg_proc p JOIN pg_namespace n ON p.pronamespace=n.oid
            WHERE n.nspname='crm' AND has_function_privilege(current_user,p.oid,'EXECUTE')
            AND p.oid NOT IN ('crm.queue_registry()'::regprocedure, 'crm.claim_work()'::regprocedure,
                             'crm.run_work(uuid,uuid,text,integer)'::regprocedure))
        AND NOT has_schema_privilege(current_user,'private','USAGE')
        AND NOT has_table_privilege(current_user,'crm.profile','SELECT')
        AND NOT has_function_privilege(current_user,'crm.platform_summary(uuid)','EXECUTE')
        AND NOT has_function_privilege(current_user,'crm.review_work(uuid,uuid,integer,text)','EXECUTE')
        AND NOT has_function_privilege(current_user,'crm.issue(uuid,uuid,uuid,bytea,timestamptz,timestamptz)','EXECUTE')
        AND has_function_privilege(current_user,'crm.claim_work()','EXECUTE')
        AND has_function_privilege(current_user,'crm.run_work(uuid,uuid,text,integer)','EXECUTE')
        FROM pg_roles WHERE rolname=current_user''')
    if not allowed:
        raise PermissionError()
    registry = await db.fetchval('SELECT crm.queue_registry()')
    if sorted(registry) != sorted(HANDLERS):
        raise RuntimeError('Queue registry mismatch')


async def transition(db, claim, operation, retry_after=0):
    # Each call commits independently, including receipt before acknowledgment.
    if db.is_in_transaction():
        raise RuntimeError('Outer transaction forbidden')
    return await db.fetchval('SELECT crm.run_work($1,$2,$3,$4)', claim['job'], claim['fence'],
                             operation, retry_after)


async def forward(db, claim):
    result = await transition(db, claim, 'receive')
    if result in ('received', 'duplicate'):
        return await transition(db, claim, 'ack')
    return result


async def project(db, claim):
    return await transition(db, claim, 'project')


HANDLERS = MappingProxyType({'outbox.v1': forward, 'inbox.v1': project})


async def once(db):
    if db.is_in_transaction():
        raise RuntimeError('Outer transaction forbidden')
    claim = await db.fetchrow('SELECT * FROM crm.claim_work()')
    if not claim:
        return None
    if not claim['fence']:
        return 'maintenance'
    handler = HANDLERS.get(claim['queue_name'])
    if handler is None:
        return await transition(db, claim, 'reject')
    try:
        result = await handler(db, claim)
    except (asyncpg.SerializationError, asyncpg.DeadlockDetectedError, asyncpg.LockNotAvailableError,
            asyncpg.QueryCanceledError):
        return await transition(db, claim, 'retry')
    except asyncpg.IntegrityConstraintViolationError:
        return await transition(db, claim, 'reject')
    # Unknown commit or connection loss: do not assume failure. Leave the lease
    # for durable reconciliation. Never put identifiers or raw errors in logs.
    if result not in ('done', 'dead', 'cancelled', 'stale'):
        raise RuntimeError('Unrecognized worker response')
    return result


async def consume(db, limit, polls):
    counts = Counter()
    for _ in range(limit):
        result = await once(db)
        if result is None:
            if not polls:
                break
            await asyncio.sleep(1)
            polls -= 1
        else:
            counts[result] += 1
    return dict(counts)


async def main(args):
    if not 1 <= args.limit <= 1000 or not 0 <= args.polls <= 300:
        raise ValueError()
    for name in list(os.environ):
        if name.startswith('PG'):
            del os.environ[name]
    db = await connect(args.socket)
    try:
        print(json.dumps(await consume(db, args.limit, args.polls), sort_keys=True))
    finally:
        await db.close(timeout=2)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('socket', type=Path)
    parser.add_argument('--limit', type=int, default=100, help='Maximum iterations including idle polls')
    parser.add_argument('--polls', type=int, default=0, help='Maximum one-second idle waits')
    try:
        asyncio.run(main(parser.parse_args()))
    except Exception:
        raise SystemExit('Worker stopped. Reconcile durable state before resuming.') from None

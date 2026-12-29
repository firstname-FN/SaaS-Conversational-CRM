"""Local operations terminal. Never distributed with either application archive."""
import argparse
import asyncio
import json
import os
import pwd
from pathlib import Path
from uuid import UUID

import asyncpg


def queue_signals(report):
    """Operator triage only. Never change state or grant replay authority."""
    signals = set()
    if report['suspended']:
        signals.add('workspace-suspended')
    for row in report['queues']:
        if row['state'] == 'dead':
            signals.add('dead-letter')
        if row['overdue_leases']:
            signals.add('lease-overdue')
        if row['state'] in ('pending','leased'):
            if row['oldest_seconds'] >= 30:
                signals.add('age-review')
            if row['oldest_seconds'] >= 300:
                signals.add('backlog-escalate')
    return sorted(signals)


async def operate(db, workspace, action, plan=None, limit=None, ticket=None, revision=None):
    # Dedicated peer identity, never SET ROLE from a customer or a superuser session.
    if not await db.fetchval('''SELECT current_user=session_user AND rolcanlogin AND
            NOT (rolsuper OR rolbypassrls OR rolcreatedb OR rolcreaterole OR rolreplication)
            AND pg_has_role(current_user,'of_operator','USAGE')
            AND NOT has_schema_privilege(current_user,'private','USAGE')
            AND NOT EXISTS (SELECT FROM pg_auth_members WHERE member=pg_roles.oid
                AND (roleid<>'of_operator'::regrole OR admin_option))
            AND NOT has_table_privilege(current_user,'crm.profile','SELECT')
            AND NOT has_function_privilege(current_user,'crm.issue(uuid,uuid,uuid,bytea,timestamptz,timestamptz)','EXECUTE')
            AND NOT has_function_privilege(current_user,'crm.console_state()','EXECUTE')
            AND current_setting('listen_addresses')='' AND inet_server_addr() IS NULL
            FROM pg_roles WHERE rolname=session_user'''):
        raise PermissionError()
    if action == 'queues':
        raw = await db.fetchval('SELECT crm.work_report($1,$2)', workspace, ticket)
        if not raw:
            raise ValueError()
        report = json.loads(raw)
        report['signals'] = queue_signals(report)
        return report
    if action in ('request-replay', 'approve-replay'):
        if not ticket or not revision or not await db.fetchval(
                'SELECT crm.review_work($1,$2,$3,$4)', workspace, ticket, revision, action.split('-')[0]):
            raise ValueError()
        return {'review':action, 'ticket':str(ticket), 'revision':revision+1}
    if action == 'show':
        raw = await db.fetchval('SELECT crm.platform_summary($1)', workspace)
        if not raw:
            raise ValueError()
        result = json.loads(raw)
        budget = result['budget']
        if budget:
            budget['reconciled'] = budget['held'] == budget['journal_net']
        return result
    if plan not in ('starter', 'team') or not 1 <= limit <= (100 if plan == 'starter' else 1000):
        raise ValueError()
    if action == 'propose':
        receipt = await db.fetchval('SELECT crm.propose_policy($1,$2,$3)', workspace, plan, limit)
        if receipt:
            return {'pending':str(receipt)}
    elif action == 'confirm' and ticket:
        if await db.fetchval('SELECT crm.confirm_policy($1,$2,$3,$4)', ticket, workspace, plan, limit):
            return {'confirmed':str(ticket)}
    raise ValueError()


async def main(args):
    root = args.socket.resolve(strict=True)
    if (root.parent != Path('/tmp') or not root.name.startswith('of-pg-') or os.geteuid() == 0
            or root.stat().st_uid != os.geteuid() or root.stat().st_mode & 0o077):
        raise PermissionError()
    for name in list(os.environ):
        if name.startswith('PG'):
            del os.environ[name]
    db = await asyncpg.connect(host=str(root), database='postgres', user=pwd.getpwuid(os.geteuid()).pw_name,
                               port=5432, ssl=False, timeout=2, command_timeout=3)
    try:
        result = await operate(db, args.workspace, args.action, args.plan, args.limit, args.ticket, args.revision)
        print(json.dumps(result, indent=2))
    finally:
        await db.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('socket', type=Path)
    parser.add_argument('workspace', type=UUID)
    parser.add_argument('action', choices=['show', 'propose', 'confirm', 'queues', 'request-replay', 'approve-replay'])
    parser.add_argument('--plan', choices=['starter','team'])
    parser.add_argument('--limit', type=int)
    parser.add_argument('--ticket', type=UUID, help='Queue page cursor or exact review ticket')
    parser.add_argument('--revision', type=int)
    try:
        asyncio.run(main(parser.parse_args()))
    except Exception:
        raise SystemExit('Operation not confirmed. Reconcile with a separate authorized read.') from None

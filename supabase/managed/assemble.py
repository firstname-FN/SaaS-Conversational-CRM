"""Pure offline assembly. No database driver, discovery, credentials or execution."""
from hashlib import sha256
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / 'migrations'
# Only reviewed bodies are reused. Reject any drift rather than guessing at new DDL.
PARTS = (
    ('001_foundation.sql', 'f321328bc80b67dde40f81a1cd2befeca62580de7e0c36c9ae26015a45c66a62',
     'CREATE TYPE private.member_role'),
    ('002_access.sql', '5befe78559cdba13b25fdb19f2dad4dc538a789ad7de0afa1a274ad90b5aa7fa',
     'ALTER TABLE private.events DROP CONSTRAINT'),
    ('003_enquiries.sql', '9b9fb70ee471384b702b5923e6823fe65df494868295debb01e5ebbf5aaa6bd7',
     'CREATE TABLE private.contacts'),
    ('004_product.sql', 'e3091a4799f82c4aeb63e06b8102b75c6569743740e59e185b99669edf3e757a',
     'ALTER TABLE private.tenants ADD COLUMN plan'),
    ('005_workspace.sql', 'c206076cf92915ad7fd408f4cb70ac09171bccd1f1701a34f0b08015ab43a047', 'ALTER TABLE private.tenants ADD COLUMN agency_label'),
    ('006_events.sql', 'db80c2e8517144e4779403ccba921a24e4cc93a426b6954318f40acc04f5053a', 'ALTER TABLE private.tenants ADD COLUMN last_claim'),
    ('008_profile_color.sql', '857b7391ac0e34c66957b2d7aca91fad95260a71cc2358db2c0c79528cc89667', 'ALTER TABLE crm.profile'),
    ('009_key_retirement.sql', '23a077fca780c5fd92d2178ed6c94db91294f296fd7ae802c5c0fc5208e7fcbd', 'CREATE TABLE private.client_refs'),
    ('010_reviewers.sql', 'ef0ac6b7759bb7f3e89e8cd97bc3e48b94d298449529be9e3f6ad7f55d6c5f16', 'ALTER TABLE private.exports ADD COLUMN assigned'),
    ('012_owner_actions.sql', 'bfd2550822cd6d3962854b2e75932793b87cbd3c406816a17b21fdc92de398af', 'ALTER TABLE private.exports ADD COLUMN owner_direct'),
)

START = """-- OmniFlow managed-v9 candidate. Disposable rehearsal only. Fresh namespaces required.
BEGIN;
SET LOCAL lock_timeout = '2s';
SET LOCAL statement_timeout = '10s';
SET LOCAL search_path = pg_catalog;
SET LOCAL ROLE of_guard;
DO $$
BEGIN
    IF current_setting('server_version_num')::int / 10000 <> 17 OR
       NOT EXISTS(SELECT FROM pg_roles WHERE rolname='of_worker' AND NOT (rolcanlogin OR rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication OR rolinherit)) OR
       EXISTS(SELECT FROM pg_auth_members WHERE roleid='of_worker'::regrole) OR
       NOT EXISTS(SELECT FROM pg_roles WHERE rolname='of_operator' AND NOT (rolcanlogin OR rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication OR rolinherit)) OR
       (SELECT count(*) FROM pg_roles WHERE rolname IN ('of_guard','of_api','of_identity')
         AND NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication)
         AND rolcanlogin = (rolname <> 'of_guard')
         AND (rolname = 'of_guard' OR NOT rolinherit)) <> 3 OR
       EXISTS (SELECT FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member
               WHERE r.rolname IN ('of_guard','of_api','of_identity','of_operator','of_worker')) OR
       EXISTS (SELECT FROM pg_default_acl WHERE defaclrole=current_user::regrole) THEN
        RAISE EXCEPTION 'Dedicated managed roles and PostgreSQL 17 required';
    END IF;
END $$;
-- CREATE, not IF NOT EXISTS: never adopt another application's namespace.
CREATE SCHEMA private;
CREATE SCHEMA crm;
"""

END = """
CREATE FUNCTION crm.revision() RETURNS text LANGUAGE sql IMMUTABLE SET search_path=pg_catalog
    AS $$ SELECT 'managed-v9'::text $$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA private,crm FROM PUBLIC;
REVOKE ALL ON SCHEMA private,crm FROM PUBLIC;
GRANT EXECUTE ON FUNCTION crm.revision() TO of_api,of_identity;
"""


def assemble(*, rehearsal=False):
    parts = [START]
    for filename, expected, marker in PARTS:
        raw = (SOURCE / filename).read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise ValueError('Review migration source change before assembly')
        sql = raw.decode('utf-8').rstrip()
        if sql.count(marker) != 1 or not sql.endswith('COMMIT;'):
            raise ValueError('Unexpected migration framing')
        parts.append(sql[sql.index(marker):-len('COMMIT;')])
    return ''.join(parts) + END + ('ROLLBACK;\n' if rehearsal else 'COMMIT;\n')


if __name__ == '__main__':
    print(assemble(), end='')

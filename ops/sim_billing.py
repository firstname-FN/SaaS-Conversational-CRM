"""Disposable local payment simulator. No callback listener or gateway credentials."""
import json
import time
from uuid import UUID, uuid4

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
import jwt
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from typing import Literal


class LocalTerms(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Enrollment(LocalTerms):
    kind: Literal['enroll']
    account: UUID
    tax_bps: StrictInt = Field(ge=0, le=10000)
    fee_bps: StrictInt = Field(ge=0, le=10000)


class Transition(LocalTerms):
    kind: Literal['advance', 'cancel', 'reactivate']
    account: UUID


class Invoice(LocalTerms):
    kind: Literal['invoice']
    account: UUID
    cycle: StrictInt = Field(ge=1, le=2147483647)


class Meter(LocalTerms):
    kind: Literal['meter']
    request: UUID
    account: UUID
    category: Literal['AI', 'Voice', 'Messaging', 'Storage', 'API']
    units: StrictInt = Field(ge=1, le=1000000)


class Reverse(LocalTerms):
    kind: Literal['reverse']
    account: UUID
    request: UUID
    ref: UUID


class Credit(LocalTerms):
    kind: Literal['credit']
    account: UUID
    invoice: UUID
    request: UUID
    amount: StrictInt = Field(gt=0, le=10**13)


class Simulation(LocalTerms):
    kind: Literal['simulate']
    account: UUID
    invoice: UUID
    request: UUID
    event: Literal['payment', 'failure', 'refund', 'dispute', 'release', 'chargeback', 'payout']
    amount: StrictInt | None = Field(default=None, ge=-10**13, le=10**13)

    @model_validator(mode='after')
    def exact_amount(self):
        if self.event in ('refund', 'dispute'):
            if not self.amount or self.amount < 0:
                raise ValueError('Positive amount required')
        elif self.event != 'payout' and self.amount is not None:
            raise ValueError('Amount determined by the ledger')
        return self


class Redeliver(LocalTerms):
    kind: Literal['redeliver']
    account: UUID
    request: UUID


async def restricted(db):
    if not await db.fetchval("""SELECT current_user=session_user AND current_user='of_sim_receipt'
        AND inet_server_addr() IS NULL AND current_setting('listen_addresses')=''
        AND NOT (rolsuper OR rolbypassrls OR rolcreatedb OR rolcreaterole OR rolreplication OR rolinherit)
        AND NOT EXISTS(SELECT FROM pg_auth_members WHERE member=pg_roles.oid)
        AND NOT EXISTS(SELECT FROM pg_class c WHERE relnamespace='platform'::regnamespace AND relkind='r'
            AND has_table_privilege(current_user,c.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE'))
        AND NOT has_schema_privilege(current_user,'crm','USAGE')
        AND NOT has_schema_privilege(current_user,'private','USAGE')
        AND NOT EXISTS(SELECT FROM pg_proc f WHERE pronamespace='platform'::regnamespace
            AND proname NOT IN ('simulation_payload','accept_simulation') AND has_function_privilege(current_user,f.oid,'EXECUTE'))
        FROM pg_roles WHERE rolname=current_user"""):
        raise PermissionError('Local receipt peer required')


class Simulator:
    """Emulate a trusted issuer and a separate verification step using a process-only key."""
    def __init__(self, pool):
        self.pool = pool
        self._issuer = Ed25519PrivateKey.generate()
        self.public_key = self._issuer.public_key()

    async def issue(self, request):
        raw = await self.pool.fetchval('SELECT platform.simulation_payload($1)', request, timeout=3)
        if not raw:
            raise ValueError('No reviewed instruction')
        now = int(time.time())
        return jwt.encode(dict(iss='local-billing', aud='platform-receipts', iat=now, exp=now+60,
                               jti=str(uuid4()), facts=json.loads(raw)), self._issuer, algorithm='EdDSA')

    async def receive(self, assertion):
        try:
            claims = jwt.decode(assertion, self.public_key, algorithms=['EdDSA'], issuer='local-billing',
                                audience='platform-receipts', options={'strict_aud':True,
                                'require':['iat','exp','jti','facts']})
            if (any(type(claims[k]) is not int for k in ('iat','exp')) or claims['exp']-claims['iat']>60
                    or not isinstance(claims['facts'],dict)):
                return 'rejected'
            event = UUID(claims['jti'])
            UUID(claims['facts']['id'])
        except (jwt.InvalidTokenError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
            return 'rejected'
        return await self.pool.fetchval('SELECT platform.accept_simulation($1,$2)', event,
                                        json.dumps(claims['facts']), timeout=3)

    async def deliver(self, request):
        return await self.receive(await self.issue(request))

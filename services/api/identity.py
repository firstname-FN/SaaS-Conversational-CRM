"""Server-only Supabase-style access proof -> signed, purpose-bound CRM assertion.

No discovery or browser token endpoint. A trusted resolver must independently check
live provider and directory state, then supply an authorized, stable operation ID.
"""
import asyncio
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from typing import Literal
from uuid import UUID

import jwt
from cryptography.hazmat.primitives.asymmetric.ec import EllipticCurvePublicKey, SECP256R1
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from managed import Settings

Purpose = Literal['session', 'provision', 'join']


@dataclass(frozen=True)
class Proof:
    provider: str
    subject: UUID
    session: UUID
    verified_at: int
    expires: int


@dataclass(frozen=True)
class Grant:
    proof: Proof
    purpose: Purpose
    operation: UUID
    member: UUID
    workspace: UUID
    expires: int
    email_verified: bool
    active: bool


@dataclass(frozen=True)
class IdentityBridge:
    settings: Settings
    keys: Mapping[str, EllipticCurvePublicKey] = field(repr=False)
    signing_key: Ed25519PrivateKey = field(repr=False)
    resolve: Callable[[Proof, Purpose], Awaitable[Grant | None]] = field(repr=False)

    def verify(self, token: str) -> Proof:
        try:
            if not isinstance(token, str) or len(token) > 8192:
                raise ValueError
            # Key identifiers are only looked up in the operator's pinned rotation set.
            header = jwt.get_unverified_header(token)
            key = self.keys[header['kid']]
            if not isinstance(key.curve, SECP256R1):
                raise ValueError
            claims = jwt.decode(token, key, algorithms=['ES256'], issuer=self.settings.provider_issuer,
                                audience='authenticated', options={'strict_aud': True, 'require': [
                                    'sub','session_id','iat','exp','role','aal','amr','is_anonymous']})
            if (claims['role'] != 'authenticated' or claims['aal'] != 'aal2'
                    or claims['is_anonymous'] is not False or not isinstance(claims['amr'], list)
                    or type(claims['iat']) is not int or type(claims['exp']) is not int):
                raise ValueError
            # Refreshing a token must not restart the freshness clock.
            verified = max(entry['timestamp'] for entry in claims['amr']
                           if entry['method'] == 'totp' and type(entry['timestamp']) is int)
            if not time.time() - 120 <= verified <= claims['iat'] < claims['exp']:
                raise ValueError
            return Proof(claims['iss'], UUID(claims['sub']), UUID(claims['session_id']),
                         verified, claims['exp'])
        except (jwt.PyJWTError, OverflowError, ValueError, KeyError, TypeError, AttributeError):
            raise PermissionError('Provider proof denied') from None

    async def issue(self, token: str, purpose: Purpose) -> str:
        if purpose not in ('session', 'provision', 'join'):
            raise PermissionError('Unknown operation')
        proof = self.verify(token)
        try:
            async with asyncio.timeout(2):
                grant = await self.resolve(proof, purpose)
        except Exception:
            raise PermissionError('Directory unavailable') from None
        now = int(time.time())
        if (not isinstance(grant, Grant) or grant.proof != proof or grant.purpose != purpose
                or grant.active is not True or grant.email_verified is not True
                or not all(isinstance(v, UUID) for v in (grant.operation, grant.workspace, grant.member))
                or type(grant.expires) is not int or grant.expires <= now or proof.expires <= now
                or not now - 120 < proof.verified_at <= now):
            raise PermissionError('Directory grant denied')
        return jwt.encode(dict(iss=self.settings.assertion_issuer, aud='omniflow-' + purpose,
                               sub=str(grant.member), workspace=str(grant.workspace), jti=str(grant.operation),
                               auth_time=proof.verified_at, iat=now, amr=['mfa'], email_verified=True,
                               exp=min(grant.expires, proof.expires, proof.verified_at + 120)),
                          self.signing_key, algorithm='EdDSA')

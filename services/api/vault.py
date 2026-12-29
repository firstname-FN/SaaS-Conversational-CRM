"""Broker-only envelope format. No local fallback KEK, credential route or plaintext persistence."""
import json
import secrets
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


@dataclass(frozen=True)
class Context:
    tenant: UUID
    connection: UUID
    purpose: str
    version: int

    def aad(self) -> bytes:
        if not self.purpose or self.version < 1:
            raise ValueError('Invalid key context')
        return json.dumps(['of-v1', str(self.tenant), str(self.connection), self.purpose,
                           self.version], separators=(',', ':')).encode()


class KeyBroker(Protocol):
    def wrap(self, context: Context, key: bytes) -> bytes: ...
    def unwrap(self, context: Context, wrapped: bytes) -> bytes: ...


@dataclass(frozen=True, repr=False)
class Envelope:
    wrapped: bytes
    nonce: bytes
    ciphertext: bytes

    @classmethod
    def seal(cls, broker: KeyBroker, context: Context, plaintext: bytes) -> 'Envelope':
        key = AESGCM.generate_key(bit_length=256)
        nonce = secrets.token_bytes(12)
        ciphertext = AESGCM(key).encrypt(nonce, plaintext, context.aad())
        return cls(broker.wrap(context, key), nonce, ciphertext)

    def open(self, broker: KeyBroker, context: Context) -> bytes:
        return AESGCM(broker.unwrap(context, self.wrapped)).decrypt(
            self.nonce, self.ciphertext, context.aad())


@dataclass(frozen=True, repr=False)
class ManagedBroker:
    """Injected KMS SDK interface. Never constructs a client or discovers credentials."""
    client: object
    key_id: str
    tenant: UUID
    purpose: str

    def _scope(self, context: Context):
        if not self.key_id or context.tenant != self.tenant or context.purpose != self.purpose:
            raise PermissionError('Key policy denied')
        # KMS context can appear in audit logs: use an opaque binding, never raw IDs.
        import hashlib
        return {'binding': hashlib.sha256(context.aad()).hexdigest()}

    def wrap(self, context: Context, key: bytes) -> bytes:
        if len(key) != 32:
            raise ValueError('Invalid key size')
        result = self.client.encrypt(KeyId=self.key_id, Plaintext=key, EncryptionContext=self._scope(context))
        if result.get('KeyId') != self.key_id or not result.get('CiphertextBlob'):
            raise PermissionError('Unexpected key response')
        return result['CiphertextBlob']

    def unwrap(self, context: Context, wrapped: bytes) -> bytes:
        result = self.client.decrypt(KeyId=self.key_id, CiphertextBlob=wrapped,
                                     EncryptionContext=self._scope(context))
        if result.get('KeyId') != self.key_id or len(result.get('Plaintext', b'')) != 32:
            raise PermissionError('Unexpected key response')
        return result['Plaintext']


def rotate(record: Envelope, old: KeyBroker, new: KeyBroker, context: Context) -> Envelope:
    """Return a verified candidate for atomic replacement; never modify the original."""
    from secrets import compare_digest
    from dataclasses import replace
    updated = replace(context, version=context.version + 1)
    plaintext = record.open(old, context)
    candidate = Envelope.seal(new, updated, plaintext)
    if not compare_digest(candidate.open(new, updated), plaintext):
        raise ValueError('Rotation verification failed')
    return candidate

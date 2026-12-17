"""Versioned key contracts and recovery-verified rotation preparation.

No user key is generated, overwritten, rotated, revoked or activated here.
Authorized stores implement read; unavailable/revoked versions must raise.
"""
from dataclasses import dataclass, field
import hmac
from typing import Protocol

from cryptography.fernet import Fernet, MultiFernet


@dataclass(frozen=True)
class KeyReference:
    name: str
    version: str


class VersionedKeyStore(Protocol):
    def read(self, reference: KeyReference) -> bytes: ...


@dataclass(frozen=True)
class KeyRing:
    store: VersionedKeyStore = field(repr=False)
    active: KeyReference
    retained: tuple[KeyReference, ...] = ()

    @property
    def references(self):
        result = tuple(dict.fromkeys((self.active, *self.retained)))
        if not 1 <= len(result) <= 10 or any(not r.name or not r.version for r in result):
            raise ValueError('Invalid key reference set')
        return result

    def cipher(self):
        # Read on each operation: safe reload has no cached revoked key material.
        return MultiFernet([Fernet(self.store.read(ref)) for ref in self.references])

    def encrypt(self, payload: bytes) -> bytes:
        return self.cipher().encrypt(payload)

    def decrypt(self, payload: bytes) -> bytes:
        return self.cipher().decrypt(payload)

    def prepare_rotation(self, next_key: KeyReference, recovery: VersionedKeyStore,
                         probes: tuple[bytes, ...], *, approved: bool = False):
        """Return an in-memory candidate only after independent key recovery proof.

        Caller must separately audit/approve persistence and verify its complete
        encrypted dataset. No default approval, store mutation or automatic rewrite.
        """
        if approved is not True or not probes:
            raise PermissionError('Explicit rotation approval and recovery probes required')
        candidate = KeyRing(self.store, next_key, self.references)
        for reference in candidate.references:
            if not hmac.compare_digest(self.store.read(reference), recovery.read(reference)):
                raise ValueError('Recovery key version does not match')
        recovered = KeyRing(recovery, next_key, self.references)
        for ciphertext in probes:
            expected = self.decrypt(ciphertext)
            if recovered.decrypt(ciphertext) != expected:
                raise ValueError('Recovered ciphertext does not match')
            # Verify new encryption and recovery as well as legacy decryption.
            if recovered.decrypt(candidate.encrypt(expected)) != expected:
                raise ValueError('New key recovery probe failed')
        return candidate

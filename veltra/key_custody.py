"""Versioned key contracts and recovery-verified rotation preparation.

No user key is generated, overwritten, rotated, revoked or activated here.
Authorized stores implement read; unavailable/revoked versions must raise.
"""
from dataclasses import dataclass, field
import hmac
from typing import Protocol

from cryptography.fernet import Fernet, MultiFernet
import json
import os
from pathlib import Path
import re
from contextlib import contextmanager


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
        if payload.startswith(b'vlt1:'):
            from cryptography.fernet import InvalidToken
            try:
                _, name, version, token = payload.split(b':', 3)
                reference = KeyReference(name.decode('ascii'), version.decode('ascii'))
                if reference not in self.references: raise ValueError('Unretained key')
                return Fernet(self.store.read(reference)).decrypt(token)
            except (ValueError, UnicodeError) as error:
                raise InvalidToken() from error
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


class LocalKeyStore:
    """Operator-owned local sandbox store. Not a production KMS.

    Keys are immutable, exclusively created files. A process lock and atomic
    manifest replacement publish one active version. Failed writes retain the
    previous manifest; unused new keys may remain for operator inspection.
    The directory must also have an operator-restricted Windows ACL on Windows.
    """
    def __init__(self, directory):
        from veltra.private_storage import private_directory
        self.directory = private_directory(directory)
        if os.name != 'nt' and self.directory.stat().st_mode & 0o077:
            raise PermissionError('Key directory must be private')

    def path(self, reference):
        if any(not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', x) for x in (reference.name, reference.version)):
            raise ValueError('Invalid key reference')
        path = self.directory / (reference.name + '.' + reference.version + '.key')
        if path.is_symlink(): raise PermissionError('Symlink key refused')
        return path

    def read(self, reference):
        path = self.path(reference)
        if os.name != 'nt' and path.stat().st_mode & 0o077:
            raise PermissionError('Key file must be private')
        value = path.read_bytes()
        Fernet(value)
        return value

    def put_new(self, reference, value):
        Fernet(value)
        fd = os.open(self.path(reference), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, 'wb') as stream:
            stream.write(value); stream.flush(); os.fsync(stream.fileno())

    @contextmanager
    def locked(self):
        with (self.directory / 'rotation.lock').open('a+b') as stream:
            if stream.seek(0, 2) == 0: stream.write(b'0'); stream.flush()
            stream.seek(0)
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl
                fcntl.flock(stream, fcntl.LOCK_EX)
            try: yield
            finally:
                stream.seek(0)
                if os.name == 'nt': msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
                else: fcntl.flock(stream, fcntl.LOCK_UN)

    def ring(self):
        path = self.directory / 'active.json'
        if path.is_symlink(): raise PermissionError('Symlink manifest refused')
        data = json.loads(path.read_text(encoding='utf-8'))
        ring = KeyRing(self, KeyReference(**data['active']), tuple(KeyReference(**x) for x in data['retained']))
        for reference in ring.references: self.read(reference)
        return ring

    def activate(self, reference, recovery, probes, *, expected, approved=False):
        from datetime import datetime, timezone
        def audit(status):
            path=self.directory/'activation-history.jsonl'
            if path.is_symlink():raise PermissionError('Symlink audit refused')
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_APPEND,0o600)
            with os.fdopen(fd,'w',encoding='utf-8') as stream:
                json.dump({'time':datetime.now(timezone.utc).isoformat(),'action':'local_key_activation',
                           'status':status,'version':reference.version},stream)
                stream.write('\n');stream.flush();os.fsync(stream.fileno())
        audit('attempt')
        try: result=self._activate(reference,recovery,probes,expected=expected,approved=approved)
        except Exception:
            audit('failed');raise
        audit('activated')
        return result

    def _activate(self, reference, recovery, probes, *, expected, approved=False):
        """CAS activation after recovery proof. expected=None initializes a new store."""
        with self.locked():
            exists = (self.directory / 'active.json').exists()
            prior = self.ring() if exists else None
            if (prior.active if prior else None) != expected:
                raise ValueError('Active key changed; review rotation again')
            if approved is not True: raise PermissionError('Explicit rotation approval required')
            if prior:
                candidate = prior.prepare_rotation(reference, recovery, probes, approved=True)
            else:
                if not hmac.compare_digest(self.read(reference), recovery.read(reference)):
                    raise ValueError('Recovery key version does not match')
                candidate = KeyRing(self, reference)
                recovered = KeyRing(recovery, reference)
                for ciphertext in probes:
                    if candidate.decrypt(ciphertext) != recovered.decrypt(ciphertext):
                        raise ValueError('Initial credential recovery probe differs')
            data = {'active': vars(candidate.active), 'retained': [vars(x) for x in candidate.references[1:]]}
            temporary = self.directory / 'active.next'
            fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            try:
                with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                    json.dump(data, stream); stream.flush(); os.fsync(stream.fileno())
                os.replace(temporary, self.directory / 'active.json')
                if os.name != 'nt':
                    fd = os.open(self.directory, os.O_RDONLY)
                    try: os.fsync(fd)
                    finally: os.close(fd)
            finally:
                if temporary.exists(): temporary.unlink()
            return candidate


class VersionedCipher:
    """Explicit key reference for new ciphertext, retained legacy Fernet support."""
    def __init__(self, store): self.store = store

    def encrypt(self, value):
        ring = self.store.ring()
        token = Fernet(self.store.read(ring.active)).encrypt(value)
        return b'vlt1:' + ring.active.name.encode() + b':' + ring.active.version.encode() + b':' + token

    def decrypt(self, value):
        ring = self.store.ring()
        if not value.startswith(b'vlt1:'): return ring.decrypt(value)
        try:
            _, name, version, token = value.split(b':', 3)
            reference = KeyReference(name.decode('ascii'), version.decode('ascii'))
            if reference not in ring.references: raise ValueError('Unretained key')
            return Fernet(self.store.read(reference)).decrypt(token)
        except (ValueError, UnicodeError) as error:
            from cryptography.fernet import InvalidToken
            raise InvalidToken() from error

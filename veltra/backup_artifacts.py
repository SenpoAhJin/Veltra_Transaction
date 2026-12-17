"""Bounded encrypted synthetic backup artifacts with authenticated manifests."""
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
from typing import Protocol
from uuid import uuid4

from veltra.key_custody import KeyReference, KeyRing

MAX_PLAINTEXT = 32 * 1024 * 1024
MAX_ARTIFACT = 64 * 1024 * 1024


class ArtifactStore(Protocol):
    def put_new(self, name: str, payload: bytes): ...
    def read(self, name: str) -> bytes: ...


class LocalArtifactStore:
    """No network access; operator chooses a private synthetic artifact directory."""
    def __init__(self, directory):
        self.directory = Path(directory).resolve()
        self.directory.mkdir(parents=True, mode=0o700, exist_ok=True)

    def path(self, name):
        if not re.fullmatch(r'[a-f0-9]{32}\.(json|enc)', name):
            raise ValueError('Invalid artifact name')
        path = self.directory / name
        if path.is_symlink() or path.resolve().parent != self.directory:
            raise ValueError('Artifact path leaves approved directory')
        return path

    def put_new(self, name, payload):
        if len(payload) > MAX_ARTIFACT: raise ValueError('Artifact exceeds bounded synthetic limit')
        descriptor = os.open(self.path(name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())

    def read(self, name):
        with self.path(name).open('rb') as stream:
            result = stream.read(MAX_ARTIFACT + 1)
        if len(result) > MAX_ARTIFACT: raise ValueError('Artifact exceeds bounded synthetic limit')
        return result


def seal(payload: bytes, schema_revision: str, ring: KeyRing, storage: ArtifactStore, *, dependencies=()):
    if len(payload) > MAX_PLAINTEXT: raise ValueError('Backup exceeds bounded synthetic limit')
    identifier = uuid4().hex
    metadata = {'format_version': 1, 'artifact_id': identifier, 'schema_revision': schema_revision,
                'created_at': datetime.now(timezone.utc).isoformat(), 'plaintext_bytes': len(payload),
                'plaintext_sha256': hashlib.sha256(payload).hexdigest(),
                'key_dependencies': [{'name': ref.name, 'version': ref.version} for ref in
                                     tuple(dict.fromkeys((*ring.references, *dependencies)))]}
    for reference in dependencies: ring.store.read(reference)
    envelope = json.dumps({'metadata': metadata, 'payload': base64.b64encode(payload).decode('ascii')},
                          sort_keys=True, separators=(',', ':')).encode()
    encrypted = ring.encrypt(envelope)
    manifest = {**metadata, 'ciphertext_sha256': hashlib.sha256(encrypted).hexdigest(),
                'encryption_key': {'name': ring.active.name, 'version': ring.active.version}}
    storage.put_new(identifier + '.enc', encrypted)
    storage.put_new(identifier + '.json', json.dumps(manifest, sort_keys=True).encode())
    return manifest


def restore(identifier: str, expected_revision: str, key_store, storage: ArtifactStore, authorize):
    """Return verified bytes, never restore a database or choose an authorization."""
    if not re.fullmatch(r'[a-f0-9]{32}', identifier): raise ValueError('Invalid artifact ID')
    if authorize(identifier) is not True: raise PermissionError('Restore authorization required')
    raw_manifest = storage.read(identifier + '.json')
    if len(raw_manifest) > 65536: raise ValueError('Oversized manifest')
    manifest = json.loads(raw_manifest)
    encrypted = storage.read(identifier + '.enc')
    if hashlib.sha256(encrypted).hexdigest() != manifest['ciphertext_sha256']:
        raise ValueError('Encrypted artifact checksum differs')
    reference = KeyReference(**manifest['encryption_key'])
    ring = KeyRing(key_store, reference)
    envelope = json.loads(ring.decrypt(encrypted))
    metadata = {k: v for k, v in manifest.items() if k not in {'ciphertext_sha256', 'encryption_key'}}
    if envelope['metadata'] != metadata or metadata['artifact_id'] != identifier or metadata['format_version'] != 1:
        raise ValueError('Authenticated manifest differs')
    if manifest['encryption_key'] != metadata['key_dependencies'][0]:
        raise ValueError('Encryption key reference differs from authenticated dependency')
    if metadata['schema_revision'] != expected_revision: raise ValueError('Unexpected schema revision')
    for item in metadata['key_dependencies']: key_store.read(KeyReference(**item))
    result = base64.b64decode(envelope['payload'], validate=True)
    if (len(result) > MAX_PLAINTEXT or len(result) != metadata['plaintext_bytes']
            or hashlib.sha256(result).hexdigest() != metadata['plaintext_sha256']):
        raise ValueError('Restored plaintext checksum differs')
    return result

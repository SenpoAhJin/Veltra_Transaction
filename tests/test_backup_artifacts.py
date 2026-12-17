import json

from cryptography.fernet import Fernet, InvalidToken
import pytest

from veltra.backup_artifacts import LocalArtifactStore, restore, seal
from veltra.key_custody import KeyReference, KeyRing


class FakeVersionedStore:
    def __init__(self, values): self.values = dict(values)
    def read(self, reference): return self.values[reference]


def keys():
    old, new = KeyReference('synthetic-backup', '1'), KeyReference('synthetic-backup', '2')
    store = FakeVersionedStore({old: Fernet.generate_key(), new: Fernet.generate_key()})
    return old, new, store


def test_rotation_requires_approval_recovery_keys_and_retains_old_ciphertexts():
    old, new, store = keys()
    ring = KeyRing(store, old)
    token = ring.encrypt(b'synthetic MFA ciphertext recovery probe')
    recovery = FakeVersionedStore(store.values)
    with pytest.raises(PermissionError): ring.prepare_rotation(new, recovery, (token,))
    with pytest.raises(PermissionError): ring.prepare_rotation(new, recovery, (), approved=True)
    candidate = ring.prepare_rotation(new, recovery, (token,), approved=True)
    assert candidate.decrypt(token) == ring.decrypt(token)
    assert Fernet(store.read(new)).decrypt(candidate.encrypt(b'new')) == b'new'
    assert ring.active == old  # preparation never changes the existing active key
    recovery.values[old] = Fernet.generate_key()
    with pytest.raises(ValueError): ring.prepare_rotation(new, recovery, (token,), approved=True)
    del store.values[old]  # simulated revocation/unavailable retained dependency fails closed
    with pytest.raises(KeyError): candidate.decrypt(token)


def test_encrypted_artifact_roundtrip_authorization_schema_and_dependencies(tmp_path):
    old, new, store = keys()
    dependency = KeyReference('synthetic-mfa', '1')
    store.values[dependency] = Fernet.generate_key()
    storage = LocalArtifactStore(tmp_path)
    manifest = seal(b'synthetic PostgreSQL dump', '0020_inbox_worker', KeyRing(store, old), storage, dependencies=(dependency,))
    identifier = manifest['artifact_id']
    assert b'synthetic PostgreSQL dump' not in storage.read(identifier + '.enc')
    with pytest.raises(PermissionError): restore(identifier, '0020_inbox_worker', store, storage, lambda _: False)
    with pytest.raises(ValueError): restore(identifier, 'wrong-revision', store, storage, lambda _: True)
    assert restore(identifier, '0020_inbox_worker', store, storage, lambda _: True) == b'synthetic PostgreSQL dump'
    del store.values[dependency]
    with pytest.raises(KeyError): restore(identifier, '0020_inbox_worker', store, storage, lambda _: True)
    with pytest.raises(FileExistsError): storage.put_new(identifier + '.enc', b'replace')
    with pytest.raises(ValueError): storage.read('../unapproved.enc')


@pytest.mark.parametrize('target', ['ciphertext', 'manifest', 'key'])
def test_tampered_artifact_manifest_or_key_is_refused(tmp_path, target):
    old, _, store = keys()
    storage = LocalArtifactStore(tmp_path)
    manifest = seal(b'synthetic', '0020_inbox_worker', KeyRing(store, old), storage)
    identifier = manifest['artifact_id']
    if target == 'ciphertext': (tmp_path / (identifier + '.enc')).write_bytes(b'tampered')
    if target == 'manifest':
        manifest['schema_revision'] = 'tampered'
        (tmp_path / (identifier + '.json')).write_text(json.dumps(manifest))
    if target == 'key': store.values[old] = Fernet.generate_key()
    with pytest.raises((ValueError, InvalidToken)):
        restore(identifier, '0020_inbox_worker', store, storage, lambda _: True)

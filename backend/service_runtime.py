"""Private, local supervisor state. Heartbeats attest completed polls, never money."""
from contextlib import contextmanager
import json
import math
import os
from pathlib import Path
import time
from uuid import UUID, uuid4

KINDS = ('inbox', 'outbound', 'automation')


def state_directory():
    return Path(os.getenv('VELTRA_SERVICE_STATE_DIR', 'private-data/services')).resolve()


def merchant_scope():
    values = os.getenv('VELTRA_SERVICE_MERCHANT_IDS', '')
    merchants = tuple(dict.fromkeys(str(UUID(v.strip())) for v in values.split(',') if v.strip()))
    if not merchants:
        raise ValueError('Trusted VELTRA_SERVICE_MERCHANT_IDS is required')
    if len(merchants) > 100:
        raise ValueError('At most 100 trusted merchant scopes per worker')
    return merchants


@contextmanager
def instance_lock(path):
    """OS releases the lock on process death; stale files are harmless."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with path.open('a+b') as stream:
        if stream.seek(0, 2) == 0:
            stream.write(b'0')
            stream.flush()
        stream.seek(0)
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            stream.seek(0)
            if os.name == 'nt':
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream, fcntl.LOCK_UN)


def write_heartbeat(kind, status, instance, *, directory=None):
    from backend.runtime import REVISION, SOURCE_DIGEST
    if kind not in KINDS or status not in {'starting', 'ready', 'failed', 'stopped'}:
        raise ValueError('Unknown service state')
    directory = directory or state_directory()
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    payload = {'kind': kind, 'status': status, 'instance': instance, 'pid': os.getpid(),
               'revision': REVISION, 'source_digest': SOURCE_DIGEST, 'seen_at': time.time()}
    temporary = directory / (kind + '.' + uuid4().hex + '.tmp')
    try:
        with temporary.open('x', encoding='utf-8') as stream:
            json.dump(payload, stream)
        os.replace(temporary, directory / (kind + '.json'))
    finally:
        temporary.unlink(missing_ok=True)


def worker_states(*, directory=None, now=None, max_age=30):
    from backend.runtime import REVISION, SOURCE_DIGEST
    directory = directory or state_directory()
    current = time.time() if now is None else now
    result = {}
    for kind in KINDS:
        try:
            path = directory / (kind + '.json')
            if path.stat().st_size > 4096:
                raise ValueError('Oversized state')
            row = json.loads(path.read_text(encoding='utf-8'))
            age = current - float(row['seen_at'])
            ready = (row['kind'] == kind and row['status'] == 'ready'
                     and row['revision'] == REVISION and row['source_digest'] == SOURCE_DIGEST
                     and math.isfinite(age) and 0 <= age <= max_age)
        except (OSError, ValueError, KeyError, TypeError):
            ready = False
        result[kind] = ready
    return result


def readiness(db):
    """Aggregate public result only; operational detail stays in owner-only APIs."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from sqlalchemy import text
    from backend.runtime import ROOT
    try:
        config = Config(str(ROOT / 'alembic.ini'))
        config.set_main_option('script_location', str(ROOT / 'migrations'))
        expected = ScriptDirectory.from_config(config).get_current_head()
        current = db.scalar(text('SELECT version_num FROM alembic_version'))
        database_ready = current == expected
    except Exception:
        database_ready = False
    ready = database_ready and all(worker_states().values())
    return {'status': 'ready' if ready else 'degraded', 'mode': 'simulated',
            'live_processing': False, 'sandbox_processing_available': ready}

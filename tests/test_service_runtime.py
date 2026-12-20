"""Runtime health fails closed; real child processes exercise supervisor recovery."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import threading
import time

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from backend.service_runtime import KINDS, merchant_scope, readiness, worker_states, write_heartbeat
from backend.service_supervisor import supervise


def test_readiness_requires_current_database_and_all_workers(tmp_path, monkeypatch, client):
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    revision = ScriptDirectory.from_config(Config('alembic.ini')).get_current_head()
    monkeypatch.setenv('VELTRA_SERVICE_STATE_DIR', str(tmp_path))
    engine = create_engine('sqlite://')
    with engine.begin() as db:
        db.execute(text('CREATE TABLE alembic_version (version_num TEXT)'))
        db.execute(text('INSERT INTO alembic_version VALUES (:revision)'), {'revision': revision})
    with sessionmaker(bind=engine)() as db:
        assert readiness(db)['status'] == 'degraded'
        for kind in KINDS:
            write_heartbeat(kind, 'ready', 'synthetic-instance')
        assert readiness(db)['sandbox_processing_available'] is True
        path = tmp_path / 'outbound.json'
        row = json.loads(path.read_text())
        row['source_digest'] = 'older-deployment'
        path.write_text(json.dumps(row))
        assert readiness(db)['status'] == 'degraded'
        write_heartbeat('outbound', 'ready', 'synthetic-instance')
        db.execute(text("UPDATE alembic_version SET version_num='0019_synthetic_recurring_consent'"))
        assert readiness(db)['status'] == 'degraded'
    response = client.get('/health/ready')
    assert response.status_code == 503
    assert set(response.json()) == {'status', 'mode', 'live_processing', 'sandbox_processing_available'}
    assert response.json()['live_processing'] is False
    assert client.get('/health').status_code == 200
    engine.dispose()


@pytest.mark.parametrize('mutation', ['old', 'future', 'nan', 'invalid', 'failed', 'stopped'])
def test_invalid_or_stale_heartbeat_never_claims_ready(tmp_path, mutation):
    write_heartbeat('inbox', 'ready', 'instance', directory=tmp_path)
    path = tmp_path / 'inbox.json'
    row = json.loads(path.read_text())
    if mutation == 'old': row['seen_at'] = time.time() - 31
    if mutation == 'future': row['seen_at'] = time.time() + 100
    if mutation == 'nan': row['seen_at'] = float('nan')
    if mutation in {'failed', 'stopped'}: row['status'] = mutation
    path.write_text('not json' if mutation == 'invalid' else json.dumps(row))
    assert not worker_states(directory=tmp_path)['inbox']


def test_scope_is_explicit_validated_and_deduplicated(monkeypatch):
    monkeypatch.delenv('VELTRA_SERVICE_MERCHANT_IDS', raising=False)
    with pytest.raises(ValueError): merchant_scope()
    monkeypatch.setenv('VELTRA_SERVICE_MERCHANT_IDS', 'untrusted')
    with pytest.raises(ValueError): merchant_scope()
    merchant = '00000000-0000-4000-8000-000000000001'
    monkeypatch.setenv('VELTRA_SERVICE_MERCHANT_IDS', merchant + ',' + merchant)
    assert merchant_scope() == (merchant,)


def test_supervisor_restarts_real_crashed_child_and_stops_owned_process(tmp_path):
    count = tmp_path / 'starts'
    pid = tmp_path / 'pid'
    code = ('import os,time; from pathlib import Path; '
            f'p=Path({str(count)!r}); n=int(p.read_text())+1 if p.exists() else 1; '
            f'p.write_text(str(n)); Path({str(pid)!r}).write_text(str(os.getpid())); '
            'time.sleep(.2) if n==1 else time.sleep(60)')
    stopped = threading.Event()
    thread = threading.Thread(target=supervise, args=({'synthetic': [sys.executable, '-c', code]}, stopped),
                              kwargs={'restart_seconds': .1, 'shutdown_seconds': .1})
    thread.start()
    try:
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if count.exists() and count.read_text() == '2': break
            time.sleep(.05)
        assert count.read_text() == '2'
    finally:
        stopped.set()
        thread.join(timeout=10)
    assert not thread.is_alive()


def test_duplicate_process_lock_is_released_after_abrupt_exit(tmp_path):
    lock = tmp_path / 'worker.lock'
    marker = tmp_path / 'ready'
    code = ('from pathlib import Path; import os,time; from backend.service_runtime import instance_lock; '
            f'lock=instance_lock(Path({str(lock)!r})); lock.__enter__(); '
            f'Path({str(marker)!r}).write_text(str(os.getpid())); time.sleep(60)')
    # Windows venv python.exe is a redirector: its PID can differ from the
    # interpreter holding the lock. Kill the actual owned lock process here.
    executable = sys._base_executable if os.name == 'nt' else sys.executable
    child = subprocess.Popen([executable, '-c', code], creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    try:
        deadline = time.monotonic() + 10
        while not marker.exists() and time.monotonic() < deadline: time.sleep(.05)
        assert marker.exists()
        assert int(marker.read_text()) == child.pid
        from backend.service_runtime import instance_lock
        with pytest.raises(OSError):
            with instance_lock(lock): pass
        child.kill()
        child.wait(timeout=5)
        with instance_lock(lock): pass
    finally:
        if child.poll() is None: child.kill(); child.wait(timeout=5)

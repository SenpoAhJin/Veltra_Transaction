"""Real restricted-role worker process, duplicate rejection and restart evidence."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

from backend.service_worker import validate_database
from test_postgres_concurrency import postgres_api
from test_postgres_rls import restricted_postgres
from test_connect_postgres import account_auth
from test_inbox_worker import queue
from test_payment_methods import balances

pytestmark = [pytest.mark.postgres, pytest.mark.security, pytest.mark.financial]


def test_supervised_worker_real_restart_and_duplicate_fencing(postgres_api, monkeypatch, tmp_path):
    _, auth = account_auth(postgres_api)
    factory, merchant, pid, receipt, attempt = queue(postgres_api, auth, monkeypatch)
    validate_database(factory, 'inbox')
    env = {**os.environ, 'DATABASE_URL': os.environ['VELTRA_RLS_TEST_URL'],
           'VELTRA_SERVICE_MERCHANT_IDS': merchant, 'VELTRA_SERVICE_STATE_DIR': str(tmp_path)}
    command = [sys.executable, '-m', 'backend.service_worker', 'inbox', '--poll-seconds', '.1']
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    def start():
        return subprocess.Popen(command, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
    def await_ready(child, prior=None):
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            assert child.poll() is None
            try:
                row = json.loads((tmp_path / 'inbox.json').read_text())
                if row['status'] == 'ready' and row['instance'] != prior: return row
            except (OSError, ValueError): pass
            time.sleep(.05)
        pytest.fail('Worker did not complete a healthy poll')
    child = start()
    try:
        first = await_ready(child)
        assert len(balances(postgres_api, auth)) == 6
        duplicate = subprocess.run(command, env=env, capture_output=True, text=True, timeout=15, creationflags=flags)
        assert duplicate.returncode == 1
        assert 'startup_rejected' in duplicate.stdout
        assert json.loads((tmp_path / 'inbox.json').read_text())['instance'] == first['instance']
        child.kill(); child.wait(timeout=5)
        child = start()
        assert await_ready(child, first['instance'])['instance'] != first['instance']
        assert len(balances(postgres_api, auth)) == 6
        assert postgres_api.get('/v1/operations/integrity', headers=auth).json()['anomalies'] == []
    finally:
        if child.poll() is None: child.kill(); child.wait(timeout=5)


def test_worker_rejects_outbound_identity_for_inbox(restricted_postgres):
    from backend.webhook_worker import WorkerSessionLocal
    from sqlalchemy import text
    for _ in range(3):
        with WorkerSessionLocal() as db:
            assert db.scalar(text('SELECT current_user')) == 'veltra_worker'
            db.rollback()
            assert db.scalar(text('SELECT current_user')) == 'veltra_worker'
        with pytest.raises(ValueError, match='Unsafe worker'):
            validate_database(WorkerSessionLocal, 'inbox')
        validate_database(WorkerSessionLocal, 'outbound')
    # A plain login cannot masquerade as an inbox identity merely because its
    # elevated membership has not yet been activated using SET ROLE.
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    engine = create_engine(os.environ['WORKER_DATABASE_URL'])
    try:
        with pytest.raises(ValueError, match='Unsafe worker'):
            validate_database(sessionmaker(bind=engine), 'inbox')
    finally:
        engine.dispose()

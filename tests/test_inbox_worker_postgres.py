"""Restricted PostgreSQL queue concurrency, automatic subprocess and RLS checks."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from datetime import timedelta

import pytest
from sqlalchemy import select, text
from backend.app import app, get_db, set_db_context, utcnow
from backend.inbox_models import InboxProcessingHistory, InboxWorkerHeartbeat
from backend.payment_methods import ProviderEventInbox
from backend import inbox_worker as worker
from test_postgres_concurrency import postgres_api
from test_postgres_rls import restricted_postgres
from test_connect_postgres import parallel, account_auth
from test_inbox_worker import queue
from test_payment_methods import balances, METHODS, send_event

pytestmark = [pytest.mark.postgres, pytest.mark.financial, pytest.mark.security]


@pytest.mark.parametrize('method', METHODS)
def test_two_restricted_workers_exactly_one_capture(postgres_api, monkeypatch, method):
    _, auth = account_auth(postgres_api)
    factory, merchant, pid, receipt, attempt = queue(postgres_api, auth, monkeypatch, method)
    outcomes = parallel([lambda: worker.process_once(factory, merchant=merchant),
                         lambda: worker.process_once(factory, merchant=merchant)])
    assert sum(r['attempted'] for r in outcomes) == 1
    assert len(balances(postgres_api, auth)) == 6
    assert postgres_api.get('/v1/operations/integrity', headers=auth).json()['anomalies'] == []
    assert send_event(postgres_api, auth, attempt, monkeypatch, key='late-failure', outcome='failed').json()['status'] == 'ignored'
    assert len(balances(postgres_api, auth)) == 6


def test_worker_scope_and_new_forced_rls(restricted_postgres):
    from fastapi.testclient import TestClient
    with TestClient(app) as client:
        _, auth = account_auth(client)
        merchant = client.get('/v1/me', headers=auth).json()['merchant_id']
        worker.heartbeat(restricted_postgres, merchant, 'synthetic-worker')
        _, other = account_auth(client)
        other_id = client.get('/v1/me', headers=other).json()['merchant_id']
        with restricted_postgres() as db:
            flags = db.execute(text("SELECT relrowsecurity,relforcerowsecurity FROM pg_class WHERE relname IN ('inbox_processing_history','inbox_worker_heartbeats')")).all()
            assert len(flags) == 2 and all(all(row) for row in flags)
            set_db_context(db, merchant_id=other_id)
            assert db.scalar(select(InboxWorkerHeartbeat).where(InboxWorkerHeartbeat.merchant_id == merchant)) is None
            db.rollback()
            assert db.scalar(select(InboxWorkerHeartbeat)) is None


def test_real_process_death_after_claim_reclaims_persisted_lease(postgres_api, monkeypatch, tmp_path):
    _, auth = account_auth(postgres_api)
    factory, merchant, pid, receipt, attempt = queue(postgres_api, auth, monkeypatch)
    env = {**os.environ, 'DATABASE_URL': os.environ['VELTRA_RLS_TEST_URL']}
    marker = tmp_path / 'claimed.json'
    code = "from backend.inbox_worker import claim; from backend.app import SessionLocal; import json,time; from pathlib import Path; item=claim(SessionLocal," + repr(merchant) + "); Path(" + repr(str(marker)) + ").write_text(json.dumps(item)); time.sleep(60)"
    child = subprocess.Popen([sys.executable, '-c', code], env=env,
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    try:
        deadline = time.monotonic() + 15
        while not marker.exists() and time.monotonic() < deadline:
            assert child.poll() is None
            time.sleep(.1)
        assert marker.exists()
        child.terminate()
        child.wait(timeout=10)
        assert not balances(postgres_api, auth)
        old = json.loads(marker.read_text())
        with factory() as db:
            set_db_context(db, merchant_id=merchant)
            row = db.get(ProviderEventInbox, receipt)
            row.lease_until = utcnow() - timedelta(seconds=1)
            db.commit()
        assert worker.process_once(factory, merchant=merchant)['outcome'] == 'processed'
        assert worker.execute(factory, merchant, *old) == 'lost_lease'
        assert len(balances(postgres_api, auth)) == 6
    finally:
        if child.poll() is None: child.terminate(); child.wait(timeout=10)


@pytest.mark.parametrize('method', METHODS)
def test_signed_pending_event_completes_by_background_process(postgres_api, monkeypatch, method):
    _, auth = account_auth(postgres_api)
    factory, merchant, pid, receipt, attempt = queue(postgres_api, auth, monkeypatch, method)
    env = {**os.environ, 'DATABASE_URL': os.environ['VELTRA_RLS_TEST_URL']}
    with open(os.devnull, 'w') as log:
        child = subprocess.Popen([sys.executable, '-m', 'backend.inbox_worker', 'run', merchant, '--poll-seconds', '.1'],
            env=env, stdout=log, stderr=log, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        try:
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                assert child.poll() is None
                result = postgres_api.get(f'/v1/payment_intents/{pid}', headers=auth).json()
                if result['status'] == 'succeeded': break
                time.sleep(.1)
            else: pytest.fail('Background worker did not complete pending event')
            assert len(balances(postgres_api, auth)) == 6
            assert postgres_api.get('/v1/operations/integrity', headers=auth).json()['anomalies'] == []
        finally:
            child.terminate(); child.wait(timeout=10)


def test_concurrent_settlement_source_is_idempotent(postgres_api):
    from test_payment_methods import payment, start
    _, auth = account_auth(postgres_api)
    pid = payment(postgres_api, auth)
    start(postgres_api, auth, pid)
    body = {'source_id':'worker-settlement-race','rows':[{'external_id':'one','payment_intent_id':pid,'amount':100000,'currency':'PHP'}]}
    responses = parallel([lambda: postgres_api.post('/v1/settlements/import', headers=auth, json=body)] * 2)
    assert [r.status_code for r in responses] == [201,201], [r.text for r in responses]
    assert len({r.json()['id'] for r in responses}) == 1


def test_bounded_queue_load_measurement(postgres_api, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from statistics import median
    _, auth = account_auth(postgres_api)
    timings=[]
    for _ in range(12):
        started=time.perf_counter()
        factory, merchant, pid, receipt, _ = queue(postgres_api, auth, monkeypatch)
        timings.append(time.perf_counter()-started)
    def process(_):
        started=time.perf_counter()
        result=worker.process_once(factory,merchant=merchant)
        return time.perf_counter()-started,result
    started=time.perf_counter()
    with ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(process,range(12)))
    elapsed=time.perf_counter()-started
    assert sum(r['outcome']=='processed' for _,r in results)==12
    assert len(balances(postgres_api,auth))==72
    assert postgres_api.get('/v1/fees/summary',headers=auth).json()['total_platform_fees']==24000
    with factory() as db:
        query_started=time.perf_counter();db.execute(text('SELECT 1'));query_seconds=time.perf_counter()-query_started
    started=time.perf_counter()
    refund=postgres_api.post('/v1/payment_intents/'+pid+'/refunds',headers={**auth,'Idempotency-Key':'unsupported'},json={'amount':1000})
    assert refund.status_code==201,refund.text
    refund_seconds=time.perf_counter()-started
    assert postgres_api.get('/v1/operations/integrity',headers=auth).json()['anomalies']==[]
    report={'events':12,'workers':4,'elapsed_seconds':elapsed,'events_per_second':12/elapsed,
        'worker_median_seconds':median(t for t,_ in results),'worker_max_seconds':max(t for t,_ in results),
        'api_queue_journey_median_seconds':median(timings),'database_select_seconds':query_seconds,
        'refund_api_seconds':refund_seconds,'limitations':'One local synthetic run; not a production capacity claim'}
    folder=Path('.artifacts');folder.mkdir(exist_ok=True)
    (folder/'inbox-load.json').write_text(json.dumps(report,indent=2))


@pytest.mark.parametrize('boundary', ['before_commit', 'after_commit'])
def test_abrupt_process_exit_at_financial_commit_boundary(postgres_api, monkeypatch, boundary):
    _, auth = account_auth(postgres_api)
    factory, merchant, pid, receipt, _ = queue(postgres_api, auth, monkeypatch)
    code = "from backend import inbox_worker as w; from backend.app import SessionLocal; import os\n"
    if boundary == 'before_commit':
        code += "original=w.process_event\ndef terminate(*args):\n original(*args)\n os._exit(137)\nw.process_event=terminate\n"
    code += 'item=w.claim(SessionLocal,' + repr(merchant) + ')\nw.execute(SessionLocal,' + repr(merchant) + ',*item)\nos._exit(137)'
    result = subprocess.run([sys.executable, '-c', code],
        env={**os.environ, 'DATABASE_URL':os.environ['VELTRA_RLS_TEST_URL']},capture_output=True,timeout=20)
    assert result.returncode == 137, result.stderr.decode(errors='replace')
    if boundary == 'before_commit':
        assert not balances(postgres_api,auth)
        with factory() as db:
            set_db_context(db,merchant_id=merchant)
            row=db.get(ProviderEventInbox,receipt)
            assert row.status=='leased'
            row.lease_until=utcnow()-timedelta(seconds=1)
            db.commit()
        assert worker.process_once(factory,merchant=merchant)['outcome']=='processed'
    else:
        assert worker.process_once(factory,merchant=merchant)['outcome']=='idle'
    assert len(balances(postgres_api,auth))==6
    assert postgres_api.get('/v1/operations/integrity',headers=auth).json()['anomalies']==[]

"""Restricted API RLS, outbound-only grants, real crashes and concurrent delivery."""
from datetime import timedelta
import os
import subprocess
import sys
from uuid import uuid4
import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from backend.app import app, get_db, set_db_context, utcnow
from backend.billing_notifications import BillingNotification, NotificationAttempt
from backend.notification_worker import process_once
from backend.webhook_worker import WorkerSessionLocal
from test_postgres_concurrency import postgres_api, _register, _simultaneous
from test_credit_notes import prepare, credit, pay
from test_billing_notifications import BASE, rows

pytestmark = [pytest.mark.postgres, pytest.mark.integration, pytest.mark.financial, pytest.mark.security]


def setup(client):
    auth = _register(client)
    invoice = prepare(client,auth)
    merchant = client.get('/v1/me',headers=auth).json()['merchant_id']
    return auth,invoice,merchant


def test_restricted_notification_rls_constraints_and_grants(postgres_api):
    client = postgres_api
    auth,invoice,merchant = setup(client)
    notification = rows(client,auth)[0]
    other = _register(client)
    foreign = client.get('/v1/me',headers=other).json()['merchant_id']
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        assert not db.scalar(text('SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname=current_user'))
        for name in ('billing_notifications','billing_notification_attempts','billing_notification_preferences'):
            assert tuple(db.execute(text('SELECT relrowsecurity,relforcerowsecurity FROM pg_class WHERE relname=:name'),{'name':name}).one()) == (True,True)
            assert not db.scalar(text("SELECT has_table_privilege('veltra_inbox',:table,'SELECT,INSERT,UPDATE')"),{'table':name})
        set_db_context(db,merchant_id=foreign)
        assert db.get(BillingNotification,notification['id']) is None
        assert db.execute(text('UPDATE billing_notifications SET status=\'pending\' WHERE id=:id'),{'id':notification['id']}).rowcount == 0
        db.rollback()
        set_db_context(db,merchant_id=merchant)
        with pytest.raises(DBAPIError,match='immutable'):
            db.execute(text("UPDATE billing_notifications SET recipient='unrelated' WHERE id=:id"),{'id':notification['id']})
        db.rollback()
        set_db_context(db,merchant_id=foreign)
        with pytest.raises(DBAPIError):
            db.execute(text("""INSERT INTO billing_notifications
                (id,merchant_id,customer_id,source_event_id,notification_type,object_reference,template_version,transport,recipient,
                 subject,body,status,attempt_count,next_attempt_at,created_at)
                VALUES (:id,:foreign,:customer,:source,'invoice.created','INV-FORGED','en-v1','synthetic',:customer,
                 'Synthetic','SYNTHETIC ONLY','pending',0,now(),now())"""),
                {'id':str(uuid4()),'foreign':foreign,'customer':invoice['customer_id'],'source':notification['source_event_id']})
        db.rollback()
    finally:
        generator.close()
    assert client.get(BASE+'/'+notification['id'],headers=other).status_code == 404
    with WorkerSessionLocal() as db:
        assert not db.scalar(text("SELECT has_table_privilege(current_user,'customers','SELECT')"))
        assert not db.scalar(text("SELECT has_table_privilege(current_user,'billing_notifications','INSERT')"))
        assert not db.scalar(text("SELECT has_table_privilege(current_user,'billing_notification_attempts','UPDATE')"))
    assert process_once(WorkerSessionLocal,merchant=foreign)['attempted'] == 0
    assert rows(client,auth)[0]['status'] == 'pending'
    assert process_once(WorkerSessionLocal,merchant=merchant)['delivered'] == 1


def test_concurrent_workers_deliver_once(postgres_api):
    auth,invoice,merchant = setup(postgres_api)
    outcomes = _simultaneous([lambda:process_once(WorkerSessionLocal,merchant=merchant),
        lambda:process_once(WorkerSessionLocal,merchant=merchant)])
    assert sum(o['delivered'] for o in outcomes) == 1
    notification = rows(postgres_api,auth)[0]
    detail = postgres_api.get(BASE+'/'+notification['id'],headers=auth).json()
    assert detail['status'] == 'delivered' and len(detail['attempts']) == 1
    assert postgres_api.get('/v1/ledger/entries',headers=auth).json() == []


@pytest.mark.parametrize('window',['after_claim','before_commit','after_commit'])
def test_real_process_crash_recovers_pending_event_without_duplicates(postgres_api,window):
    client = postgres_api
    auth,invoice,merchant = setup(client)
    # Event and projection are committed before this new worker starts.
    notification = rows(client,auth)[0]
    env = {**os.environ,'DATABASE_URL':os.environ['VELTRA_RLS_TEST_URL']}
    code = '''
import os
from sqlalchemy.orm import object_session
from backend.webhook_worker import WorkerSessionLocal
from backend import notification_worker as worker
from backend.app import utcnow
merchant = os.environ['NOTIFICATION_TEST_MERCHANT']
window = os.environ['NOTIFICATION_TEST_WINDOW']
if window == 'after_claim':
    assert worker.claim(WorkerSessionLocal,utcnow(),merchant)
    os._exit(17)
if window == 'before_commit':
    def crash(row):
        row.delivered_at=utcnow()
        row.status='delivered'
        object_session(row).flush()
        os._exit(17)
    worker.deliver=crash
worker.process_once(WorkerSessionLocal,merchant=merchant)
os._exit(17)
'''
    result = subprocess.run([sys.executable,'-c',code],env={**env,'NOTIFICATION_TEST_MERCHANT':merchant,
        'NOTIFICATION_TEST_WINDOW':window},capture_output=True,text=True,timeout=30,
        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    assert result.returncode == 17,result.stderr
    detail = client.get(BASE+'/'+notification['id'],headers=auth).json()
    assert detail['status'] == ('delivered' if window == 'after_commit' else 'processing')
    recovered = process_once(WorkerSessionLocal,merchant=merchant,now=utcnow()+timedelta(seconds=65))
    assert recovered['delivered'] == (0 if window == 'after_commit' else 1)
    assert process_once(WorkerSessionLocal,merchant=merchant,now=utcnow()+timedelta(seconds=66))['attempted'] == 0
    detail = client.get(BASE+'/'+notification['id'],headers=auth).json()
    assert detail['status'] == 'delivered' and len(detail['attempts']) == 1


def test_restricted_net_payment_credit_and_atomic_rollback(postgres_api,monkeypatch):
    client = postgres_api
    auth,invoice,merchant = setup(client)
    assert credit(client,auth,invoice,2500).status_code == 201
    assert pay(client,auth,invoice).status_code == 200
    for _ in range(4):
        process_once(WorkerSessionLocal,merchant=merchant)
    notifications = rows(client,auth)
    assert len(notifications) == 3 and all(n['status']=='delivered' for n in notifications)
    paid = next(n for n in notifications if n['notification_type']=='invoice.paid')
    assert 'PHP 75.00' in client.get(BASE+'/'+paid['id'],headers=auth).json()['body']
    entries = client.get('/v1/ledger/entries',headers=auth).json()
    assert len(entries)==2 and {e['amount'] for e in entries}=={7500}
    from test_billing_notifications import test_rollback_removes_notification_and_event
    second = _register(client)
    test_rollback_removes_notification_and_event(client,second,monkeypatch)


def test_restricted_retry_dead_letter_and_replay(postgres_api,monkeypatch):
    from backend import notification_worker as worker
    client = postgres_api
    auth,_,merchant = setup(client)
    original = worker.deliver
    def fail(row):
        raise OSError('Do not expose exception details')
    monkeypatch.setattr(worker,'deliver',fail)
    now = utcnow()+timedelta(seconds=1)
    for attempt in range(1,6):
        assert process_once(WorkerSessionLocal,merchant=merchant,now=now)['attempted'] == 1
        assert process_once(WorkerSessionLocal,merchant=merchant,now=now)['attempted'] == 0
        now += timedelta(seconds=2**attempt)
    notification = rows(client,auth)[0]
    assert notification['status'] == 'dead_letter'
    assert client.post(BASE+'/'+notification['id']+'/replay',headers=auth,json={}).status_code == 200
    monkeypatch.setattr(worker,'deliver',original)
    assert process_once(WorkerSessionLocal,merchant=merchant,now=now)['delivered'] == 1
    detail = client.get(BASE+'/'+notification['id'],headers=auth).json()
    assert detail['attempt_count'] == len(detail['attempts']) == 6

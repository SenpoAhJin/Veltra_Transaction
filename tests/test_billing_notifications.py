"""Committed event snapshots, local delivery reliability and merchant authorization."""
from datetime import timedelta
from uuid import uuid4
import json
import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker
from backend.app import app, get_db, User, OutboxEvent, event, set_db_context, utcnow
from backend.billing_notifications import BillingNotification, NotificationAttempt, enqueue, php
from backend import notification_worker as worker
from test_credit_notes import prepare, credit, pay
from test_postgres_concurrency import _register

pytestmark = [pytest.mark.financial, pytest.mark.integration]
BASE = '/v1/billing/notifications'


def factory_for(client):
    dependency = app.dependency_overrides[get_db]()
    db = next(dependency)
    try:
        return sessionmaker(bind=db.get_bind(), expire_on_commit=False)
    finally:
        dependency.close()


def rows(client, auth):
    response = client.get(BASE, headers=auth)
    assert response.status_code == 200, response.text
    assert response.headers['Cache-Control'] == 'no-store'
    return response.json()['data']


def drain(factory, now=None):
    for _ in range(50):
        if not worker.process_once(factory, now=now)['attempted']:
            return
    pytest.fail('Unbounded notification work')


def test_events_snapshot_correct_amount_and_identity_without_network(client, auth, monkeypatch):
    import socket
    invoice = prepare(client, auth)
    assert pay(client, auth, invoice, 'tok_declined').status_code == 200
    key = uuid4().hex
    note = credit(client, auth, invoice, key=key).json()
    assert credit(client, auth, invoice, key=key).json() == note
    assert pay(client, auth, invoice).status_code == 200
    assert pay(client, auth, invoice).status_code == 200
    notifications = rows(client, auth)
    assert {n['notification_type'] for n in notifications} == {
        'invoice.created','invoice.payment_failed','credit_note.issued','invoice.paid'}
    assert len(notifications) == 4
    assert all(n['status'] == 'pending' and n['transport'] == 'synthetic' and not n['live_processing'] for n in notifications)
    factory = factory_for(client)
    merchant = client.get('/v1/me', headers=auth).json()['merchant_id']
    with factory() as db:
        set_db_context(db, merchant_id=merchant)
        for n in notifications:
            original = db.get(OutboxEvent,n['source_event_id'])
            assert original.merchant_id == merchant and original.event_type == n['notification_type']
            assert json.loads(original.payload)['data']['invoice_id'] == invoice['id']
            stored = db.get(BillingNotification,n['id'])
            assert stored.customer_id == stored.recipient == invoice['customer_id']
            assert '@' not in stored.recipient
        db.rollback()
    def forbidden(*args, **kwargs):
        pytest.fail('Notification attempted network delivery')
    # API request transport is local TestClient and does not need sockets.
    monkeypatch.setattr(socket,'create_connection',forbidden)
    drain(factory)
    drain(factory)  # restart/repoll cannot publish another message
    for n in rows(client,auth):
        detail = client.get(BASE+'/'+n['id'],headers=auth).json()
        assert detail['status'] == 'delivered' and detail['attempt_count'] == 1
        assert len(detail['attempts']) == 1 and detail['attempts'][0]['status'] == 'delivered'
        assert 'SYNTHETIC ONLY' in detail['body'] and 'not proof of a real payment' in detail['body']
        assert 'tok_' not in detail['body'] and 'Service adjustment' not in detail['body']
        if n['notification_type'] == 'invoice.paid':
            assert 'PHP 75.00' in detail['body'] and 'PAY-' in detail['body']
        if n['notification_type'] == 'credit_note.issued':
            assert 'PHP 25.00' in detail['body'] and 'PHP 75.00' in detail['body'] and note['number'] in detail['body']
        if n['notification_type'] == 'invoice.created':
            assert 'PHP 100.00' in detail['body']
    assert len(rows(client,auth)) == 4


def test_full_credit_uses_same_event_not_cash_paid(client, auth):
    invoice = prepare(client,auth)
    note = credit(client,auth,invoice,10000).json()
    notifications = rows(client,auth)
    credits = [n for n in notifications if n['credit_note_id'] == note['id']]
    assert len(credits) == 2 and len({n['source_event_id'] for n in credits}) == 1
    assert {n['notification_type'] for n in credits} == {'credit_note.issued','invoice.fully_credited'}
    full = next(n for n in credits if n['notification_type'] == 'invoice.fully_credited')
    body = client.get(BASE+'/'+full['id'],headers=auth).json()['body']
    assert 'not cash-paid' in body and 'no payment is currently required' in body
    assert client.get('/v1/ledger/entries',headers=auth).json() == []
    assert all(n['notification_type'] != 'invoice.paid' for n in notifications)


def test_void_and_subscription_cancellation_templates(client,auth):
    invoice = prepare(client,auth)
    assert client.post('/v1/invoices/'+invoice['id']+'/cancel',headers=auth,json={'reason':'Test void'}).status_code == 200
    assert 'invoice.voided' in {n['notification_type'] for n in rows(client,auth)}


def test_subscription_cancellation_template(client,auth):
    from test_subscription_changes import prepare as recurring
    sub,_,_ = recurring(client,auth,'tok_declined')
    assert client.post('/v1/subscriptions/'+sub['id']+'/cancel',headers=auth,json={'at_period_end':False}).status_code == 200
    kinds = {n['notification_type'] for n in rows(client,auth)}
    assert 'customer.subscription.canceled' in kinds
    assert 'invoice.paid' not in kinds


def test_rollback_removes_notification_and_event(client,auth,monkeypatch):
    invoice = prepare(client,auth)
    before = rows(client,auth)
    import backend.credit_notes as service
    original = service.event
    def fail_after_enqueue(*args,**kwargs):
        result = original(*args,**kwargs)
        args[0].flush()
        raise RuntimeError('Injected transaction rollback')
    monkeypatch.setattr(service,'event',fail_after_enqueue)
    with pytest.raises(ExceptionGroup):
        credit(client,auth,invoice,10000)
    assert rows(client,auth) == before
    assert client.get('/v1/invoices/'+invoice['id'],headers=auth).json()['status'] == 'open'


def test_retry_dead_letter_authorized_replay_and_preserved_attempts(client,auth,monkeypatch):
    prepare(client,auth)
    factory = factory_for(client)
    notification = rows(client,auth)[0]
    original = worker.deliver
    def fail(row):
        raise OSError('Sensitive details must never reach history')
    monkeypatch.setattr(worker,'deliver',fail)
    now = utcnow() + timedelta(seconds=1)
    for attempt in range(1,6):
        assert worker.process_once(factory,now=now)['attempted'] == 1
        detail = client.get(BASE+'/'+notification['id'],headers=auth).json()
        assert detail['attempt_count'] == attempt
        assert detail['status'] == ('dead_letter' if attempt == 5 else 'retry')
        assert detail['last_error'] == 'Synthetic local delivery failed'
        if attempt < 5:
            assert worker.process_once(factory,now=now)['attempted'] == 0
            now += timedelta(seconds=2**attempt)
    assert worker.process_once(factory,now=now+timedelta(days=1))['attempted'] == 0
    assert client.post(BASE+'/'+notification['id']+'/replay',headers=auth,json={}).status_code == 200
    monkeypatch.setattr(worker,'deliver',original)
    assert worker.process_once(factory,now=now+timedelta(days=1))['delivered'] == 1
    detail = client.get(BASE+'/'+notification['id'],headers=auth).json()
    assert len(detail['attempts']) == 6 and detail['status'] == 'delivered'
    assert client.post(BASE+'/'+notification['id']+'/replay',headers=auth,json={}).status_code == 409


def test_crash_after_claim_and_before_publication_commit(client,auth,monkeypatch):
    prepare(client,auth)
    factory = factory_for(client)
    now = utcnow() + timedelta(seconds=1)
    claimed = worker.claim(factory,now)
    assert claimed
    assert worker.process_once(factory,now=now)['attempted'] == 0
    # A process dying after its local adapter returns but before commit rolls
    # back publication/attempt together; the committed lease is recovered.
    original = worker.deliver
    def crash(row):
        raise SystemExit('Simulated abrupt exit')
    monkeypatch.setattr(worker,'deliver',crash)
    with pytest.raises(SystemExit):
        worker.process_once(factory,now=now+timedelta(seconds=61))
    assert rows(client,auth)[0]['status'] == 'processing'
    monkeypatch.setattr(worker,'deliver',original)
    assert worker.process_once(factory,now=now+timedelta(seconds=122))['delivered'] == 1
    assert worker.process_once(factory,now=now+timedelta(seconds=123))['attempted'] == 0
    detail = client.get(BASE+'/'+claimed[0],headers=auth).json()
    assert len(detail['attempts']) == 1 and detail['status'] == 'delivered'


def test_tenant_read_preview_replay_and_cursor_denial(client,auth):
    prepare(client,auth)
    notification = rows(client,auth)[0]
    other = _register(client)
    assert rows(client,other) == []
    assert client.get(BASE+'/'+notification['id'],headers=other).status_code == 404
    assert client.post(BASE+'/'+notification['id']+'/replay',headers=other,json={}).status_code == 404
    assert client.get(BASE+'?after='+notification['id'],headers=other).status_code == 404
    assert client.get(BASE).status_code == 401


@pytest.mark.parametrize('role',['viewer','developer','privacy_officer'])
def test_viewer_write_restrictions(client,auth,role):
    prepare(client,auth)
    notification = rows(client,auth)[0]
    merchant = client.get('/v1/me',headers=auth).json()['merchant_id']
    with factory_for(client)() as db:
        set_db_context(db,merchant_id=merchant)
        db.scalar(select(User).where(User.merchant_id==merchant)).role = role
        db.commit()
    assert client.get(BASE,headers=auth).status_code == 200
    assert client.post(BASE+'/preferences',headers=auth,json={'enabled':False}).status_code == 403
    assert client.post(BASE+'/'+notification['id']+'/replay',headers=auth,json={}).status_code == 403


def test_preferences_suppress_pending_and_new_messages_without_redirect(client,auth):
    invoice = prepare(client,auth)
    assert client.post(BASE+'/preferences',headers=auth,json={'enabled':False,'url':'https://example.test'}).status_code == 422
    assert client.post(BASE+'/preferences',headers=auth,json={'enabled':False}).status_code == 200
    factory = factory_for(client)
    worker.process_once(factory)
    assert rows(client,auth)[0]['status'] == 'suppressed'
    assert credit(client,auth,invoice).status_code == 201
    assert {n['status'] for n in rows(client,auth)} == {'suppressed'}
    assert client.post(BASE+'/preferences',headers=auth,json={'enabled':True}).status_code == 200
    drain(factory)
    assert {n['status'] for n in rows(client,auth)} == {'suppressed'}


def test_history_pagination_and_exact_php(client,auth):
    invoice = prepare(client,auth)
    assert credit(client,auth,invoice,10000).status_code == 201
    seen = []
    after = ''
    while True:
        page = client.get(BASE+'?limit=1&after='+after,headers=auth).json()
        seen += [n['id'] for n in page['data']]
        after = page['next']
        if not after: break
    assert len(set(seen)) == len(seen) == 3
    assert php(10000000000) == 'PHP 100,000,000.00'
    assert php(1) == 'PHP 0.01'


def test_reconsuming_same_source_preserves_snapshot_and_does_not_duplicate(client,auth):
    invoice = prepare(client,auth)
    notification = rows(client,auth)[0]
    assert pay(client,auth,invoice).status_code == 200
    merchant = client.get('/v1/me',headers=auth).json()['merchant_id']
    with factory_for(client)() as db:
        set_db_context(db,merchant_id=merchant)
        source = db.get(OutboxEvent,notification['source_event_id'])
        enqueue(db,source,json.loads(source.payload)['data'])
        db.commit()
    assert len(rows(client,auth)) == 2
    assert 'PHP 100.00 due' in client.get(BASE+'/'+notification['id'],headers=auth).json()['body']

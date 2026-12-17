"""Durable queue recovery through the existing payment and financial boundaries."""
from datetime import timedelta
from uuid import uuid4
import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker
from backend.app import app, get_db, utcnow, set_db_context, LedgerEntry, PaymentIntent
from backend import inbox_worker as worker
from backend.payment_methods import ProviderEventInbox, PaymentAttempt
from backend.inbox_models import InboxProcessingHistory
from test_payment_methods import payment, start, send_event, balances, METHODS


def queue(client, auth, monkeypatch, method='qr', **event_args):
    from backend import payment_methods
    pid = payment(client, auth)
    attempt = start(client, auth, pid, method, scenario='timeout').json()
    with monkeypatch.context() as patch:
        patch.setattr(payment_methods, 'process_event', lambda *args: None)
        receipt = send_event(client, auth, attempt, patch, key=uuid4().hex, **event_args)
        assert receipt.status_code == 202, receipt.text
        assert receipt.json()['status'] == 'pending'
    merchant = client.get('/v1/me', headers=auth).json()['merchant_id']
    with next(app.dependency_overrides[get_db]()) as db:
        factory = sessionmaker(bind=db.get_bind(), expire_on_commit=False)
    return factory, merchant, pid, receipt.json()['id'], attempt


@pytest.mark.parametrize('method', METHODS)
def test_automatic_worker_all_methods_and_financial_audit(client, auth, monkeypatch, method):
    factory, merchant, pid, receipt, attempt = queue(client, auth, monkeypatch, method)
    assert not balances(client, auth)
    assert worker.process_once(factory, merchant=merchant)['outcome'] == 'processed'
    assert worker.process_once(factory, merchant=merchant)['outcome'] == 'idle'
    assert len(balances(client, auth)) == 6
    fees = client.get('/v1/fees/summary', headers=auth).json()
    assert fees['total_platform_fees'] == 2000
    assert fees['allocations'][0]['seller_amount'] == 98000
    assert client.get('/v1/operations/integrity', headers=auth).json()['anomalies'] == []
    report = client.get('/v1/operations/inbox', headers=auth).json()
    assert report['counts']['processed'] == 1 and report['fresh_worker_count'] >= 1
    assert report['last_processed_at'] and 'payload' not in str(report)
    # Lost response after commit / replay after success cannot create another effect.
    assert client.post('/v1/simulator/events/' + receipt + '/retry', headers=auth).json()['status'] == 'processed'
    assert len(balances(client, auth)) == 6


def test_expired_claim_fences_old_owner_and_crash_after_commit(client, auth, monkeypatch):
    factory, merchant, pid, receipt, _ = queue(client, auth, monkeypatch)
    first = worker.claim(factory, merchant)
    assert worker.claim(factory, merchant) is None
    assert not balances(client, auth)
    with factory() as db:
        row = db.get(ProviderEventInbox, receipt)
        row.lease_until = utcnow() - timedelta(seconds=1)
        db.commit()
    second = worker.claim(factory, merchant)
    assert second[1] != first[1]
    assert worker.execute(factory, merchant, *first) == 'lost_lease'
    assert worker.execute(factory, merchant, *second) == 'processed'
    assert worker.execute(factory, merchant, *second) == 'lost_lease'
    assert len(balances(client, auth)) == 6


def test_rollback_before_commit_backoff_dead_letter_and_authorized_replay(client, auth, monkeypatch):
    factory, merchant, pid, receipt, _ = queue(client, auth, monkeypatch)
    original = worker.process_event
    def fail_after_posting(*args):
        original(*args)
        raise TimeoutError('do not expose sensitive payload or credentials')
    monkeypatch.setattr(worker, 'process_event', fail_after_posting)
    for count in range(1, 6):
        assert worker.process_once(factory, merchant=merchant)['outcome'] == ('dead_lettered' if count == 5 else 'retry_scheduled')
        assert not balances(client, auth)
        if count < 5:
            assert worker.claim(factory, merchant) is None
            with factory() as db:
                row = db.get(ProviderEventInbox, receipt)
                assert row.attempt_count == count
                assert (worker.aware(row.next_attempt_at) - utcnow()).total_seconds() > 0
                row.next_attempt_at = utcnow() - timedelta(seconds=1)
                db.commit()
    monkeypatch.setattr(worker, 'process_event', original)
    assert client.post('/v1/simulator/events/' + receipt + '/retry').status_code == 401
    other = client.post('/v1/auth/register', json={'merchant_name': 'Other Merchant',
        'email': 'other-worker@example.test', 'password': 'synthetic-password-123'}).json()
    assert client.post('/v1/simulator/events/' + receipt + '/retry', headers={
        'Authorization': 'Bearer ' + other['access_token']}).status_code == 404
    assert client.post('/v1/simulator/events/' + receipt + '/retry', headers=auth).json()['status'] == 'pending'
    assert worker.process_once(factory, merchant=merchant)['outcome'] == 'processed'
    assert len(balances(client, auth)) == 6
    with factory() as db:
        errors = db.scalars(select(InboxProcessingHistory.error_type)).all()
        assert 'TimeoutError' in errors and 'sensitive' not in str(errors)


@pytest.mark.parametrize('corrupt', ['payload', 'hash', 'attempt_mapping'])
def test_poison_event_isolated_without_financial_effect(client, auth, monkeypatch, corrupt):
    factory, merchant, pid, receipt, _ = queue(client, auth, monkeypatch)
    with factory() as db:
        row = db.get(ProviderEventInbox, receipt)
        if corrupt == 'payload': row.payload = '{bad input'
        elif corrupt == 'hash': row.payload_hash = '0' * 64
        else:
            another = start(client, auth, payment(client, auth), 'qr').json()
            row.attempt_id = another['id']
        db.commit()
    assert worker.process_once(factory, merchant=merchant)['outcome'] == 'dead_lettered'
    assert not balances(client, auth)
    queue(client, auth, monkeypatch)
    assert worker.process_once(factory, merchant=merchant)['outcome'] == 'processed'
    assert len(balances(client, auth)) == 6


@pytest.mark.parametrize('outcome,expected', [('failed','processed'),('unknown','processed'),('success','unmatched')])
def test_non_capture_notifications(client, auth, monkeypatch, outcome, expected):
    kwargs = {'outcome': outcome}
    if expected == 'unmatched': kwargs['amount'] = 999
    factory, merchant, pid, receipt, _ = queue(client, auth, monkeypatch, **kwargs)
    assert worker.process_once(factory, merchant=merchant)['outcome'] == expected
    assert not balances(client, auth)


def test_late_success_cannot_capture_expired_attempt(client, auth, monkeypatch):
    factory, merchant, pid, receipt, attempt = queue(client, auth, monkeypatch)
    with factory() as db:
        db.get(PaymentAttempt, attempt['id']).expires_at = utcnow() - timedelta(seconds=1)
        db.commit()
    assert worker.process_once(factory, merchant=merchant)['outcome'] == 'ignored'
    assert not balances(client, auth)


def test_read_only_auditor_detects_corrupt_ledger_and_diagnostics_age(client, auth, monkeypatch):
    factory, merchant, pid, receipt, _ = queue(client, auth, monkeypatch)
    with factory() as db:
        db.get(ProviderEventInbox, receipt).created_at = utcnow() - timedelta(hours=1)
        db.commit()
    report = client.get('/v1/operations/inbox', headers=auth).json()
    assert {'queue_age_exceeded','worker_heartbeat_stale'} <= set(report['alerts'])
    worker.process_once(factory, merchant=merchant)
    with factory() as db:
        entry = db.scalar(select(LedgerEntry))
        entry.amount += 1
        db.commit()
    report = client.get('/v1/operations/integrity', headers=auth).json()
    assert report['read_only'] and report['anomaly_count'] >= 1
    assert any(a['code'] == 'ledger_unbalanced_or_empty' for a in report['anomalies'])
    assert client.get('/v1/admin/operations/' + merchant, headers=auth).status_code == 403


def test_loaded_revision_is_stable_and_health_compatible(client):
    first = client.get('/health/runtime').json()
    assert first['source_digest'] and first['revision'] and first['pid']
    assert client.get('/health/runtime').json() == first
    assert client.get('/health').json() == {'status':'ok','mode':'simulated','live_processing':False}


def test_refund_reservation_payout_compensation_integrity(client, auth, monkeypatch):
    factory, merchant, pid, receipt, _ = queue(client, auth, monkeypatch, 'ewallet')
    worker.process_once(factory, merchant=merchant)
    allocation=client.get('/v1/fees/summary',headers=auth).json()['allocations'][0]
    assert client.post('/v1/connect/accounts/'+allocation['account_id']+'/payouts',headers={**auth,'Idempotency-Key':'payout'},json={'amount':98000}).status_code==201
    refund=client.post('/v1/payment_intents/'+pid+'/refunds',headers={**auth,'Idempotency-Key':'pending'},json={'amount':50000,'scenario':'pending'})
    assert refund.status_code==201
    assert client.get('/v1/operations/integrity',headers=auth).json()['anomalies']==[]
    assert client.post('/v1/payment_intents/'+pid+'/refunds/'+refund.json()['id']+'/resolve',headers=auth,json={'outcome':'success'}).status_code==200
    assert client.get('/v1/operations/integrity',headers=auth).json()['anomalies']==[]


def test_adapter_contract_and_activation_gates(client, auth):
    from backend.provider_adapter import adapter_for, UnsupportedOperation, SyntheticAdapter, Capabilities
    from backend.payment_methods import AttemptIn
    adapter=adapter_for()
    assert adapter.capabilities().methods==frozenset(METHODS)
    assert not adapter.capabilities().live
    with pytest.raises(UnsupportedOperation): adapter_for('production')
    with pytest.raises(UnsupportedOperation): adapter_for('provider_test','unapproved')
    pid=payment(client,auth)
    merchant=client.get('/v1/me',headers=auth).json()['merchant_id']
    with next(app.dependency_overrides[get_db]()) as db:
        intent=adapter.retrieve_payment(db,merchant,pid)
        attempt=adapter.create_payment(db,intent,AttemptIn(method_id='card',scenario='authorization'),'adapter-key')
        assert attempt.status=='requires_capture'
        adapter.capture_payment(db,intent,attempt)
        db.commit()
    assert len(balances(client,auth))==6
    class FakeApprovalProvider(SyntheticAdapter):
        def capabilities(self):
            return Capabilities(frozenset({'qr'}), frozenset({'create','retrieve','confirm','cancel','verify_event'}))
    fake=FakeApprovalProvider()
    fake_pid=payment(client,auth)
    with next(app.dependency_overrides[get_db]()) as db:
        intent=fake.retrieve_payment(db,merchant,fake_pid)
        attempt=fake.create_payment(db,intent,AttemptIn(method_id='qr'),'fake-provider')
        with pytest.raises(UnsupportedOperation): fake.capture_payment(db,intent,attempt)
        with pytest.raises(UnsupportedOperation): fake.create_payment(db,intent,AttemptIn(method_id='card'),'unsupported-method')
        fake.cancel_payment(db,intent,attempt)
        assert attempt.status=='canceled'
        db.commit()
    assert len(balances(client,auth))==6
    import hmac, hashlib
    raw=b'{"synthetic":true}';timestamp=str(int(utcnow().timestamp()))
    signature=hmac.new(b'fake-provider-key',timestamp.encode()+b'.'+raw,hashlib.sha256).hexdigest()
    for provider in [adapter,fake]:
        assert provider.verify_event(raw,timestamp,signature,'fake-provider-key',utcnow().timestamp())
        assert not provider.verify_event(raw+b' ',timestamp,signature,'fake-provider-key',utcnow().timestamp())
        assert not provider.verify_event(raw,timestamp,signature,'fake-provider-key',utcnow().timestamp()+301)
        assert not provider.verify_event(raw,timestamp,'\u00ff','fake-provider-key',utcnow().timestamp())


def test_ask_uses_pending_confirmation_evidence(client, auth, monkeypatch):
    queue(client,auth,monkeypatch)
    pid=client.get('/v1/payment_intents',headers=auth).json()[0]['id']
    response=client.post('/v1/intelligence/ask',headers=auth,json={'question':'Why Is This Payment Still Processing?', 'context':{'type':'payment','id':pid}})
    assert response.status_code==200,response.text
    assert 'confirmation arrived' in response.json()['answer']
    assert response.json()['read_only']

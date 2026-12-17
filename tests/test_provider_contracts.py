"""Contracts delegate to persisted simulator accounting; fake differences fail closed."""
import json
from uuid import uuid4

from fastapi import HTTPException
import pytest
from sqlalchemy import select

from backend.app import app, get_db, User, RefundIn, SettlementImportIn
from backend.provider_adapter import SyntheticAdapter, UnsupportedOperation
from test_payment_methods import payment, start, balances

pytestmark = [pytest.mark.financial, pytest.mark.security]


def test_refund_query_and_settlement_contracts_use_actual_financial_records(client, auth):
    pid = payment(client, auth)
    start(client, auth, pid)
    merchant = client.get('/v1/me', headers=auth).json()['merchant_id']
    adapter = SyntheticAdapter()
    with next(app.dependency_overrides[get_db]()) as db:
        user = db.scalar(select(User).where(User.merchant_id == merchant))
        refund = adapter.refund_payment(db, user, pid, RefundIn(amount=25000), 'adapter-refund')
        assert refund['status'] == 'succeeded'
        assert adapter.refund_payment(db, user, pid, RefundIn(amount=25000), 'adapter-refund') == refund
        assert adapter.retrieve_refund(db, user, refund['id']) == refund
        other = User(id=str(uuid4()), merchant_id=str(uuid4()), role='owner')
        with pytest.raises(HTTPException) as error: adapter.retrieve_refund(db, other, refund['id'])
        assert error.value.status_code == 404
        request = SettlementImportIn(source_id='adapter-settlement', rows=[{
            'external_id': 'synthetic-row', 'payment_intent_id': pid, 'amount': 75000, 'currency': 'PHP'}])
        batch = adapter.import_settlement(db, user, request)
        assert batch['rows'][0]['status'] == 'matched'
        assert adapter.import_settlement(db, user, request)['id'] == batch['id']
        assert adapter.reconcile(db, user, batch['id'])['id'] == batch['id']
        request.rows[0].amount = 74999
        with pytest.raises(HTTPException) as conflict: adapter.import_settlement(db, user, request)
        assert conflict.value.status_code == 409
    assert client.get('/v1/operations/integrity', headers=auth).json()['anomalies'] == []


def test_manual_authorization_contract_preserves_capture_boundary(client, auth):
    from backend.payment_methods import AttemptIn
    pid = payment(client, auth)
    merchant = client.get('/v1/me', headers=auth).json()['merchant_id']
    adapter = SyntheticAdapter()
    with next(app.dependency_overrides[get_db]()) as db:
        intent = adapter.retrieve_payment(db, merchant, pid)
        attempt = adapter.create_payment(db, intent, AttemptIn(method_id='card', scenario='authentication_required', capture_mode='manual'), 'auth-contract')
        adapter.authorize_payment(db, intent, attempt)
        assert attempt.status == 'requires_capture' and intent.status != 'succeeded'
        db.commit()
    assert not balances(client, auth)
    with next(app.dependency_overrides[get_db]()) as db:
        from backend.payment_methods import latest
        intent = adapter.retrieve_payment(db, merchant, pid)
        adapter.capture_payment(db, intent, latest(db, intent))
        db.commit()
    assert len(balances(client, auth)) == 6


def test_dispute_mapping_and_import_are_idempotent_and_method_specific(client, auth):
    pid = payment(client, auth)
    start(client, auth, pid)
    merchant = client.get('/v1/me', headers=auth).json()['merchant_id']
    adapter = SyntheticAdapter()
    request = adapter.map_dispute(json.dumps({'payment_intent_id': pid, 'processor_reference': 'synthetic-contract',
        'amount': 1000, 'reason': 'Synthetic customer dispute'}))
    with next(app.dependency_overrides[get_db]()) as db:
        user = db.scalar(select(User).where(User.merchant_id == merchant))
        dispute = adapter.create_dispute(db, user, request)
        assert adapter.create_dispute(db, user, request)['id'] == dispute['id']
    assert 'dispute' in adapter.method_capabilities('card')
    for method in ('qr', 'bank_transfer', 'virtual_account', 'ewallet', 'bank_redirect'):
        assert not {'capture', 'authorize', 'dispute'} & adapter.method_capabilities(method)
    for method in ('bank_transfer', 'virtual_account'):
        assert 'refund' not in adapter.method_capabilities(method)
    class NoRefundProvider(SyntheticAdapter):
        def method_capabilities(self, method):
            return super().method_capabilities(method) - {'refund'}
    with next(app.dependency_overrides[get_db]()) as db:
        user = db.scalar(select(User).where(User.merchant_id == merchant))
        with pytest.raises(UnsupportedOperation): NoRefundProvider().refund_payment(db, user, pid, RefundIn(amount=100), 'denied')


def test_event_schema_and_error_policy_do_not_invent_success():
    adapter = SyntheticAdapter()
    assert adapter.classify_error(429, '99999').retry_after_seconds == 300
    assert adapter.classify_error(429, 'invalid').retry_after_seconds == 1
    assert adapter.classify_error(None).category == 'outcome_unknown'
    assert adapter.classify_error(503).retryable
    assert not adapter.classify_error(409).retryable
    assert not adapter.classify_error(401).retryable
    with pytest.raises(ValueError): adapter.map_event(b'{"livemode": true}')

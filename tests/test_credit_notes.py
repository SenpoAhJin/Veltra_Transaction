"""Commercial credits preserve issued evidence and never imply a refund."""
from uuid import uuid4
import json
import pytest
from sqlalchemy import select
from backend.app import app, get_db, OutboxEvent, User, set_db_context
from backend.credit_notes import CreditNote
from test_billing import setup_billing

pytestmark = pytest.mark.financial


def prepare(client, auth):
    customer, _, price = setup_billing(client, auth, amount=10000)
    res = client.post('/v1/invoices', headers={**auth, 'Idempotency-Key': uuid4().hex},
        json={'customer_id': customer['id'], 'lines': [{'price_id': price['id'], 'quantity': 1}]})
    assert res.status_code == 201, res.text
    return res.json()


def credit(client, auth, invoice, amount=2500, key=None, **extra):
    return client.post(f"/v1/invoices/{invoice['id']}/credit-notes",
        headers={**auth, 'Idempotency-Key': key or uuid4().hex},
        json={'amount': amount, 'reason': 'Service adjustment', 'currency': 'PHP', **extra})


def pay(client, auth, invoice, token='tok_success'):
    return client.post(f"/v1/invoices/{invoice['id']}/pay",
        headers={**auth, 'Idempotency-Key': uuid4().hex}, json={'payment_token': token})


def inspect(client, auth, invoice):
    return client.get(f"/v1/invoices/{invoice['id']}", headers=auth).json()


def test_partial_credit_adjusted_payment_refund_and_append_only_evidence(client, auth):
    invoice = prepare(client, auth)
    assert pay(client, auth, invoice, 'tok_declined').status_code == 200
    before = inspect(client, auth, invoice)
    key = uuid4().hex
    issued = credit(client, auth, invoice, key=key)
    assert issued.status_code == 201, issued.text
    note = issued.json()
    assert note['status'] == 'issued' and note['effect'] == 'reduce_amount_due'
    assert note['refund_status'] == 'not_requested'
    assert 'request_hash' not in note and 'idempotency_key' not in note and 'actor_id' not in note
    assert credit(client, auth, invoice, key=key).json() == note
    assert credit(client, auth, invoice, 2501, key=key).status_code == 409
    current = inspect(client, auth, invoice)
    assert current['amount_due'] == 7500 and current['credited_amount'] == 2500
    for field in ('total', 'subtotal', 'lines', 'payment_intent_id', 'attempt_count', 'paid_at'):
        assert current[field] == before[field]
    assert client.get('/v1/ledger/entries', headers=auth).json() == []
    assert client.post(f"/v1/payment_intents/{before['payment_intent_id']}/confirm", headers=auth,
                       json={'payment_token': 'tok_success'}).status_code == 409
    paid = pay(client, auth, invoice)
    assert paid.status_code == 200, paid.text
    assert paid.json()['captured_amount'] == 7500 and paid.json()['amount_due'] == 0
    assert paid.json()['total'] == 10000 and paid.json()['status'] == 'paid'
    assert credit(client, auth, invoice, key=key).json() == note
    assert credit(client, auth, invoice, 1).status_code == 409
    assert pay(client, auth, invoice).status_code == 200
    entries = client.get('/v1/ledger/entries', headers=auth).json()
    assert len(entries) == 2 and {x['amount'] for x in entries} == {7500}
    refund = client.post(f"/v1/payment_intents/{paid.json()['payment_intent_id']}/refunds",
        headers={**auth, 'Idempotency-Key': uuid4().hex}, json={'amount': 7501})
    assert refund.status_code == 422
    refund_key = uuid4().hex
    for _ in range(2):
        refund = client.post(f"/v1/payment_intents/{paid.json()['payment_intent_id']}/refunds",
            headers={**auth, 'Idempotency-Key': refund_key}, json={'amount': 7500})
        assert refund.status_code == 201, refund.text
    entries = client.get('/v1/ledger/entries', headers=auth).json()
    assert len(entries) == 4
    assert sum(x['amount'] for x in entries if x['side']=='debit') == sum(x['amount'] for x in entries if x['side']=='credit')
    assert client.get(f"/v1/credit-notes/{note['id']}", headers=auth).json() == note
    assert len(client.get(f"/v1/invoices/{invoice['id']}/credit-notes", headers=auth).json()) == 1
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        set_db_context(db, merchant_id=client.get('/v1/me', headers=auth).json()['merchant_id'])
        events = db.scalars(select(OutboxEvent).where(OutboxEvent.event_type == 'credit_note.issued',
            OutboxEvent.merchant_id == db.get(CreditNote, note['id']).merchant_id)).all()
        assert len(events) == 1
        payload = json.loads(events[0].payload)['data']
        assert payload['amount_due'] == 7500 and payload['actor_id']
    finally:
        generator.close()


def test_full_credit_is_not_cash_paid_and_preserves_original(client, auth):
    invoice = prepare(client, auth)
    assert credit(client, auth, invoice, 4000).status_code == 201
    assert credit(client, auth, invoice, 6001).status_code == 422
    assert credit(client, auth, invoice, 6000).status_code == 201
    current = inspect(client, auth, invoice)
    assert current['status'] == 'credited' and current['paid_at'] is None
    assert current['amount_due'] == current['captured_amount'] == 0
    assert current['total'] == 10000 and current['lines'] == invoice['lines']
    assert current['payment_intent_id'] is None
    assert pay(client, auth, invoice).status_code == 422
    assert credit(client, auth, invoice, 1).status_code == 409
    assert client.get('/v1/ledger/entries', headers=auth).json() == []


@pytest.mark.parametrize('amount', [0, -1, 10001, 1.5, True, '100', 10_000_000_001])
def test_invalid_amounts(client, auth, amount):
    assert credit(client, auth, prepare(client, auth), amount).status_code == 422


@pytest.mark.parametrize('extra', [{'currency':'USD'}, {'currency':'php'}, {'reason':'     '}])
def test_invalid_details(client, auth, extra):
    assert credit(client, auth, prepare(client, auth), **extra).status_code == 422


def test_void_invoice_rejects_credit_and_replay_survives_void(client, auth):
    invoice = prepare(client, auth)
    key = uuid4().hex
    note = credit(client, auth, invoice, key=key).json()
    assert client.post(f"/v1/invoices/{invoice['id']}/cancel", headers=auth,
        json={'reason': 'Invoice no longer required'}).status_code == 200
    assert credit(client, auth, invoice).status_code == 409
    assert credit(client, auth, invoice, key=key).json() == note
    assert inspect(client, auth, invoice)['amount_due'] == 0


@pytest.mark.parametrize('role,expected', [('owner',201),('finance',201),('viewer',403),('developer',403),('privacy_officer',403)])
def test_financial_roles(client, auth, role, expected):
    invoice = prepare(client, auth)
    merchant = client.get('/v1/me', headers=auth).json()['merchant_id']
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        set_db_context(db, merchant_id=merchant)
        db.scalar(select(User).where(User.merchant_id==merchant)).role = role
        db.commit()
    finally:
        generator.close()
    assert credit(client, auth, invoice).status_code == expected


def test_tenant_and_missing_invoice(client, auth):
    from test_postgres_concurrency import _register
    invoice = prepare(client, auth)
    note = credit(client, auth, invoice).json()
    other = _register(client)
    assert credit(client, other, invoice).status_code == 404
    for suffix in ('/credit-notes','/balance'):
        assert client.get(f"/v1/invoices/{invoice['id']}"+suffix, headers=other).status_code == 404
    assert client.get(f"/v1/credit-notes/{note['id']}",headers=other).status_code == 404
    assert credit(client, auth, {'id':str(uuid4())}).status_code == 404
    assert client.post(f"/v1/invoices/{invoice['id']}/credit-notes",
        headers={'Idempotency-Key':uuid4().hex},json={'amount':1,'reason':'No authorization'}).status_code == 401


@pytest.mark.parametrize('cancel', [False,True])
def test_full_recurring_credit_clears_debt_without_reactivating_cancellation(client, auth, cancel):
    from test_subscription_changes import prepare as recurring
    sub, _, _ = recurring(client, auth, 'tok_declined')
    invoice = client.get('/v1/invoices',headers=auth).json()[0]
    if cancel:
        assert client.post(f"/v1/subscriptions/{sub['id']}/cancel",headers=auth,json={'at_period_end':False}).status_code == 200
    assert credit(client, auth, invoice, invoice['total']).status_code == 201
    current = inspect(client, auth, invoice)
    assert current['period_start'] == invoice['period_start'] and current['period_end'] == invoice['period_end']
    assert current['subscription_id'] == sub['id'] and current['status'] == 'credited'
    assert client.get('/v1/subscriptions',headers=auth).json()[0]['status'] == ('canceled' if cancel else 'active')
    assert client.get('/v1/ledger/entries',headers=auth).json() == []


def test_outbox_failure_rolls_back_note_and_invoice(client, auth, monkeypatch):
    import backend.credit_notes as service
    invoice = prepare(client, auth)
    original = service.event
    def fail(*args, **kwargs):
        raise RuntimeError('Injected outbox failure')
    monkeypatch.setattr(service,'event',fail)
    with pytest.raises(ExceptionGroup) as failure:
        credit(client, auth, invoice,10000)
    def messages(error):
        return ' '.join(messages(e) for e in error.exceptions) if isinstance(error,BaseExceptionGroup) else str(error)
    assert 'Injected outbox failure' in messages(failure.value)
    monkeypatch.setattr(service,'event',original)
    assert inspect(client,auth,invoice)['status']=='open'
    assert inspect(client,auth,invoice)['credited_amount']==0
    assert client.get(f"/v1/invoices/{invoice['id']}/credit-notes",headers=auth).json()==[]


def test_saved_method_retries_cannot_collect_old_invoice_intents(client,auth):
    customer,_,price=setup_billing(client,auth,interval='monthly',amount=10000)
    consent=client.post('/v1/payment_method_consents',headers=auth,json={
        'customer_id':customer['id'],'scope':'synthetic_recurring','consent':True}).json()
    response=client.post('/v1/subscriptions',headers={**auth,'Idempotency-Key':uuid4().hex},json={
        'customer_id':customer['id'],'price_id':price['id'],'payment_token':'tok_declined',
        'saved_method_reference':consent['reference']})
    assert response.status_code==201,response.text
    invoice=client.get('/v1/invoices',headers=auth).json()[0]
    stale=invoice['payment_intent_id']
    assert credit(client,auth,invoice).status_code==201
    for _ in range(2):
        response=client.post(f'/v1/payment_intents/{stale}/attempts',headers={**auth,'Idempotency-Key':uuid4().hex},
            json={'method_id':'card','scenario':'success'})
        assert response.status_code==409,response.text
        if inspect(client,auth,invoice)['status']!='paid':
            assert pay(client,auth,invoice).status_code==200
    current=inspect(client,auth,invoice)
    assert current['captured_amount']==7500 and current['credited_amount']==2500
    entries=client.get('/v1/ledger/entries',headers=auth).json()
    assert len(entries)==6 and sorted(e['amount'] for e in entries)==[150,150,7350,7350,7500,7500]
    assert sum(e['amount'] for e in entries if e['side']=='debit')==sum(e['amount'] for e in entries if e['side']=='credit')
    summary=client.get('/v1/fees/summary',headers=auth).json()
    assert summary['total_platform_fees']==150 and len(summary['allocations'])==1
    refund=client.post(f"/v1/payment_intents/{current['payment_intent_id']}/refunds",
        headers={**auth,'Idempotency-Key':uuid4().hex},json={'amount':7500})
    assert refund.status_code==201,refund.text
    summary=client.get('/v1/fees/summary',headers=auth).json()
    assert summary['refunded_platform_fees']==150 and len(summary['compensations'])==1


@pytest.mark.parametrize('state',['processing','requires_action','requires_capture','succeeded'])
def test_uncertain_or_captured_linked_payment_blocks_adjustment(client,auth,state):
    from backend.app import PaymentIntent
    invoice=prepare(client,auth)
    assert pay(client,auth,invoice,'tok_declined').status_code==200
    intent=inspect(client,auth,invoice)['payment_intent_id']
    generator=app.dependency_overrides[get_db]()
    db=next(generator)
    try:
        payment=db.get(PaymentIntent,intent)
        payment.status=state
        db.commit()
    finally:
        generator.close()
    response=credit(client,auth,invoice)
    assert response.status_code==409,response.text
    assert inspect(client,auth,invoice)['credited_amount']==0

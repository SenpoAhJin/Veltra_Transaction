"""Deferred billing contract: immutable old invoices and cancellation precedence."""
from uuid import uuid4
from datetime import datetime
import pytest
from test_billing import setup_billing
from backend.billing import aware

pytestmark = pytest.mark.financial


def catalog_price(client, auth, interval='yearly', amount=42000):
    product = client.post('/v1/products', headers=auth, json={'name': 'Next plan'}).json()
    response = client.post('/v1/prices', headers=auth, json={
        'product_id': product['id'], 'unit_amount': amount, 'interval': interval})
    assert response.status_code == 201, response.text
    return response.json()


def prepare(client, auth, token='tok_success'):
    customer, _, old = setup_billing(client, auth, interval='monthly', amount=3500)
    new = catalog_price(client, auth)
    response = client.post('/v1/subscriptions', headers={**auth, 'Idempotency-Key': uuid4().hex},
        json={'customer_id': customer['id'], 'price_id': old['id'], 'payment_token': token})
    assert response.status_code == 201, response.text
    return response.json(), old, new


def schedule(client, auth, sub, price, key=None):
    return client.post(f"/v1/subscriptions/{sub['id']}/changes",
        headers={**auth, 'Idempotency-Key': key or uuid4().hex}, json={'price_id': price['id']})


def test_next_cycle_change_preserves_paid_history_and_applies_once(client, auth):
    sub, old, new = prepare(client, auth)
    path = f"/v1/subscriptions/{sub['id']}"
    before = client.get('/v1/invoices', headers=auth).json()
    key = uuid4().hex
    change = schedule(client, auth, sub, new, key)
    assert change.status_code == 201, change.text
    assert aware(datetime.fromisoformat(change.json()['effective_at'])) == aware(datetime.fromisoformat(sub['current_period_end']))
    assert schedule(client, auth, sub, new, key).json()['id'] == change.json()['id']
    assert schedule(client, auth, sub, old, key).status_code == 409
    assert schedule(client, auth, sub, new).status_code == 409
    assert client.get('/v1/invoices', headers=auth).json() == before
    preview = client.get(path + '/renewal-preview', headers=auth).json()
    assert preview['amount'] == 42000 and preview['interval'] == 'yearly'
    assert preview['renewal_blocked_by'] is None and preview['proration'] is False
    advanced = client.post('/v1/billing/clock/advance', headers=auth, json={'days': 32})
    assert advanced.status_code == 200, advanced.text
    assert advanced.json()['subscription_invoices_processed'] == 1
    invoices = client.get('/v1/invoices', headers=auth).json()
    assert len(invoices) == 2
    assert next(i for i in invoices if i['id'] == before[0]['id']) == before[0]
    renewed = next(i for i in invoices if i['id'] != before[0]['id'])
    assert renewed['total'] == 42000 and renewed['lines'][0]['price_id'] == new['id']
    assert aware(datetime.fromisoformat(renewed['period_start'])) == aware(datetime.fromisoformat(sub['current_period_end']))
    history = client.get(path + '/changes', headers=auth).json()
    assert len(history) == 1 and history[0]['status'] == 'applied'
    assert history[0]['resolved_at'] is not None
    assert schedule(client, auth, sub, new, key).json()['status'] == 'applied'
    assert client.post('/v1/billing/clock/advance', headers=auth, json={'days': 1}).json()['subscription_invoices_processed'] == 0


@pytest.mark.parametrize('at_period_end', [True, False])
def test_cancellation_discards_change_without_collecting_arrears(client, auth, at_period_end):
    sub, old, new = prepare(client, auth, 'tok_declined')
    path = f"/v1/subscriptions/{sub['id']}"
    assert schedule(client, auth, sub, new).status_code == 201
    assert client.get(path + '/renewal-preview', headers=auth).json()['renewal_blocked_by'] == 'past_due'
    assert client.post(path + '/cancel', headers=auth, json={'at_period_end': at_period_end}).status_code == 200
    assert schedule(client, auth, sub, new).status_code == 409
    assert client.post('/v1/billing/clock/advance', headers=auth, json={'days': 32}).json()['subscription_invoices_processed'] == 0
    history = client.get(path + '/changes', headers=auth).json()
    assert history[0]['status'] == 'canceled' and history[0]['reason'] == 'subscription_canceled'
    invoices = client.get('/v1/invoices', headers=auth).json()
    assert len(invoices) == 1 and invoices[0]['total'] == old['unit_amount']
    assert invoices[0]['attempt_count'] == 1 and invoices[0]['status'] == 'open'
    assert client.get('/v1/ledger/entries', headers=auth).json() == []


def test_cancel_change_and_schedule_again_preserves_history(client, auth):
    sub, _, new = prepare(client, auth)
    path = f"/v1/subscriptions/{sub['id']}"
    assert schedule(client, auth, sub, new).status_code == 201
    for _ in range(2):
        assert client.post(path + '/changes/cancel', headers=auth).status_code == 200
    assert schedule(client, auth, sub, new).status_code == 201
    history = client.get(path + '/changes', headers=auth).json()
    assert len(history) == 2 and {h['status'] for h in history} == {'scheduled', 'canceled'}


def test_change_rejects_foreign_and_one_time_prices_and_foreign_subscription(client, auth):
    from test_postgres_concurrency import _register
    sub, old, _ = prepare(client, auth)
    other = _register(client)
    _, _, foreign = setup_billing(client, other, interval='monthly')
    once = catalog_price(client, auth, 'one_time')
    assert schedule(client, auth, sub, foreign).status_code == 422
    assert schedule(client, auth, sub, once).status_code == 422
    assert schedule(client, auth, sub, old).status_code == 409
    assert schedule(client, other, sub, foreign).status_code == 404
    for suffix in ['/changes', '/renewal-preview']:
        assert client.get(f"/v1/subscriptions/{sub['id']}" + suffix, headers=other).status_code == 404


def test_unavailable_target_is_canceled_and_old_price_renews(client, auth):
    from backend.app import app, get_db, Price
    sub, old, new = prepare(client, auth)
    assert schedule(client, auth, sub, new).status_code == 201
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        db.get(Price, new['id']).active = False
        db.commit()
    finally:
        generator.close()
    result = client.post('/v1/billing/clock/advance', headers=auth, json={'days': 32})
    assert result.status_code == 200, result.text
    history = client.get(f"/v1/subscriptions/{sub['id']}/changes", headers=auth).json()
    assert history[0]['reason'] == 'target_price_unavailable'
    assert all(i['total'] == old['unit_amount'] for i in client.get('/v1/invoices', headers=auth).json())


def test_explicit_declined_payment_cannot_reactivate_canceled_subscription(client, auth):
    sub, _, _ = prepare(client, auth, 'tok_declined')
    path = f"/v1/subscriptions/{sub['id']}"
    assert client.post(path + '/cancel', headers=auth, json={'at_period_end': False}).status_code == 200
    invoice = client.get('/v1/invoices', headers=auth).json()[0]
    response = client.post(f"/v1/invoices/{invoice['id']}/pay", headers={**auth, 'Idempotency-Key': uuid4().hex},
        json={'payment_token': 'tok_declined'})
    assert response.status_code == 200 and response.json()['attempt_count'] == 2
    current = client.get('/v1/subscriptions', headers=auth).json()[0]
    assert current['status'] == 'canceled' and current['next_payment_attempt_at'] is None
    assert client.post('/v1/billing/clock/advance', headers=auth, json={'days': 32}).json()['subscription_invoices_processed'] == 0
    assert client.get('/v1/ledger/entries', headers=auth).json() == []


def test_viewer_can_inspect_but_cannot_change_subscription(client, auth):
    from backend.app import app, get_db, User
    from sqlalchemy import select
    sub, _, new = prepare(client, auth)
    member = client.post('/v1/security/members', headers=auth, json={
        'email': 'billing-viewer@example.test', 'password': 'synthetic-viewer-password',
        'role': 'viewer', 'reason': 'Verify billing read-only permissions'})
    assert member.status_code == 201, member.text
    response = client.post('/v1/auth/login', json={
        'email': 'billing-viewer@example.test', 'password': 'synthetic-viewer-password'})
    assert response.status_code == 200, response.text
    viewer = {'Authorization': 'Bearer ' + response.json()['access_token']}
    path = f"/v1/subscriptions/{sub['id']}"
    assert client.get(path + '/renewal-preview', headers=viewer).status_code == 200
    assert client.get(path + '/changes', headers=viewer).status_code == 200
    assert schedule(client, viewer, sub, new).status_code == 403
    assert client.post(path + '/changes/cancel', headers=viewer).status_code == 403
    assert client.get(path + '/changes').status_code == 401

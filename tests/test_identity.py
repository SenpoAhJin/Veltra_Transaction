from datetime import timedelta

import pytest
from sqlalchemy import select

from backend.app import User, get_db, utcnow
from backend.identity_api import VerificationCase

pytestmark = [pytest.mark.security, pytest.mark.integration]

SUBMISSION = {'business_label': 'syn_business_shop', 'individual_reference': 'syn_person_owner',
              'ownership_reference': 'syn_owner_shop'}


def modify(client, callback):
    dependency = client.app.dependency_overrides[get_db]()
    db = next(dependency)
    try:
        callback(db)
        db.commit()
    finally:
        dependency.close()


@pytest.fixture
def reviewer(client):
    result = client.post('/v1/auth/register', json={'merchant_name': 'Platform Review',
        'email': 'reviewer@example.test', 'password': 'synthetic-review-password'})
    def grant(db):
        db.scalar(select(User).where(User.email == 'reviewer@example.test')).role = 'platform_reviewer'
    modify(client, grant)
    return {'Authorization': 'Bearer ' + result.json()['access_token']}


def decide(client, reviewer, merchant, action):
    return client.post(f'/v1/admin/identity/{merchant}/review', headers=reviewer,
                       json={'action': action, 'reason': 'Synthetic case review reason'})


def test_identity_lifecycle_capability_and_audit(client, auth, reviewer):
    merchant = client.get('/v1/me', headers=auth).json()['merchant_id']
    assert client.get('/v1/identity', headers=auth).json()['state'] == 'NOT_STARTED'
    payment = client.post('/v1/payment_intents', headers={**auth, 'Idempotency-Key': 'verify-charge'},
                          json={'amount': 1000}).json()
    assert client.post('/v1/identity/submit', headers=auth, json=SUBMISSION).json()['state'] == 'PENDING'
    assert client.post('/v1/identity/submit', headers=auth, json=SUBMISSION).status_code == 409
    path = f"/v1/payment_intents/{payment['id']}/confirm"
    assert client.post(path, headers=auth, json={'payment_token': 'tok_success'}).status_code == 403
    assert client.get('/v1/ledger/entries', headers=auth).json() == []
    assert decide(client, reviewer, merchant, 'approve').status_code == 409
    assert decide(client, reviewer, merchant, 'assign').json()['state'] == 'UNDER_REVIEW'
    assert decide(client, reviewer, merchant, 'request_information').json()['state'] == 'ADDITIONAL_INFORMATION_REQUIRED'
    assert client.post('/v1/identity/submit', headers=auth, json=SUBMISSION).status_code == 200
    assert decide(client, reviewer, merchant, 'assign').status_code == 200
    assert decide(client, reviewer, merchant, 'approve').json()['charge_capability'] == 'active'
    assert client.post(path, headers=auth, json={'payment_token': 'tok_success'}).json()['status'] == 'succeeded'
    assert decide(client, reviewer, merchant, 'restrict').json()['state'] == 'RESTRICTED'
    # Restrictions must never prevent returning simulated money to the customer.
    refund = client.post(f"/v1/payment_intents/{payment['id']}/refunds",
        headers={**auth, 'Idempotency-Key': 'restricted-refund'}, json={'amount': 500})
    assert refund.status_code == 201
    assert client.post('/v1/identity/submit', headers=auth, json=SUBMISSION).status_code == 409
    assert decide(client, reviewer, merchant, 'reopen').status_code == 200
    rows = client.get('/v1/identity/history', headers=auth).json()
    assert len(rows) == 8
    assert all(r['actor_id'] and r['role'] and r['reason'] and r['created_at'] for r in rows)
    assert client.get('/v1/identity/history', headers=reviewer).json() == []


def test_identity_authorization_and_synthetic_only(client, auth, reviewer):
    merchant = client.get('/v1/me', headers=auth).json()['merchant_id']
    assert decide(client, auth, merchant, 'approve').status_code == 403
    own = client.get('/v1/me', headers=reviewer).json()['merchant_id']
    assert decide(client, reviewer, own, 'assign').status_code == 403
    assert decide(client, reviewer, 'missing', 'assign').status_code == 404
    assert client.post('/v1/identity/submit', headers=auth,
                       json={**SUBMISSION, 'passport': 'forbidden'}).status_code == 422
    assert client.post('/v1/identity/submit', headers=auth,
                       json={**SUBMISSION, 'individual_reference': 'actual-id-123'}).status_code == 422
    assert client.get('/v1/identity').status_code == 401


def test_identity_rejection_expiration_and_reverification(client, auth, reviewer):
    merchant = client.get('/v1/me', headers=auth).json()['merchant_id']
    client.post('/v1/identity/submit', headers=auth, json=SUBMISSION)
    decide(client, reviewer, merchant, 'assign')
    assert decide(client, reviewer, merchant, 'reject').json()['state'] == 'REJECTED'
    client.post('/v1/identity/submit', headers=auth, json=SUBMISSION)
    decide(client, reviewer, merchant, 'assign')
    decide(client, reviewer, merchant, 'approve')
    def expire(db):
        db.get(VerificationCase, merchant).expires_at = utcnow() - timedelta(seconds=1)
    modify(client, expire)
    assert client.get('/v1/identity', headers=auth).json()['state'] == 'EXPIRED'
    payment = client.post('/v1/payment_intents', headers={**auth, 'Idempotency-Key': 'expired'}, json={'amount': 50}).json()
    assert client.post(f"/v1/payment_intents/{payment['id']}/confirm", headers=auth,
                       json={'payment_token': 'tok_success'}).status_code == 403
    assert client.post('/v1/identity/submit', headers=auth, json=SUBMISSION).json()['state'] == 'PENDING'


def test_identity_blocks_hosted_checkout_and_invoice_capture(client, auth):
    from test_billing import setup_billing
    customer, _, price = setup_billing(client, auth)
    invoice = client.post('/v1/invoices', headers={**auth, 'Idempotency-Key': 'gated-invoice'},
        json={'customer_id': customer['id'], 'lines': [{'price_id': price['id'], 'quantity': 1}]}).json()
    link = client.post('/v1/payment_links', headers=auth, json={'amount': 1000}).json()
    assert client.post('/v1/identity/submit', headers=auth, json=SUBMISSION).status_code == 200
    assert client.post(f"/v1/invoices/{invoice['id']}/pay",
        headers={**auth, 'Idempotency-Key': 'gated-pay'}, json={'payment_token': 'tok_success'}).status_code == 403
    assert client.post(f"/v1/checkout/{link['id']}/pay",
        headers={'Idempotency-Key': 'gated-hosted'}, json={'payment_token': 'tok_success'}).status_code == 403
    assert client.get('/v1/ledger/entries', headers=auth).json() == []
    assert client.get(f"/v1/invoices/{invoice['id']}", headers=auth).json()['status'] == 'open'
    assert client.get('/v1/payment_links', headers=auth).json()[0]['payment_intent_id'] is None


def test_identity_console_exposes_synthetic_forms(client):
    result = client.get('/identity')
    assert result.status_code == 200
    assert '/assets/operations.js' in result.text
    script = client.get('/assets/operations.js').text
    assert 'Never enter real names' in script
    assert '/v1/identity/submit' in script
    assert '/v1/admin/identity/' in script

"""Tenant-authorized payment details used by the merchant workspace."""
import pytest

pytestmark = pytest.mark.integration


def test_payment_details_are_scoped_and_include_refund_history(client, auth):
    payment = client.post('/v1/payment_intents', headers={**auth, 'Idempotency-Key': 'details'},
        json={'amount': 12500, 'description': 'Synthetic order'}).json()
    path = '/v1/payment_intents/' + payment['id']
    assert client.get(path).status_code == 401
    other = client.post('/v1/auth/register', json={'merchant_name': 'Other',
        'email': 'other-details@example.test', 'password': 'synthetic-password-123'}).json()
    assert client.get(path, headers={'Authorization': 'Bearer ' + other['access_token']}).status_code == 404
    assert client.post(path + '/confirm', headers=auth, json={'payment_token': 'tok_success'}).status_code == 200
    assert client.post(path + '/refunds', headers={**auth, 'Idempotency-Key': 'detail-refund'}, json={'amount': 2500}).status_code == 201
    detail = client.get(path, headers=auth).json()
    assert detail['refunded_amount'] == 2500
    assert detail['refunds'][0]['amount'] == 2500
    assert detail['amount'] == 12500 and detail['livemode'] is False
    assert client.get('/v1/dashboard/summary', headers=auth).json()['open_risk_reviews'] == 0


def test_workspace_routes_and_assets(client):
    for route in ('/', '/payments', '/assets/workspace.css', '/assets/workspace.js'):
        assert client.get(route).status_code == 200

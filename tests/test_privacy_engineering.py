from datetime import timedelta
import json
from uuid import uuid4

import pytest
from sqlalchemy import select

from backend.app import Customer, app, get_db, utcnow

pytestmark = [pytest.mark.security, pytest.mark.integration]


def contact(client, auth):
    return client.post('/v1/customers', headers=auth,
        json={'name': 'Synthetic privacy customer', 'email': uuid4().hex + '@example.test'}).json()


def proof():
    return {'reason': 'Synthetic authority verified by operator', 'password': 'prototype-password-123',
            'evidence_reference': 'syn_authority'}


def test_request_requires_proof_hold_blocks_both_anonymization_paths(client, auth):
    customer = contact(client, auth)
    base = '/v1/privacy'
    request = client.post(base + '/requests', headers=auth, json={'reason': 'Synthetic deletion request',
        'kind': 'contact_anonymization', 'customer_id': customer['id']}).json()
    path = base + '/requests/' + request['id']
    assert client.post(path + '/fulfill', headers=auth, json={'reason': 'Premature fulfillment attempt'}).status_code == 409
    assert client.post(path + '/verify', headers=auth, json={**proof(), 'password': 'wrong-password'}).status_code == 401
    assert client.post(path + '/verify', headers=auth, json=proof()).json()['status'] == 'synthetic_verified'
    hold = base + '/customers/' + customer['id'] + '/holds/'
    assert client.post(hold + 'enable', headers=auth, json=proof()).status_code == 200
    assert client.post(path + '/fulfill', headers=auth, json={'reason': 'Hold must prevent fulfillment'}).status_code == 409
    assert client.post(base + '/customers/' + customer['id'] + '/anonymize', headers=auth,
        json={'reason': 'Legacy route must respect hold'}).status_code == 409
    assert client.post(hold + 'release', headers=auth, json=proof()).status_code == 200
    result = client.post(path + '/fulfill', headers=auth, json={'reason': 'Approved synthetic request'}).json()
    assert result['result']['financial_history_retained'] and result['request']['status'] == 'fulfilled'
    assert client.post(path + '/fulfill', headers=auth, json={'reason': 'Repeated fulfillment attempt'}).status_code == 409
    audit = client.get(base, headers=auth).json()['audit']
    assert customer['email'] not in str(audit) and 'prototype-password' not in str(audit)


def test_customer_export_and_request_are_tenant_scoped(client, auth):
    one, two = contact(client, auth), contact(client, auth)
    request = client.post('/v1/privacy/requests', headers=auth, json={'reason': 'Synthetic customer access request',
        'kind': 'customer_export', 'customer_id': one['id']}).json()
    path = '/v1/privacy/requests/' + request['id']
    other = client.post('/v1/auth/register', json={'merchant_name': 'Other synthetic merchant',
        'email': uuid4().hex + '@example.test', 'password': 'synthetic-password-123'}).json()
    outside = {'Authorization': 'Bearer ' + other['access_token']}
    assert client.get(path, headers=outside).status_code == 404
    assert client.post(path + '/verify', headers=auth, json=proof()).status_code == 200
    result = client.post(path + '/fulfill', headers=auth, json={'reason': 'Synthetic access response'}).json()
    assert result['result']['customer']['id'] == one['id']
    assert two['email'] not in str(result)
    inventory = {row['table']: row for row in client.get('/v1/privacy', headers=auth).json()['inventory']}
    assert inventory['mfa_credentials']['category'] == 'credentials'
    assert inventory['api_credentials']['category'] == 'credentials'


def test_retention_is_inactive_by_default_and_dry_run_excludes_holds(client, auth, monkeypatch):
    monkeypatch.delenv('VELTRA_SYNTHETIC_RETENTION_JSON', raising=False)
    one, two = contact(client, auth), contact(client, auth)
    with next(app.dependency_overrides[get_db]()) as db:
        for row in db.scalars(select(Customer)):
            row.created_at = utcnow() - timedelta(days=60)
        db.commit()
    route = '/v1/privacy/retention/dry-run'
    assert client.get(route, headers=auth).json()['candidates'] == []
    monkeypatch.setenv('VELTRA_SYNTHETIC_RETENTION_JSON', json.dumps({'contact_days': 30, 'approval_reference': 'syn_policy'}))
    client.post('/v1/privacy/customers/' + two['id'] + '/holds/enable', headers=auth, json=proof())
    result = client.get(route, headers=auth).json()
    assert result['candidates'] == [{'customer_id': one['id'], 'proposed_action': 'verified_request_contact_anonymization'}]
    assert result['held_count'] == 1 and not result['automatic_deletion']
    assert all(row['name'] == 'Synthetic privacy customer' for row in client.get('/v1/customers', headers=auth).json())
    monkeypatch.setenv('VELTRA_SYNTHETIC_RETENTION_JSON', '{"contact_days":true,"approval_reference":"syn_policy"}')
    assert client.get(route, headers=auth).status_code == 503

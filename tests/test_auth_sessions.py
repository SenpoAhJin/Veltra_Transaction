import hashlib
from datetime import timedelta

import pytest

from backend.app import SessionToken, get_db, utcnow

pytestmark = pytest.mark.security


def test_logout_revokes_server_session_and_preserves_other_sessions(client, auth):
    second = client.post('/v1/auth/login', json={
        'email': 'owner@example.test', 'password': 'prototype-password-123'
    })
    other = {'Authorization': 'Bearer ' + second.json()['access_token']}
    assert client.post('/v1/auth/logout', headers=auth).json() == {'status': 'revoked'}
    assert client.get('/v1/me', headers=auth).status_code == 401
    assert client.post('/v1/customers', headers=auth,
                       json={'name': 'Blocked', 'email': 'blocked@example.test'}).status_code == 401
    assert client.get('/v1/me', headers=other).status_code == 200
    assert client.post('/v1/auth/logout', headers=auth).status_code == 401
    events = client.get('/v1/events', headers=other).json()
    revoked = [e for e in events if e['type'] == 'security.session_revoked']
    assert len(revoked) == 1
    assert auth['Authorization'].split()[1] not in str(events)


def test_expired_session_and_missing_credentials_cannot_logout(client, auth):
    token = auth['Authorization'].split()[1]
    override = client.app.dependency_overrides[get_db]
    dependency = override()
    db = next(dependency)
    try:
        row = db.get(SessionToken, hashlib.sha256(token.encode()).hexdigest())
        row.expires_at = utcnow() - timedelta(seconds=1)
        db.commit()
    finally:
        dependency.close()
    assert client.get('/v1/me', headers=auth).status_code == 401
    assert client.post('/v1/auth/logout', headers=auth).status_code == 401
    assert client.post('/v1/auth/logout').status_code == 401


def test_login_rejects_unbounded_credentials(client):
    assert client.post('/v1/auth/login', json={
        'email': 'owner@example.test', 'password': 'a' * 201
    }).status_code == 422

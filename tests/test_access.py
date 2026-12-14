"""Registration atomicity, safe staged login, and persisted optional orientation."""
import hashlib
import time
from cryptography.fernet import Fernet
import pytest
from sqlalchemy import func, select
from backend.app import Merchant, User, SessionToken, app, get_db
from backend.access_api import MerchantOnboarding
from backend.security_api import totp

PASSWORD = 'synthetic-account-password'
DETAILS = {'merchant_name':'Synthetic Merchant', 'email':'new@example.test', 'password':PASSWORD}


@pytest.mark.parametrize('change', [{'merchant_name':'  '}, {'email':'not-an-email'}, {'password':'short'}, {'role':'platform_admin'}])
def test_invalid_registration_has_no_partial_workspace(client, change):
    assert client.post('/v1/auth/register', json={**DETAILS, **change}).status_code == 422
    with next(app.dependency_overrides[get_db]()) as db:
        assert db.scalar(select(func.count()).select_from(Merchant)) == 0


def test_registration_retry_is_atomic_and_secrets_are_hashed(client):
    created = client.post('/v1/auth/register', json=DETAILS)
    assert created.status_code == 201
    for _ in range(2):
        retry = client.post('/v1/auth/register', json={**DETAILS, 'email':'NEW@example.test'})
        assert retry.status_code == 409 and 'already exists' not in retry.text
    token = created.json()['access_token']
    with next(app.dependency_overrides[get_db]()) as db:
        assert db.scalar(select(func.count()).select_from(Merchant)) == 1
        assert db.scalar(select(func.count()).select_from(MerchantOnboarding)) == 1
        user = db.scalar(select(User))
        assert user.role == 'owner' and user.password_hash != PASSWORD
        assert db.get(SessionToken, hashlib.sha256(token.encode()).hexdigest())
        assert not db.get(SessionToken, token)


def test_orientation_guarded_persistent_idempotent_and_tenant_scoped(client, auth):
    assert client.get('/v1/onboarding').status_code == 401
    assert client.get('/v1/onboarding', headers=auth).json()['step'] == 0
    assert client.post('/v1/onboarding', headers=auth, json={'action':'complete'}).status_code == 409
    for step, action in enumerate(['confirm_merchant','review_sandbox','review_security'],1):
        for _ in range(2):
            result = client.post('/v1/onboarding', headers=auth, json={'action':action})
            assert result.status_code == 200 and result.json()['step'] == step
    login = client.post('/v1/auth/login',json={'email':'owner@example.test','password':'prototype-password-123'}).json()
    fresh = {'Authorization':'Bearer '+login['access_token']}
    assert client.get('/v1/onboarding',headers=fresh).json()['step'] == 3
    assert client.post('/v1/onboarding',headers=fresh,json={'action':'complete'}).json()['completed']
    other = client.post('/v1/auth/register',json=DETAILS).json()
    outsider = {'Authorization':'Bearer '+other['access_token']}
    assert client.get('/v1/onboarding',headers=outsider).json()['step'] == 0
    assert client.post('/v1/onboarding',headers=outsider,json={'action':'skip','merchant_id':login['merchant_id']}).status_code == 422
    assert client.post('/v1/onboarding',headers=outsider,json={'action':'skip'}).json()['skipped']
    member = client.post('/v1/security/members',headers=auth,json={'email':'viewer@example.test','password':PASSWORD,'role':'viewer','reason':'Synthetic orientation test'})
    assert member.status_code == 201
    viewer = client.post('/v1/auth/login',json={'email':'viewer@example.test','password':PASSWORD}).json()
    headers = {'Authorization':'Bearer '+viewer['access_token']}
    assert not client.get('/v1/onboarding',headers=headers).json()['applicable']
    assert client.post('/v1/onboarding',headers=headers,json={'action':'skip'}).status_code == 403


def test_mfa_signal_requires_valid_password_and_verifies_every_submission(client, auth, monkeypatch):
    monkeypatch.setenv('VELTRA_MFA_ENCRYPTION_KEY',Fernet.generate_key().decode())
    credentials = {'email':'owner@example.test','password':'prototype-password-123'}
    setup = client.post('/v1/security/mfa/setup',headers=auth,json={'password':credentials['password']}).json()
    code = totp(setup['new_secret'],int(time.time())//30)
    assert client.post('/v1/security/mfa/enable',headers=auth,json={'password':credentials['password'],'code':code}).status_code == 200
    required = client.post('/v1/auth/login',json=credentials)
    assert required.status_code == 401 and required.headers['X-Veltra-MFA-Required'] == 'true'
    wrong = client.post('/v1/auth/login',json={**credentials,'password':'wrong'})
    absent = client.post('/v1/auth/login',json={**credentials,'email':'absent@example.test','password':'wrong'})
    assert wrong.json() == absent.json() and 'X-Veltra-MFA-Required' not in wrong.headers
    recovery = setup['new_recovery_codes'][0]
    assert client.post('/v1/auth/login',json={**credentials,'password':'wrong','code':recovery}).status_code == 401
    assert client.post('/v1/auth/login',json={**credentials,'code':code}).status_code == 401
    assert client.post('/v1/auth/login',json={**credentials,'code':recovery}).status_code == 200
    assert client.post('/v1/auth/login',json={**credentials,'code':recovery}).status_code == 401
    logs = client.get('/v1/security',headers=auth).text
    assert recovery not in logs and setup['new_secret'] not in logs

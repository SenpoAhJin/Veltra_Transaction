import time
from uuid import uuid4
from cryptography.fernet import Fernet
import pytest
from backend.security_api import totp

pytestmark=[pytest.mark.security,pytest.mark.integration]
PASSWORD='prototype-password-123'


def test_totp_enrollment_replay_recovery_and_session_revocation(client,auth,monkeypatch):
    monkeypatch.setenv('VELTRA_MFA_ENCRYPTION_KEY',Fernet.generate_key().decode())
    second=client.post('/v1/auth/login',json={'email':'owner@example.test','password':PASSWORD}).json()['access_token']
    setup=client.post('/v1/security/mfa/setup',headers=auth,json={'password':PASSWORD})
    assert setup.status_code==200,setup.text
    secret=setup.json()['new_secret'];codes=setup.json()['new_recovery_codes']
    code=totp(secret,int(time.time())//30)
    enabled=client.post('/v1/security/mfa/enable',headers=auth,json={'password':PASSWORD,'code':code})
    assert enabled.status_code==200,enabled.text
    assert client.get('/v1/me',headers={'Authorization':'Bearer '+second}).status_code==401
    assert client.post('/v1/auth/login',json={'email':'owner@example.test','password':PASSWORD}).status_code==401
    assert client.post('/v1/auth/login',json={'email':'owner@example.test','password':PASSWORD,'code':code}).status_code==401
    logged=client.post('/v1/auth/login',json={'email':'owner@example.test','password':PASSWORD,'code':codes[0]})
    assert logged.status_code==200,logged.text
    assert client.post('/v1/auth/login',json={'email':'owner@example.test','password':PASSWORD,'code':codes[0]}).status_code==401
    settings=client.get('/v1/security',headers=auth)
    assert settings.json()['mfa_enabled']
    assert secret not in settings.text and all(code not in settings.text for code in codes)
    assert client.post('/v1/security/mfa/disable',headers=auth,json={'password':PASSWORD,'code':codes[1]}).status_code==200
    assert not client.get('/v1/security',headers=auth).json()['mfa_enabled']


def test_api_key_scopes_rotation_and_revocation(client,auth):
    body={'name':'Read customers','scopes':['read:customers'],'password':PASSWORD}
    created=client.post('/v1/security/keys',headers=auth,json=body)
    assert created.status_code==201,created.text
    key=created.json();keyauth={'Authorization':'Bearer '+key['new_secret']}
    assert client.get('/v1/customers',headers=keyauth).status_code==200
    assert client.post('/v1/customers',headers=keyauth,json={'name':'Blocked','email':'blocked@example.test'}).status_code==403
    assert client.get('/v1/security',headers=keyauth).status_code==403
    assert client.get('/v1/admin/merchants?purpose=sandbox_operations',headers=keyauth).status_code==403
    assert key['new_secret'] not in client.get('/v1/security',headers=auth).text
    rotated=client.post('/v1/security/keys/'+key['id']+'/rotate',headers=auth,json={**body,'scopes':['read:payments']})
    assert rotated.status_code==201,rotated.text
    assert client.get('/v1/customers',headers=keyauth).status_code==401
    new=rotated.json();newauth={'Authorization':'Bearer '+new['new_secret']}
    assert client.get('/v1/payment_intents',headers=newauth).status_code==200
    assert client.get('/v1/customers',headers=newauth).status_code==403
    assert client.post('/v1/security/keys/'+new['id']+'/revoke',headers=auth,json={'password':PASSWORD}).status_code==200
    assert client.get('/v1/payment_intents',headers=newauth).status_code==401


def test_membership_roles_access_reviews_and_no_privilege_escalation(client,auth):
    body={'email':'member@example.test','password':'synthetic-member-password','role':'viewer','reason':'Add synthetic finance observer'}
    result=client.post('/v1/security/members',headers=auth,json=body)
    assert result.status_code==201,result.text
    member=result.json()
    token=client.post('/v1/auth/login',json={'email':body['email'],'password':body['password']}).json()['access_token']
    viewer={'Authorization':'Bearer '+token}
    assert client.get('/v1/payment_intents',headers=viewer).status_code==200
    assert client.post('/v1/customers',headers=viewer,json={'name':'Blocked','email':'blocked@example.test'}).status_code==403
    assert client.post('/v1/security/members',headers=viewer,json={**body,'email':'escalation@example.test','role':'finance'}).status_code==403
    assert client.post('/v1/security/members/'+member['id']+'/role',headers=auth,json={'role':'platform_admin','reason':'Reject elevation'}).status_code==422
    assert client.post('/v1/security/access_reviews',headers=auth,json={'reason':'Periodic synthetic access review'}).json()['reviewed_members']==2
    assert client.post('/v1/security/members/'+member['id']+'/role',headers=auth,json={'role':'disabled','reason':'Synthetic membership revoked'}).status_code==200
    assert client.get('/v1/payment_intents',headers=viewer).status_code==403
    assert client.post('/v1/auth/login',json={'email':body['email'],'password':body['password']}).status_code==403


def test_database_rate_limit_and_session_listing(client,auth,monkeypatch):
    # All eleven attempts must belong to one fixed rate window, even at :59.
    import backend.security_api as security_api
    fixed_now = security_api.utcnow()
    monkeypatch.setattr(security_api, 'utcnow', lambda: fixed_now)
    login={'email':'owner@example.test','password':'wrong-password'}
    for _ in range(10):assert client.post('/v1/auth/login',json=login).status_code==401
    blocked=client.post('/v1/auth/login',json=login)
    assert blocked.status_code==429 and blocked.headers['retry-after']=='60'
    settings=client.get('/v1/security',headers=auth).json()
    assert len(settings['sessions'])==1
    assert len(settings['sessions'][0]['id'])==16
    assert client.post('/v1/security/sessions/'+settings['sessions'][0]['id']+'/revoke',headers=auth,json={'reason':'End synthetic test session'}).status_code==200
    assert client.get('/v1/me',headers=auth).status_code==401

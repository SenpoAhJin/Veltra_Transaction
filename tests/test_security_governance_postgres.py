import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4
from cryptography.fernet import Fernet
import pytest
from sqlalchemy import select,text
from test_postgres_rls import restricted_postgres
from backend.app import User,set_db_context
from backend.security_api import MfaCredential,totp

pytestmark=[pytest.mark.postgres,pytest.mark.security]


def test_security_governance_controls_under_restricted_postgres(restricted_postgres,monkeypatch):
    from fastapi.testclient import TestClient
    from backend.app import app
    factory=restricted_postgres;password='synthetic-security-password'
    monkeypatch.setenv('VELTRA_MFA_ENCRYPTION_KEY',Fernet.generate_key().decode())
    with TestClient(app) as client:
        accounts=[]
        for label in ('security','other','operator'):
            email=label+uuid4().hex+'@example.test'
            account=client.post('/v1/auth/register',json={'merchant_name':label,'email':email,'password':password}).json();accounts.append((account,email))
        (account,email),(other,_),(operator,_)=accounts
        auth={'Authorization':'Bearer '+account['access_token']};outsider={'Authorization':'Bearer '+other['access_token']}
        body={'name':'Scoped PostgreSQL key','scopes':['read:customers'],'password':password}
        key=client.post('/v1/security/keys',headers=auth,json=body)
        assert key.status_code==201,key.text
        secret=key.json()['new_secret'];keyauth={'Authorization':'Bearer '+secret}
        assert client.get('/v1/customers',headers=keyauth).status_code==200
        assert client.get('/v1/security',headers=keyauth).status_code==403
        assert client.post('/v1/security/keys/'+key.json()['id']+'/revoke',headers=outsider,json={'password':password}).status_code==404
        enrollment=client.post('/v1/security/mfa/setup',headers=auth,json={'password':password})
        assert enrollment.status_code==200,enrollment.text
        mfa_secret=enrollment.json()['new_secret'];code=totp(mfa_secret,int(time.time())//30)
        enabled=client.post('/v1/security/mfa/enable',headers=auth,json={'password':password,'code':code})
        assert enabled.status_code==200,enabled.text
        assert client.post('/v1/auth/login',json={'email':email,'password':password}).status_code==401
        assert client.post('/v1/auth/login',json={'email':email,'password':password,'code':enrollment.json()['new_recovery_codes'][0]}).status_code==200
        barrier=Barrier(2);fresh=totp(mfa_secret,int(time.time())//30+1)
        def competing_login():
            barrier.wait(timeout=10)
            return client.post('/v1/auth/login',json={'email':email,'password':password,'code':fresh})
        with ThreadPoolExecutor(max_workers=2) as pool:logins=list(pool.map(lambda _:competing_login(),range(2)))
        assert sorted(r.status_code for r in logins)==[200,401]
        with factory() as db:
            set_db_context(db,merchant_id=account['merchant_id'])
            row=db.scalar(select(MfaCredential).where(MfaCredential.merchant_id==account['merchant_id']))
            assert mfa_secret not in row.encrypted_secret and row.enabled
        for table in ('mfa_credentials','api_credentials','governance_audit'):
            with factory() as db:
                set_db_context(db,merchant_id=other['merchant_id'])
                # Registration now creates this merchant's own security audit row.
                # It must never expose the first merchant's MFA, keys or audit.
                rows=db.execute(text(f'SELECT * FROM {table}')).mappings().all()
                assert all(row['merchant_id']==other['merchant_id'] for row in rows)
                assert db.execute(text(f'SELECT * FROM {table} WHERE merchant_id=:id'),{'id':account['merchant_id']}).all()==[]
        customer=client.post('/v1/customers',headers=auth,json={'name':'Synthetic private','email':'private@example.test'}).json()
        assert client.post('/v1/privacy/customers/'+customer['id']+'/anonymize',headers=auth,json={'reason':'Synthetic PostgreSQL anonymization'}).status_code==200
        exported=client.post('/v1/privacy/export',headers=auth,json={'reason':'Synthetic PostgreSQL export'})
        assert exported.status_code==200 and secret not in exported.text and mfa_secret not in exported.text
        with factory() as db:
            set_db_context(db,merchant_id=operator['merchant_id'])
            db.scalar(select(User).where(User.merchant_id==operator['merchant_id'])).role='platform_admin';db.commit()
        admin={'Authorization':'Bearer '+operator['access_token']}
        response=client.get('/v1/admin/merchants?purpose=sandbox_operations',headers=admin)
        assert response.status_code==200,response.text
        # The oldest-100 listing is bounded; direct, authorized case inspection is independent.
        inspected=client.post('/v1/admin/merchants/'+account['merchant_id']+'/inspect',headers=admin,json={'reason':'Purpose-scoped PostgreSQL oversight'})
        assert inspected.status_code==200,inspected.text
        assert client.post('/v1/admin/merchants/'+account['merchant_id']+'/inspect',headers=outsider,json={'reason':'Unauthorized platform oversight'}).status_code==403

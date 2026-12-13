from uuid import uuid4
import pytest
from sqlalchemy import select
from backend.app import User,get_db
from test_identity import modify

pytestmark=[pytest.mark.security,pytest.mark.integration]


def test_privacy_export_anonymization_preserves_financial_ids_and_tenant_scope(client,auth):
    customer=client.post('/v1/customers',headers=auth,json={'name':'Synthetic private contact','email':'synthetic-private@example.test'}).json()
    payment=client.post('/v1/payment_intents',headers={**auth,'Idempotency-Key':'privacy-payment'},json={'amount':2500,'customer_id':customer['id']}).json()
    inventory=client.get('/v1/privacy',headers=auth).json()
    assert len(inventory['inventory'])>30
    assert all(not row['automatic_deletion'] for row in inventory['inventory'])
    export=client.post('/v1/privacy/export',headers=auth,json={'reason':'Synthetic data export requested'}).json()
    assert export['data']['customers'][0]['email']=='synthetic-private@example.test'
    assert 'password_hash' not in str(export) and 'token_hash' not in str(export) and 'sessions' not in export['data']
    other=client.post('/v1/auth/register',json={'merchant_name':'Other','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
    outsider={'Authorization':'Bearer '+other['access_token']}
    path='/v1/privacy/customers/'+customer['id']+'/anonymize'
    assert client.post(path,headers=outsider,json={'reason':'Cross tenant deletion attempt'}).status_code==404
    assert client.post(path,headers=auth,json={'reason':'Synthetic contact deletion requested'}).json()['financial_history_retained']
    stored=client.get('/v1/customers',headers=auth).json()[0]
    assert stored['id']==customer['id'] and stored['name']=='Anonymized synthetic customer'
    assert client.get('/v1/payment_intents/'+payment['id'],headers=auth).json()['customer_id']==customer['id']
    audit=client.get('/v1/privacy',headers=auth).json()['audit']
    assert len(audit)==2 and all(row['actor_id'] and row['reason'] for row in audit)
    assert 'synthetic-private@example.test' not in str(audit)


def test_admin_role_separation_inspection_and_investigation_audit(client,auth):
    target=client.get('/v1/me',headers=auth).json()['merchant_id']
    admin=client.post('/v1/auth/register',json={'merchant_name':'Platform operations','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
    headers={'Authorization':'Bearer '+admin['access_token']}
    def grant(db):db.scalar(select(User).where(User.merchant_id==admin['merchant_id'])).role='platform_admin'
    modify(client,grant)
    assert client.get('/v1/admin/merchants?purpose=sandbox_operations',headers=auth).status_code==403
    assert client.get('/v1/admin/merchants?purpose=marketing',headers=headers).status_code==422
    assert target in [r['id'] for r in client.get('/v1/admin/merchants?purpose=sandbox_operations',headers=headers).json()]
    path='/v1/admin/merchants/'+target
    response=client.post(path+'/inspect',headers=headers,json={'reason':'Synthetic operational investigation'})
    assert response.status_code==200,response.text
    assert response.json()['merchant']['id']==target
    assert client.post('/v1/admin/identity/'+target+'/review',headers=headers,json={'action':'restrict','reason':'Wrong administrative role'}).status_code==403
    body={'entity_type':'merchant','entity_id':target,'outcome':'reviewed','reason':'Synthetic operational investigation resolved'}
    assert client.post(path+'/investigations',headers=headers,json=body).status_code==200
    detail=client.post(path+'/inspect',headers=headers,json={'reason':'Verify prior investigation history'}).json()
    assert any(r['action']=='admin.investigation' and r['actor_id'] for r in detail['audit'])
    assert client.post(path+'/investigations',headers=auth,json=body).status_code==403

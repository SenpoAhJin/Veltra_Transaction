"""Restricted PostgreSQL recovery consumption and export boundaries."""
import json
from uuid import uuid4
import pytest
from test_postgres_concurrency import postgres_api, _register, _simultaneous
from test_security_recovery import message

pytestmark=[pytest.mark.postgres,pytest.mark.security,pytest.mark.integration]


def test_reset_is_consumed_once_under_concurrent_requests(postgres_api,tmp_path,monkeypatch):
    c=postgres_api;auth=_register(c)
    email=c.get('/v1/me',headers=auth).json()['email']
    monkeypatch.setenv('VELTRA_FAKE_MAIL_DIR',str(tmp_path))
    assert c.post('/v1/auth/password-recovery',json={'email':email}).status_code==202
    token=message(tmp_path,'password_reset')
    responses=_simultaneous([lambda:c.post('/v1/auth/password-reset',json={'token':token,'password':'new-synthetic-password-123'})]*2)
    assert sorted(r.status_code for r in responses)==[200,400]
    assert c.get('/v1/me',headers=auth).status_code==401
    assert c.post('/v1/auth/login',json={'email':email,'password':'new-synthetic-password-123'}).status_code==200


def test_pg_export_pages_are_authorized_and_bounded(postgres_api,monkeypatch):
    c=postgres_api;auth=_register(c);other=_register(c)
    for _ in range(3):
        assert c.post('/v1/customers',headers=auth,json={'name':'Synthetic','email':uuid4().hex+'@example.test'}).status_code==201
    response=c.post('/v1/privacy/exports',headers=auth,json={'reason':'Approved synthetic merchant export'})
    assert response.status_code==201,response.text
    identifier=response.json()['id'];path='/v1/privacy/exports/'+identifier+'/'
    assert c.get(path+'customers',headers=other).status_code==404
    assert c.get(path+'account_challenges',headers=auth).status_code==404
    page=c.get(path+'customers?limit=2',headers=auth)
    assert page.status_code==200,page.text
    assert len(page.json()['data'])==2 and page.headers['cache-control']=='no-store'
    second=c.get(path+'customers?limit=2&after='+page.json()['next'],headers=auth).json()
    assert len(second['data'])==1 and second['next'] is None
    assert not ({r['id'] for r in page.json()['data']} & {r['id'] for r in second['data']})
    subject=page.json()['data'][0]['id']
    request=c.post('/v1/privacy/requests',headers=auth,json={'reason':'Synthetic customer access','customer_id':subject,'kind':'customer_export'}).json()
    body={'reason':'Synthetic ownership reviewed','password':'concurrency-password-123','evidence_reference':'syn_authority'}
    assert c.post('/v1/privacy/requests/'+request['id']+'/verify',headers=auth,json=body).status_code==200
    scoped=c.post('/v1/privacy/exports',headers=auth,json={'reason':'Verified synthetic subject export','request_id':request['id']}).json()
    subject_path='/v1/privacy/exports/'+scoped['id']+'/'
    scoped_page=c.get(subject_path+'customers',headers=auth).json()
    assert [r['id'] for r in scoped_page['data']]==[subject]
    assert c.get(subject_path+'refunds',headers=auth).status_code==404
    from backend.app import utcnow
    from datetime import timedelta
    monkeypatch.setattr('backend.privacy_exports.utcnow',lambda:utcnow()+timedelta(minutes=21))
    assert c.get(path+'customers',headers=auth).status_code==410
    assert c.get(subject_path+'customers',headers=auth).status_code==410


def test_hold_and_anonymization_share_customer_lock(postgres_api):
    from test_privacy_engineering import contact,proof
    c=postgres_api;auth=_register(c);customer=contact(c,auth)
    body={**proof(),'password':'concurrency-password-123'}
    hold=lambda:c.post('/v1/privacy/customers/'+customer['id']+'/holds/enable',headers=auth,json=body)
    erase=lambda:c.post('/v1/privacy/customers/'+customer['id']+'/anonymize',headers=auth,json={'reason':'Synthetic approved contact anonymization'})
    responses=_simultaneous([hold,erase])
    assert responses[0].status_code==200,responses[0].text
    assert responses[1].status_code in (200,409),responses[1].text
    # Once the hold commits, both legacy and request paths must refuse erasure.
    assert erase().status_code==409
    request=c.post('/v1/privacy/requests',headers=auth,json={'reason':'Synthetic access authority','kind':'contact_anonymization','customer_id':customer['id']}).json()
    path='/v1/privacy/requests/'+request['id']
    assert c.post(path+'/verify',headers=auth,json=body).status_code==200
    assert c.post(path+'/fulfill',headers=auth,json={'reason':'Held synthetic contact request'}).status_code==409
    assert c.get('/v1/ledger/entries',headers=auth).json()==[]

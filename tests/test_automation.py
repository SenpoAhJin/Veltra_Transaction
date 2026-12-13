from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select
from backend.app import get_db,utcnow
from backend.automation_api import AutomationExecution
from backend.automation_worker import claim,execute,process_once

pytestmark=[pytest.mark.integration,pytest.mark.security]


def session_factory(client):
    # The fixture generator owns session cleanup; expose a real factory for worker tests.
    dep=client.app.dependency_overrides[get_db]();db=next(dep)
    factory=__import__('sqlalchemy.orm',fromlist=['sessionmaker']).sessionmaker(bind=db.get_bind(),expire_on_commit=False)
    dep.close();return factory


def setup_automation(client,auth):
    me=client.get('/v1/me',headers=auth).json();merchant=me['merchant_id']
    def post(path,payload):return client.post('/v1/automate'+path,headers=auth,json=payload)
    rule=post('/rules',{'rule_key':'receipt_scenario','trigger':'payment_intent.succeeded','minimum_amount':1000,'reason':'Synthetic governed policy'})
    assert rule.status_code==201,rule.text
    assert post('/control',{'stopped':False,'reason':'Start synthetic automation'}).status_code==200
    payment=client.post('/v1/payment_intents',headers={**auth,'Idempotency-Key':str(uuid4())},json={'amount':2500}).json()
    assert client.post('/v1/payment_intents/'+payment['id']+'/confirm',headers=auth,json={'payment_token':'tok_success'}).status_code==200
    assert post('/enqueue',{}).json()=={'queued':1}
    workspace=client.get('/v1/automate',headers=auth).json()
    return merchant,post,workspace['executions'][0],rule.json()


def test_automation_approvals_leases_idempotency_and_kill_switch(client,auth):
    merchant,post,row,rule=setup_automation(client,auth);factory=session_factory(client)
    assert not process_once(factory,merchant)
    assert post('/enqueue',{}).json()=={'queued':0}
    assert post('/executions/'+row['id']+'/decision',{'decision':'approve','reason':'Reviewed synthetic policy and source'}).status_code==200
    leased=claim(factory,merchant);assert leased
    assert claim(factory,merchant) is None
    assert post('/control',{'stopped':True,'reason':'Exercise sandbox kill switch'}).status_code==200
    assert not execute(factory,merchant,*leased)
    assert client.get('/v1/insights/forecasts',headers=auth).json()==[]
    assert post('/control',{'stopped':False,'reason':'Resume sandbox automation'}).status_code==200
    assert process_once(factory,merchant)
    assert not process_once(factory,merchant)
    assert len(client.get('/v1/insights/forecasts',headers=auth).json())==1
    workspace=client.get('/v1/automate',headers=auth).json()
    assert workspace['executions'][0]['status']=='succeeded'
    assert workspace['executions'][0]['approved_by']
    assert 'lease_token' not in workspace['executions'][0]
    # Insight events cannot recursively trigger this allowlist.
    assert post('/enqueue',{}).json()=={'queued':0}


def test_automation_retry_expired_lease_policy_version_and_isolation(client,auth,monkeypatch):
    merchant,post,row,rule=setup_automation(client,auth);factory=session_factory(client)
    assert post('/executions/'+row['id']+'/decision',{'decision':'approve','reason':'Approve synthetic scenario execution'}).status_code==200
    def fail(*args):raise RuntimeError('Synthetic failure containing internal details')
    monkeypatch.setattr('backend.automation_worker.create_forecast',fail)
    assert not process_once(factory,merchant)
    current=client.get('/v1/automate',headers=auth).json()['executions'][0]
    assert current['status']=='retry' and current['last_error']=='RuntimeError'
    with factory() as db:
        record=db.get(AutomationExecution,row['id']);record.next_attempt_at=utcnow()-timedelta(seconds=1);db.commit()
    lease=claim(factory,merchant);assert lease
    with factory() as db:
        record=db.get(AutomationExecution,row['id']);record.lease_until=utcnow()-timedelta(seconds=1);db.commit()
    replacement=claim(factory,merchant);assert replacement and replacement[1]!=lease[1]
    assert not execute(factory,merchant,*lease)
    assert not execute(factory,merchant,*replacement)
    assert client.get('/v1/automate',headers=auth).json()['executions'][0]['status']=='failed'
    assert post('/rules',{'rule_key':rule['rule_key'],'trigger':rule['trigger'],'enabled':False,'reason':'Disable via immutable policy version'}).json()['version']==2
    assert post('/rules',{'rule_key':'unsafe','trigger':'insight.forecast_created','action':'refund','reason':'Reject unapproved financial mutation'}).status_code==422
    other=client.post('/v1/auth/register',json={'merchant_name':'Other automation','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
    outsider={'Authorization':'Bearer '+other['access_token']}
    assert client.get('/v1/automate',headers=outsider).json()['executions']==[]
    assert client.post('/v1/automate/executions/'+row['id']+'/decision',headers=outsider,json={'decision':'approve','reason':'Cross merchant approval attempt'}).status_code==404

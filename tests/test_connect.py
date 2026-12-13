from uuid import uuid4
import pytest
from sqlalchemy import select
from backend.app import LedgerEntry, get_db

pytestmark=[pytest.mark.integration,pytest.mark.financial,pytest.mark.security]


def connect_setup(client,auth):
    def post(path,payload,key=None):
        return client.post(path,headers={**auth,**({'Idempotency-Key':key} if key else {})},json=payload)
    account=post('/v1/connect/accounts',{'reference':'syn_seller_'+uuid4().hex}).json()
    payment=post('/v1/payment_intents',{'amount':10001},str(uuid4())).json()
    assert post('/v1/payment_intents/'+payment['id']+'/confirm',{'payment_token':'tok_success'}).status_code==200
    return post,account,payment


def test_connect_balanced_allocations_compensating_refunds_and_payouts(client,auth):
    post,account,payment=connect_setup(client,auth)
    body={'account_id':account['id'],'payment_intent_id':payment['id'],'platform_fee':1000}
    assert post('/v1/connect/allocations',body,'split').status_code==403
    assert post('/v1/connect/accounts/'+account['id']+'/onboarding',{'state':'verified','reason':'Synthetic references checked'}).status_code==200
    allocation=post('/v1/connect/allocations',body,'split')
    assert allocation.status_code==201,allocation.text
    assert allocation.json()['seller_amount']==9001
    assert post('/v1/connect/allocations',body,'split').json()['id']==allocation.json()['id']
    assert post('/v1/connect/allocations',{**body,'platform_fee':900},'split').status_code==409
    payout_path='/v1/connect/accounts/'+account['id']+'/payouts'
    payout=post(payout_path,{'amount':8000},'payout')
    assert payout.status_code==201,payout.text
    assert post(payout_path,{'amount':8000},'payout').json()['id']==payout.json()['id']
    assert post(payout_path,{'amount':8001},'payout').status_code==409
    assert post(payout_path,{'amount':1002},'too-much').status_code==422
    for index,amount in enumerate((1,3333,6667)):
        refund=post('/v1/payment_intents/'+payment['id']+'/refunds',{'amount':amount},'refund-'+str(index))
        assert refund.status_code==201,refund.text
        assert post('/v1/payment_intents/'+payment['id']+'/refunds',{'amount':amount},'refund-'+str(index)).json()['id']==refund.json()['id']
    history=client.get('/v1/connect/history',headers=auth).json()
    assert len(history['allocations'])==len(history['payouts'])==1
    assert len(history['compensations'])==3
    assert sum(row['seller_amount'] for row in history['compensations'])==9001
    assert sum(row['platform_fee'] for row in history['compensations'])==1000
    balance=client.get('/v1/connect/accounts',headers=auth).json()[0]['balance']
    assert balance=={'allocated':9001,'compensated':9001,'paid_out':8000,'available':-8000}
    assert post(payout_path,{'amount':1},'debt').status_code==422
    entries=client.get('/v1/ledger/entries',headers=auth).json()
    assert sum(e['amount'] for e in entries if e['side']=='debit')==sum(e['amount'] for e in entries if e['side']=='credit')
    assert all(row['actor_id'] and row['reason'] and row['previous_state'] and row['resulting_state'] for row in history['audit'])


def test_connect_tenant_isolation_restrictions_and_integer_inputs(client,auth):
    post,account,payment=connect_setup(client,auth)
    other=client.post('/v1/auth/register',json={'merchant_name':'Other','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
    outsider={'Authorization':'Bearer '+other['access_token']}
    assert client.get('/v1/connect/accounts').status_code==401
    assert client.get('/v1/connect/accounts',headers=outsider).json()==[]
    assert client.get('/v1/connect/history',headers=outsider).json()=={'allocations':[],'compensations':[],'payouts':[],'audit':[]}
    assert client.post('/v1/connect/accounts/'+account['id']+'/onboarding',headers=outsider,json={'state':'verified','reason':'Cross tenant attack'}).status_code==404
    assert post('/v1/connect/accounts',{'reference':'real_seller'}).status_code==422
    body={'account_id':account['id'],'payment_intent_id':payment['id'],'platform_fee':1.2}
    assert post('/v1/connect/allocations',body,'fraction').status_code==422
    assert post('/v1/connect/accounts/'+account['id']+'/onboarding',{'state':'restricted','reason':'Synthetic restriction'}).status_code==200
    assert post('/v1/connect/accounts/'+account['id']+'/payouts',{'amount':1},'restricted').status_code==403

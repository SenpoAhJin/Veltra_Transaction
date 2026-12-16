from uuid import uuid4
import pytest
from test_payment_methods import payment, start, act, balances
from test_billing import setup_billing


@pytest.mark.parametrize('resolution',['success','failure'])
def test_pending_refunds_reserve_and_only_success_compensates(client,auth,resolution):
    pid=payment(client,auth)
    start(client,auth,pid)
    pending=client.post(f'/v1/payment_intents/{pid}/refunds',headers={**auth,'Idempotency-Key':'pending'},json={'amount':75000,'scenario':'pending'})
    assert pending.status_code==201,pending.text
    assert client.get(f'/v1/payment_intents/{pid}',headers=auth).json()['refunded_amount']==0
    excess=client.post(f'/v1/payment_intents/{pid}/refunds',headers={**auth,'Idempotency-Key':'excess'},json={'amount':50000})
    assert excess.status_code==422
    failed=client.post(f'/v1/payment_intents/{pid}/refunds',headers={**auth,'Idempotency-Key':'failure'},json={'amount':10000,'scenario':'failure'})
    assert failed.json()['status']=='failed'
    assert client.get('/v1/fees/summary',headers=auth).json()['refunded_platform_fees']==0
    rid=pending.json()['id']
    response=client.post(f'/v1/payment_intents/{pid}/refunds/{rid}/resolve',headers=auth,json={'outcome':resolution})
    assert response.status_code==200,response.text
    assert response.json()['status']==('succeeded' if resolution=='success' else 'failed')
    repeat=client.post(f'/v1/payment_intents/{pid}/refunds/{rid}/resolve',headers=auth,json={'outcome':resolution})
    assert repeat.json()['status']==response.json()['status']
    expected=1500 if resolution=='success' else 0
    assert client.get('/v1/fees/summary',headers=auth).json()['refunded_platform_fees']==expected
    remaining=25000 if resolution=='success' else 100000
    final=client.post(f'/v1/payment_intents/{pid}/refunds',headers={**auth,'Idempotency-Key':'remaining'},json={'amount':remaining})
    assert final.status_code==201,final.text
    assert client.get('/v1/fees/summary',headers=auth).json()['refunded_platform_fees']==2000
    balances(client,auth)


def test_saved_consent_subscription_renewal_uses_method_engine(client,auth):
    customer,_,price=setup_billing(client,auth,interval='monthly',amount=100000)
    consent=client.post('/v1/payment_method_consents',headers=auth,json={'customer_id':customer['id'],'scope':'synthetic_recurring','consent':True}).json()
    body={'customer_id':customer['id'],'price_id':price['id'],'payment_token':'tok_success','saved_method_reference':consent['reference']}
    created=client.post('/v1/subscriptions',headers={**auth,'Idempotency-Key':'saved'},json=body)
    assert created.status_code==201,created.text
    assert client.get('/v1/payment_methods/report',headers=auth).json()['methods'][0]['successful_attempts']==1
    advanced=client.post('/v1/billing/clock/advance',headers=auth,json={'days':32})
    assert advanced.status_code==200,advanced.text
    assert client.get('/v1/payment_methods/report',headers=auth).json()['methods'][0]['successful_attempts']==2
    assert client.get('/v1/fees/summary',headers=auth).json()['total_platform_fees']==4000
    body['saved_method_reference']='syn_saved_missing'
    assert client.post('/v1/subscriptions',headers={**auth,'Idempotency-Key':'bad-consent'},json=body).status_code==422
    balances(client,auth)


def test_method_intelligence_uses_recorded_cause_and_does_not_act(client,auth):
    pid=payment(client,auth)
    start(client,auth,pid,scenario='insufficient_funds')
    response=client.post('/v1/intelligence/ask',headers=auth,json={'question':'Why did this card payment fail?','context':{'type':'payment','id':pid}})
    assert response.status_code==200,response.text
    assert 'insufficient funds' in response.json()['answer']
    assert response.json()['read_only'] is True
    assert not balances(client,auth)
    aggregate=client.post('/v1/intelligence/ask',headers=auth,json={'question':'Which payment methods have the highest recorded success rate?'})
    assert '0 of 1' in aggregate.json()['answer']
    unselected=client.post('/v1/intelligence/ask',headers=auth,json={'question':'Did my customer complete the QR payment?'})
    assert 'Select the payment' in unselected.json()['answer']


@pytest.mark.parametrize('method',['ewallet','qr','bank_transfer','virtual_account','bank_redirect'])
def test_non_card_cannot_open_card_dispute(client,auth,method):
    pid=payment(client,auth)
    attempt=start(client,auth,pid,method).json()
    act(client,auth,pid,attempt['id'],'approve' if method in {'ewallet','bank_redirect'} else 'recover')
    response=client.post('/v1/disputes',headers=auth,json={'payment_intent_id':pid,'amount':100000,'reason':'Synthetic card dispute','processor_reference':'syn_dispute_'+uuid4().hex})
    assert response.status_code==409,response.text


@pytest.mark.parametrize('method',['card','ewallet','qr','bank_transfer','virtual_account','bank_redirect'])
def test_method_reconciliation_and_recorded_settlement_evidence(client,auth,method):
    pid=payment(client,auth)
    attempt=start(client,auth,pid,method).json()
    if method!='card':act(client,auth,pid,attempt['id'],'approve' if method in {'ewallet','bank_redirect'} else 'recover')
    body={'source_id':'syn_methods_'+uuid4().hex,'rows':[{'external_id':'syn_row','payment_intent_id':pid,'amount':100000,'currency':'PHP'}]}
    imported=client.post('/v1/settlements/import',headers=auth,json=body)
    assert imported.status_code==201,imported.text
    assert imported.json()['rows'][0]['status']=='matched'
    report=client.get('/v1/payment_methods/report',headers=auth).json()
    row=next(r for r in report['methods'] if r['method_id']==method)
    assert row['settlement_evidence'][0]['amount']==100000
    assert row['platform_fee_revenue']==2000 and row['merchant_allocation']==98000
    assert row['captured_amount']==100000 and row['success_rate']==1
    assert not report['payout_evidence'] and report['net_profit'] is None
    balances(client,auth)


@pytest.mark.parametrize('method',['ewallet','qr','bank_transfer','virtual_account','bank_redirect'])
def test_unknown_notification_recovery_and_out_of_order_failure(client,auth,monkeypatch,method):
    from test_payment_methods import send_event
    pid=payment(client,auth)
    attempt=start(client,auth,pid,method).json()
    unknown=send_event(client,auth,attempt,monkeypatch,key='unknown',outcome='unknown')
    assert unknown.status_code==202
    assert client.get(f'/v1/payment_intents/{pid}',headers=auth).json()['status']=='unconfirmed'
    assert not balances(client,auth)
    assert start(client,auth,pid,method).status_code==409
    assert send_event(client,auth,attempt,monkeypatch,key='success').json()['status']=='processed'
    assert send_event(client,auth,attempt,monkeypatch,key='late',outcome='failed').json()['status']=='ignored'
    assert len(balances(client,auth))==6


@pytest.mark.parametrize('method',['card','ewallet','qr','bank_redirect'])
def test_method_refund_after_payout(client,auth,method):
    pid=payment(client,auth)
    attempt=start(client,auth,pid,method).json()
    if method!='card':act(client,auth,pid,attempt['id'],'approve' if method in {'ewallet','bank_redirect'} else 'recover')
    allocation=client.get('/v1/fees/summary',headers=auth).json()['allocations'][0]
    payout=client.post('/v1/connect/accounts/'+allocation['account_id']+'/payouts',headers={**auth,'Idempotency-Key':'payout'},json={'amount':98000})
    assert payout.status_code==201,payout.text
    refund=client.post(f'/v1/payment_intents/{pid}/refunds',headers={**auth,'Idempotency-Key':'refund'},json={'amount':100000})
    assert refund.status_code==201,refund.text
    summary=client.get('/v1/fees/summary',headers=auth).json()
    assert summary['refunded_platform_fees']==2000 and len(summary['compensations'])==1
    assert client.get('/v1/connect/accounts',headers=auth).json()[0]['balance']['available']==-98000
    balances(client,auth)

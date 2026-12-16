"""Exercise real synthetic flows and shared financial services, without provider calls."""
import hashlib
import hmac
import json
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select

from backend.app import app, get_db, utcnow
from backend.payment_methods import PaymentAttempt, ProviderEventInbox

METHODS = ['card','ewallet','qr','bank_transfer','virtual_account','bank_redirect']


def payment(client, auth):
    response=client.post('/v1/payment_intents',headers={**auth,'Idempotency-Key':uuid4().hex},json={'amount':100000})
    assert response.status_code==201,response.text
    return response.json()['id']


def start(client,auth,pid,method='card',scenario='success',key=None,**extra):
    return client.post(f'/v1/payment_intents/{pid}/attempts',headers={**auth,'Idempotency-Key':key or uuid4().hex},
        json={'method_id':method,'scenario':scenario,**extra})


def act(client,auth,pid,attempt,action):
    return client.post(f'/v1/payment_intents/{pid}/attempts/{attempt}/actions',headers=auth,json={'action':action})


def balances(client,auth):
    entries=client.get('/v1/ledger/entries',headers=auth).json()
    totals={}
    for e in entries:
        totals[e['transaction_id']]=totals.get(e['transaction_id'],0)+e['amount']*(1 if e['side']=='debit' else -1)
    assert all(v==0 for v in totals.values())
    return entries


@pytest.mark.parametrize('method',METHODS)
def test_method_capture_fee_receipt_and_repeat(client,auth,method):
    link=client.post('/v1/payment_links',headers=auth,json={'amount':100000}).json()['id']
    payload={'payment_token':'tok_success','method_id':method,'scenario':'success'}
    response=client.post(f'/v1/checkout/{link}/pay',headers={'Idempotency-Key':'first'},json=payload)
    assert response.status_code==200,response.text
    pid=response.json()['id']
    assert client.get(f'/v1/checkout/{link}/state').json()['attempt']['method_id']==method
    attempts=client.get(f'/v1/payment_intents/{pid}/attempts',headers=auth).json()
    attempt=attempts[0]
    if method!='card':
        action='approve' if method in {'ewallet','bank_redirect'} else 'recover'
        result=client.post(f'/v1/checkout/{link}/actions',json={'action':action})
        assert result.status_code==200,result.text
        assert result.json()['status']=='succeeded'
    for _ in range(2):
        repeat=client.post(f'/v1/checkout/{link}/pay',headers={'Idempotency-Key':'first'},json=payload)
        assert repeat.status_code==200 and repeat.json()['id']==pid
        assert act(client,auth,pid,attempt['id'],'recover').json()['status']=='succeeded'
    receipt=client.get(f'/v1/checkout/{link}/receipt').json()
    assert receipt['status']=='succeeded' and receipt['amount']==100000 and receipt['receipt_id']==pid
    report=client.get('/v1/fees/summary',headers=auth).json()
    assert report['total_platform_fees']==2000
    assert len(report['allocations'])==1 and report['allocations'][0]['seller_amount']==98000
    assert len(balances(client,auth))==6
    public=client.get(f'/v1/checkout/{link}/state').json()
    assert 'operation_key' not in public['attempt'] and 'merchant_id' not in public['attempt']
    assert client.post(f'/v1/payment_intents/{pid}/confirm',headers=auth,json={'payment_token':'tok_success'}).status_code==409


@pytest.mark.parametrize('method',METHODS)
@pytest.mark.parametrize('outcome',['fail','cancel','expire'])
def test_non_capture_outcomes_have_no_fees(client,auth,method,outcome):
    pid=payment(client,auth)
    scenario='authentication_required' if method=='card' else 'success'
    attempt=start(client,auth,pid,method,scenario).json()
    result=act(client,auth,pid,attempt['id'],outcome)
    assert result.status_code==200,result.text
    assert result.json()['status'] in {'failed','canceled','expired'}
    assert not balances(client,auth)
    assert client.get('/v1/fees/summary',headers=auth).json()['total_platform_fees']==0
    # A later success action on the same terminal attempt cannot create a capture.
    assert act(client,auth,pid,attempt['id'],'recover').json()['status']!='succeeded'


@pytest.mark.parametrize('scenario',['declined','insufficient_funds','expired_card','authentication_failure','capture_failure'])
def test_card_failure_reason(client,auth,scenario):
    pid=payment(client,auth)
    attempt=start(client,auth,pid,scenario=scenario).json()
    if scenario=='authentication_failure': attempt=act(client,auth,pid,attempt['id'],'approve').json()
    assert attempt['status']=='failed' and attempt['failure_reason'].startswith('Simulat' if scenario!='authentication_failure' else 'Synthetic')
    assert not balances(client,auth)


def test_authentication_authorization_capture_are_distinct(client,auth):
    pid=payment(client,auth)
    attempt=start(client,auth,pid,scenario='authentication_required',capture_mode='manual').json()
    assert attempt['authentication_status']=='pending' and attempt['capture_status']=='not_captured'
    assert act(client,auth,pid,attempt['id'],'capture').status_code==409
    approved=act(client,auth,pid,attempt['id'],'approve').json()
    assert approved['authentication_status']=='approved' and approved['authorization_status']=='authorized'
    assert approved['status']=='requires_capture' and approved['capture_status']=='not_captured'
    assert not balances(client,auth)
    assert act(client,auth,pid,attempt['id'],'approve').json()['status']=='requires_capture'
    captured=act(client,auth,pid,attempt['id'],'capture').json()
    assert captured['capture_status']=='captured' and captured['status']=='succeeded'
    assert act(client,auth,pid,attempt['id'],'capture').json()['status']=='succeeded'
    assert len(balances(client,auth))==6


def test_real_expiry_and_retry_same_intent(client,auth):
    pid=payment(client,auth)
    attempt=start(client,auth,pid,scenario='authorization_expiry').json()
    with next(app.dependency_overrides[get_db]()) as db:
        row=db.get(PaymentAttempt,attempt['id']);row.expires_at=utcnow()-timedelta(seconds=1);db.commit()
    expired=act(client,auth,pid,attempt['id'],'capture')
    assert expired.json()['status']=='expired' and expired.json()['authorization_status']=='expired'
    assert not balances(client,auth)
    result=start(client,auth,pid,scenario='success')
    assert result.status_code==201 and result.json()['status']=='succeeded'
    assert len(client.get(f'/v1/payment_intents/{pid}/attempts',headers=auth).json())==2
    assert len(balances(client,auth))==6


@pytest.mark.parametrize('scenario',['timeout','unknown','delayed'])
def test_unknown_outcome_recovery_prevents_new_attempt(client,auth,scenario):
    pid=payment(client,auth)
    attempt=start(client,auth,pid,scenario=scenario,key='same').json()
    assert start(client,auth,pid,scenario=scenario,key='same').json()['id']==attempt['id']
    assert start(client,auth,pid,scenario='success',key='same').status_code==409
    assert start(client,auth,pid).status_code==409
    assert act(client,auth,pid,attempt['id'],'recover').json()['status']=='succeeded'
    assert len(balances(client,auth))==6


def send_event(client,auth,attempt,monkeypatch,*,key='event-one',outcome='success',amount=100000,reference=None,age=0,bad=False,**extra):
    monkeypatch.setenv('VELTRA_SIMULATOR_EVENT_SECRET','synthetic-inbox-test-secret')
    payload=dict(provider='veltra_simulator',event_key=key,attempt_id=attempt['id'],outcome=outcome,
        amount=amount,currency='PHP',reference=reference or attempt['synthetic_reference'])
    payload.update(extra)
    raw=json.dumps(payload).encode()
    timestamp=str(int(utcnow().timestamp())-age)
    signature=hmac.new(b'synthetic-inbox-test-secret',timestamp.encode()+b'.'+raw,hashlib.sha256).hexdigest()
    return client.post('/v1/simulator/events',headers={**auth,'X-Veltra-Timestamp':timestamp,
        'X-Veltra-Signature':'bad' if bad else signature,'Content-Type':'application/json'},content=raw)


@pytest.mark.parametrize('method',['card','ewallet','qr','bank_transfer','virtual_account','bank_redirect'])
def test_signed_inbox_duplicates_mismatch_conflict_and_late_events(client,auth,monkeypatch,method):
    pid=payment(client,auth)
    attempt=start(client,auth,pid,method,scenario='timeout').json()
    bad=send_event(client,auth,attempt,monkeypatch,bad=True)
    assert bad.status_code==401
    assert send_event(client,auth,attempt,monkeypatch,age=301).status_code==401
    assert send_event(client,auth,attempt,monkeypatch,provider='real_provider').status_code==422
    mismatch=send_event(client,auth,attempt,monkeypatch,key='mismatch',amount=99999)
    assert mismatch.json()['status']=='unmatched'
    assert not balances(client,auth)
    accepted=send_event(client,auth,attempt,monkeypatch)
    assert accepted.status_code==202 and accepted.json()['status']=='processed',accepted.text
    duplicate=send_event(client,auth,attempt,monkeypatch)
    assert duplicate.json()['duplicates']==1
    assert send_event(client,auth,attempt,monkeypatch,outcome='failed').status_code==409
    assert send_event(client,auth,attempt,monkeypatch,key='late-failure',outcome='failed').json()['status']=='ignored'
    report=client.get('/v1/payment_methods/report',headers=auth).json()
    assert report['duplicate_notifications']==1 and report['unmatched_transfers']==1
    assert len(balances(client,auth))==6


def test_pending_inbox_restart_recovery_and_authentication_bypass_denied(client,auth,monkeypatch):
    pid=payment(client,auth)
    attempt=start(client,auth,pid,scenario='authentication_required').json()
    rejected=send_event(client,auth,attempt,monkeypatch)
    assert rejected.json()['status']=='rejected'
    assert not balances(client,auth)
    # Persisted receipt can survive process interruption before processing.
    pid2=payment(client,auth)
    attempt2=start(client,auth,pid2,'bank_transfer').json()
    from backend import payment_methods as engine
    original=engine.process_event
    monkeypatch.setattr(engine,'process_event',lambda *args:None)
    pending=send_event(client,auth,attempt2,monkeypatch,key='restart').json()
    assert pending['status']=='pending'
    monkeypatch.setattr(engine,'process_event',original)
    response=client.post('/v1/simulator/events/'+pending['id']+'/retry',headers=auth)
    assert response.json()['status']=='processed'
    assert len(balances(client,auth))==6


@pytest.mark.parametrize('method',METHODS)
def test_refund_capabilities_compensation_and_limits(client,auth,method):
    pid=payment(client,auth)
    attempt=start(client,auth,pid,method).json()
    if method!='card':act(client,auth,pid,attempt['id'],'approve' if method in {'ewallet','bank_redirect'} else 'recover')
    def refund(amount,key):return client.post(f'/v1/payment_intents/{pid}/refunds',headers={**auth,'Idempotency-Key':key},json={'amount':amount})
    first=refund(25000,'partial')
    if method in {'bank_transfer','virtual_account'}:
        assert first.status_code==409
        assert client.get('/v1/fees/summary',headers=auth).json()['total_platform_fees']==2000
    else:
        assert first.status_code==201,first.text
        assert refund(25000,'partial').json()['id']==first.json()['id']
        assert client.get('/v1/fees/summary',headers=auth).json()['refunded_platform_fees']==500
        assert refund(75000,'rest').status_code==201
        assert refund(1,'excess').status_code==422
        assert client.get('/v1/fees/summary',headers=auth).json()['refunded_platform_fees']==2000
    balances(client,auth)


def test_configuration_ownership_invalid_methods_and_secret_fields(client,auth):
    assert client.put('/v1/payment_methods/card',headers=auth,json={'enabled':False}).status_code==200
    assert start(client,auth,payment(client,auth)).status_code==422
    assert client.put('/v1/payment_methods/digital_wallet',headers=auth,json={'enabled':True}).status_code==422
    assert start(client,auth,payment(client,auth),'ewallet',capture_mode='manual').status_code==422
    assert start(client,auth,payment(client,auth),'qr',scenario='authentication_required').status_code==422
    pid=payment(client,auth)
    assert client.post(f'/v1/payment_intents/{pid}/attempts',headers={**auth,'Idempotency-Key':'raw'},json={'method_id':'card','pan':'4111111111111111'}).status_code==422
    other=client.post('/v1/auth/register',json={'merchant_name':'Other','email':'other-methods@example.test','password':'synthetic-password-123'}).json()
    other_auth={'Authorization':'Bearer '+other['access_token']}
    assert start(client,other_auth,pid).status_code==404
    assert client.get(f'/v1/payment_intents/{pid}/attempts',headers=other_auth).status_code==404
    assert client.get('/v1/payment_methods',headers=other_auth).json()[0]['enabled'] is True


def test_synthetic_saved_consent_is_scoped_and_not_a_mandate(client,auth):
    customer=client.post('/v1/customers',headers=auth,json={'name':'Synthetic Customer','email':'saved@example.test'}).json()['id']
    response=client.post('/v1/payment_method_consents',headers=auth,json={'customer_id':customer,'scope':'synthetic_recurring','consent':True})
    assert response.status_code==201 and response.json()['reference'].startswith('syn_saved_')
    assert response.json()['actual_mandate'] is False
    assert client.post('/v1/payment_method_consents',headers=auth,json={'customer_id':customer,'scope':'synthetic_recurring','consent':False}).status_code==422
    assert client.post('/v1/payment_method_consents',headers=auth,json={'customer_id':customer,'method_id':'qr','scope':'synthetic_recurring','consent':True}).status_code==422

"""Per-payment evidence must never substitute merchant-wide totals."""
from uuid import uuid4
from test_platform_fees import checkout
import pytest

pytestmark=[pytest.mark.financial,pytest.mark.security,pytest.mark.integration]


def test_transaction_evidence_and_public_outcomes(client,auth):
    first,payment=checkout(client,auth)
    checkout(client,auth,amount=100000)
    for index,amount in enumerate([50000,50000]):
        r=client.post('/v1/payment_intents/'+payment['id']+'/refunds',headers={**auth,'Idempotency-Key':'refund-'+str(index)},json={'amount':amount})
        assert r.status_code==201,r.text
    assert client.get('/v1/fees/summary',headers=auth).json()['net_retained_platform_fees']==2000
    evidence=client.get('/v1/fees/payments/'+payment['id'],headers=auth).json()
    assert evidence['net_retained_platform_fee']==0
    assert evidence['refunded_amount']==100000 and evidence['reversed_platform_fee']==2000
    assert len(evidence['refunds'])==2
    entries=evidence['ledger_entries']
    assert entries and sum(e['amount']*(1 if e['side']=='debit' else -1) for e in entries)==0
    assert [e['created_at'] for e in evidence['events']]==sorted(e['created_at'] for e in evidence['events'])
    assert sum(e['type']=='refund.succeeded' for e in evidence['events'])==2
    other=client.post('/v1/auth/register',json={'merchant_name':'Other','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
    assert client.get('/v1/fees/payments/'+payment['id'],headers={'Authorization':'Bearer '+other['access_token']}).status_code==404
    for token in ['tok_declined','tok_timeout']:
        link,pending=checkout(client,auth,token)
        receipt=client.get('/v1/checkout/'+link['id']+'/receipt').json()
        assert receipt['payment_intent_id']==pending['id']
        assert receipt['receipt_id'] is None
        assert set(receipt)=={'payment_intent_id','receipt_id','amount','currency','status','created_at','livemode'}

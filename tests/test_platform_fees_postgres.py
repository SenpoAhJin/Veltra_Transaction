"""Automatic checkout allocation races under restricted PostgreSQL roles."""
from uuid import uuid4
import pytest
from sqlalchemy import select, text
from backend.app import app, get_db, User, set_db_context
from test_postgres_concurrency import postgres_api
from test_connect_postgres import parallel, account_auth
from test_postgres_rls import restricted_postgres

pytestmark=[pytest.mark.postgres,pytest.mark.financial,pytest.mark.security]


def test_automatic_concurrent_capture_and_manual_competition(postgres_api):
    client=postgres_api
    _,auth=account_auth(client)
    link=client.post('/v1/payment_links',headers=auth,json={'amount':100000}).json()
    def pay():return client.post('/v1/checkout/'+link['id']+'/pay',headers={'Idempotency-Key':str(uuid4())},json={'payment_token':'tok_success'})
    outcomes=parallel([pay,pay])
    assert [r.status_code for r in outcomes]==[200,200],[r.text for r in outcomes]
    assert len({r.json()['id'] for r in outcomes})==1
    payment=outcomes[0].json()
    summary=client.get('/v1/fees/summary',headers=auth).json()
    assert len(summary['allocations'])==1
    allocation=summary['allocations'][0]
    assert allocation['platform_fee']==2000 and allocation['seller_amount']==98000
    assert client.post('/v1/connect/allocations',headers={**auth,'Idempotency-Key':'manual'},json={'account_id':allocation['account_id'],'payment_intent_id':payment['id'],'platform_fee':1}).status_code==409
    assert client.post('/v1/connect/accounts/'+allocation['account_id']+'/payouts',headers={**auth,'Idempotency-Key':'payout'},json={'amount':98000}).status_code==201
    def refund():return client.post('/v1/payment_intents/'+payment['id']+'/refunds',headers={**auth,'Idempotency-Key':'refund'},json={'amount':100000})
    refunds=parallel([refund,refund])
    assert [r.status_code for r in refunds]==[201,201],[r.text for r in refunds]
    assert len({r.json()['id'] for r in refunds})==1
    summary=client.get('/v1/fees/summary',headers=auth).json()
    assert len(summary['compensations'])==1 and summary['net_retained_platform_fees']==0
    accounts=client.get('/v1/connect/accounts',headers=auth).json()
    assert accounts[0]['balance']['available']==-98000
    entries=client.get('/v1/ledger/entries',headers=auth).json()
    assert sum(e['amount']*(1 if e['side']=='debit' else -1) for e in entries)==0


def test_platform_report_restricted_role_and_tenant_isolation(restricted_postgres):
    from fastapi.testclient import TestClient
    with TestClient(app) as client:
        account,auth=account_auth(client)
        other,outsider=account_auth(client)
        link=client.post('/v1/payment_links',headers=auth,json={'amount':100000}).json()
        paid=client.post('/v1/checkout/'+link['id']+'/pay',headers={'Idempotency-Key':str(uuid4())},json={'payment_token':'tok_success'})
        assert paid.status_code==200,paid.text
        assert client.get('/v1/fees/summary',headers=outsider).json()['total_platform_fees']==0
        assert client.get('/v1/admin/fees',headers=outsider).status_code==403
        assert client.get('/v1/fees/payments/'+paid.json()['id'],headers=outsider).status_code==404
        with restricted_postgres() as db:
            set_db_context(db,merchant_id=other['merchant_id'])
            user=db.scalar(select(User).where(User.merchant_id==other['merchant_id']))
            user.role='platform_admin';db.commit()
        report=client.get('/v1/admin/fees/'+account['merchant_id'],headers=outsider)
        assert report.status_code==200,report.text
        assert report.json()['total_platform_fees']==2000
        totals=client.get('/v1/admin/fees',headers=outsider)
        assert totals.status_code==200,totals.text
        assert any(row['merchant_id']==account['merchant_id'] and row['total_platform_fees']==2000 for row in totals.json()['revenue_by_merchant'])

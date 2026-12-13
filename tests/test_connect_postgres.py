from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from threading import local
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy import event as sql_event
from sqlalchemy.exc import DBAPIError
from test_postgres_concurrency import postgres_api
from test_postgres_rls import restricted_postgres
from test_connect import connect_setup
from backend.app import set_db_context

pytestmark=[pytest.mark.postgres,pytest.mark.financial,pytest.mark.security]


def account_auth(client):
    account=client.post('/v1/auth/register',json={'merchant_name':'Connect PostgreSQL','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
    return account,{'Authorization':'Bearer '+account['access_token']}


def parallel(functions):
    barrier=Barrier(len(functions))
    def run(fn):barrier.wait(timeout=10);return fn()
    with ThreadPoolExecutor(max_workers=len(functions)) as pool:return list(pool.map(run,functions))


def test_connect_postgres_allocation_payout_refund_races(postgres_api):
    client=postgres_api;_,auth=account_auth(client)
    post,account,payment=connect_setup(client,auth)
    assert post('/v1/connect/accounts/'+account['id']+'/onboarding',{'state':'verified','reason':'Synthetic PostgreSQL verification'}).status_code==200
    body={'account_id':account['id'],'payment_intent_id':payment['id'],'platform_fee':1000}
    allocated=parallel([lambda:post('/v1/connect/allocations',body,'same-allocation')]*2)
    assert [r.status_code for r in allocated]==[201,201],[r.text for r in allocated]
    assert len({r.json()['id'] for r in allocated})==1
    paid=parallel([lambda:post('/v1/connect/accounts/'+account['id']+'/payouts',{'amount':6000},str(uuid4()))]*2)
    assert sorted(r.status_code for r in paid)==[201,422],[r.text for r in paid]
    refunded=parallel([lambda:post('/v1/payment_intents/'+payment['id']+'/refunds',{'amount':6000},str(uuid4()))]*2)
    assert sorted(r.status_code for r in refunded)==[201,422],[r.text for r in refunded]
    history=client.get('/v1/connect/history',headers=auth).json()
    assert len(history['allocations'])==len(history['payouts'])==len(history['compensations'])==1
    assert history['compensations'][0]['seller_amount']+history['compensations'][0]['platform_fee']==6000
    entries=client.get('/v1/ledger/entries',headers=auth).json()
    assert sum(e['amount'] if e['side']=='credit' else -e['amount'] for e in entries)==0


def test_connect_postgres_allocation_against_refund(postgres_api):
    client=postgres_api;_,auth=account_auth(client);post,account,payment=connect_setup(client,auth)
    post('/v1/connect/accounts/'+account['id']+'/onboarding',{'state':'verified','reason':'Synthetic PostgreSQL verification'})
    allocated,refunded=parallel([
        lambda:post('/v1/connect/allocations',{'account_id':account['id'],'payment_intent_id':payment['id'],'platform_fee':1000},'allocation-race'),
        lambda:post('/v1/payment_intents/'+payment['id']+'/refunds',{'amount':10001},'refund-race')])
    assert refunded.status_code==201,refunded.text
    assert allocated.status_code in (201,409),allocated.text
    balance=client.get('/v1/connect/accounts',headers=auth).json()[0]['balance']
    assert balance['available']==0
    history=client.get('/v1/connect/history',headers=auth).json()
    assert len(history['allocations'])==len(history['compensations'])


def test_connect_postgres_rls_and_immutable_history(restricted_postgres):
    from fastapi.testclient import TestClient
    from backend.app import app
    factory=restricted_postgres
    with TestClient(app) as client:
        first,auth=account_auth(client);other,outsider=account_auth(client)
        post,account,payment=connect_setup(client,auth)
        post('/v1/connect/accounts/'+account['id']+'/onboarding',{'state':'verified','reason':'Synthetic PostgreSQL verification'})
        assert post('/v1/connect/allocations',{'account_id':account['id'],'payment_intent_id':payment['id'],'platform_fee':1000},'split').status_code==201
        for table in ('connected_accounts','connect_allocations','connect_compensations','connect_payouts','connect_audit'):
            with factory() as db:
                set_db_context(db,merchant_id=other['merchant_id'])
                assert db.execute(text(f'SELECT * FROM {table}')).all()==[]
        for table in ('connect_allocations','connect_audit'):
            with factory() as db:
                set_db_context(db,merchant_id=first['merchant_id'])
                with pytest.raises(DBAPIError):db.execute(text(f'UPDATE {table} SET id=id'))


def test_same_key_refund_race_posts_one_compensation(postgres_api):
    from backend.app import get_db
    client=postgres_api;_,auth=account_auth(client);post,account,payment=connect_setup(client,auth)
    post('/v1/connect/accounts/'+account['id']+'/onboarding',{'state':'verified','reason':'Synthetic refund race verification'})
    assert post('/v1/connect/allocations',{'account_id':account['id'],'payment_intent_id':payment['id'],'platform_fee':1000},'allocation').status_code==201
    dependency=client.app.dependency_overrides[get_db]();db=next(dependency);engine=db.get_bind();dependency.close()
    reads=Barrier(2);thread=local()
    def after_read(conn,cursor,statement,parameters,context,executemany):
        if 'FROM idempotency_records' in statement and 'same-refund-race' in str(parameters) and not getattr(thread,'waited',False):
            thread.waited=True;reads.wait(timeout=10)
    sql_event.listen(engine,'after_cursor_execute',after_read)
    try:
        refunded=parallel([lambda:post('/v1/payment_intents/'+payment['id']+'/refunds',{'amount':5000},'same-refund-race')]*2)
    finally:sql_event.remove(engine,'after_cursor_execute',after_read)
    assert [r.status_code for r in refunded]==[201,201],[r.text for r in refunded]
    assert refunded[0].json()['id']==refunded[1].json()['id']
    history=client.get('/v1/connect/history',headers=auth).json()
    assert len(history['compensations'])==1
    assert client.get('/v1/connect/accounts',headers=auth).json()[0]['balance']['available']==4501

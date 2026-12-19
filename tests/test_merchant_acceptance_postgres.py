"""Additional merchant transaction races using restricted disposable PostgreSQL."""
from uuid import uuid4
import pytest
from test_postgres_concurrency import postgres_api, _register, _simultaneous
from test_billing import setup_billing
from test_disputes_settlements import succeeded_payment

pytestmark = [pytest.mark.postgres, pytest.mark.integration, pytest.mark.financial]


def checked(response, code=200):
    assert response.status_code == code, response.text
    return response.json()


def test_concurrent_same_key_invoice_payment(postgres_api):
    c=postgres_api; auth=_register(c)
    customer,_,price=setup_billing(c,auth)
    invoice=checked(c.post('/v1/invoices',headers={**auth,'Idempotency-Key':uuid4().hex},json={
        'customer_id':customer['id'],'lines':[{'price_id':price['id'],'quantity':1}]}),201)
    headers={**auth,'Idempotency-Key':uuid4().hex}
    results=_simultaneous([lambda:c.post('/v1/invoices/'+invoice['id']+'/pay',headers=headers,json={'payment_token':'tok_success'})]*2)
    rows=[checked(r) for r in results]
    assert rows[0]['payment_intent_id']==rows[1]['payment_intent_id']
    assert all(r['attempt_count']==1 and r['status']=='paid' for r in rows)
    payments=checked(c.get('/v1/payment_intents',headers=auth))
    assert len(payments)==1
    entries=checked(c.get('/v1/ledger/entries',headers=auth))
    assert len(entries)==2 and sum(e['amount']*(1 if e['side']=='debit' else -1) for e in entries)==0


def test_concurrent_dispute_initial_evidence_and_settlement_replay(postgres_api):
    c=postgres_api;auth=_register(c);payment=succeeded_payment(c,auth)
    body={'payment_intent_id':payment['id'],'processor_reference':'syn_'+uuid4().hex,
          'amount':2500,'reason':'Synthetic dispute','evidence':[{'evidence_type':'receipt','description':'Synthetic receipt'}]}
    cases=[checked(r,201) for r in _simultaneous([lambda:c.post('/v1/disputes',headers=auth,json=body)]*2)]
    assert cases[0]['id']==cases[1]['id'] and all(len(r['evidence'])==1 for r in cases)
    batch={'source_id':'syn_'+uuid4().hex,'rows':[{'external_id':'row','payment_intent_id':payment['id'],'amount':2500}]}
    rows=[checked(r,201) for r in _simultaneous([lambda:c.post('/v1/settlements/import',headers=auth,json=batch)]*2)]
    assert rows[0]['id']==rows[1]['id'] and all(r['matched_count']==1 for r in rows)


@pytest.mark.parametrize('cancel',[False,True])
def test_subscription_renewal_serializes_with_retry_or_cancel(postgres_api,cancel):
    c=postgres_api;auth=_register(c)
    customer,_,price=setup_billing(c,auth,interval='monthly')
    sub=checked(c.post('/v1/subscriptions',headers={**auth,'Idempotency-Key':uuid4().hex},json={
        'customer_id':customer['id'],'price_id':price['id'],'payment_token':'tok_success'}),201)
    def advance():return c.post('/v1/billing/clock/advance',headers=auth,json={'days':32})
    if cancel:
        other=lambda:c.post('/v1/subscriptions/'+sub['id']+'/cancel',headers=auth,json={'at_period_end':False})
    else:
        invoice=checked(c.get('/v1/invoices',headers=auth))[0]
        other=lambda:c.post('/v1/invoices/'+invoice['id']+'/pay',headers={**auth,'Idempotency-Key':uuid4().hex},json={'payment_token':'tok_success'})
    for response in _simultaneous([advance,other]):checked(response)
    invoices=checked(c.get('/v1/invoices',headers=auth))
    assert len(invoices) in ([1,2] if cancel else [2])
    assert all(i['attempt_count']==1 and i['status']=='paid' for i in invoices)
    assert len({i['payment_intent_id'] for i in invoices})==len(invoices)
    entries=checked(c.get('/v1/ledger/entries',headers=auth))
    assert sum(e['amount']*(1 if e['side']=='debit' else -1) for e in entries)==0
    if cancel:assert checked(c.get('/v1/subscriptions',headers=auth))[0]['status']=='canceled'


@pytest.mark.security
@pytest.mark.parametrize('method',['card','ewallet','qr','bank_transfer','virtual_account','bank_redirect'])
def test_dedicated_inbox_login_is_assigned_and_cannot_read_secrets(postgres_api, monkeypatch, method):
    import os
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.exc import DBAPIError
    from backend.app import set_db_context
    from backend.inbox_worker import process_once
    from test_inbox_worker import queue
    admin_url=os.getenv('VELTRA_INBOX_TEST_ADMIN_URL')
    if not admin_url:pytest.skip('Set disposable owner URL to verify inbox provisioning')
    admin=create_engine(admin_url)
    c=postgres_api;auth=_register(c)
    _,merchant,pid,receipt,_=queue(c,auth,monkeypatch,method)
    other=_register(c);other_id=checked(c.get('/v1/me',headers=other))['merchant_id']
    login='inbox_'+uuid4().hex
    password=uuid4().hex+uuid4().hex
    # Identifier and ephemeral password contain only fixed-prefix/UUID hex.
    with admin.begin() as db:
        db.execute(text('CREATE ROLE '+login+" LOGIN PASSWORD '"+password+"' NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION"))
        db.execute(text('GRANT veltra_inbox TO '+login))
        db.execute(text('INSERT INTO inbox_worker_assignments(login_name,merchant_id) VALUES (:login,:merchant)'),{'login':login,'merchant':merchant})
    url=admin.url.set(username=login,password=password)
    engine=create_engine(url,pool_size=2,max_overflow=0)
    factory=sessionmaker(bind=engine,expire_on_commit=False)
    try:
        from backend.service_worker import validate_database
        with monkeypatch.context() as scoped:
            scoped.setenv('INBOX_DATABASE_URL',url.render_as_string(hide_password=False))
            validate_database(factory,'inbox')
        outcomes=_simultaneous([lambda:process_once(factory,merchant=merchant)]*2)
        assert sum(r['attempted'] for r in outcomes)==1
        assert sorted(r['outcome'] for r in outcomes)==['idle','processed']
        assert process_once(factory,merchant=merchant)['outcome']=='idle'
        fees=checked(c.get('/v1/fees/summary',headers=auth))
        assert fees['total_platform_fees']==2000 and fees['allocations'][0]['seller_amount']==98000
        assert checked(c.get('/v1/operations/integrity',headers=auth))['anomalies']==[]
        for sql in ['SELECT password_hash FROM users','SELECT business_label FROM verification_cases',
                    'SELECT * FROM sessions','SELECT * FROM account_challenges','UPDATE ledger_entries SET amount=1',
                    'SET ROLE veltra_runtime','SET ROLE veltra_worker',
                    "UPDATE verification_cases SET state='VERIFIED'",'DELETE FROM ledger_entries',
                    'INSERT INTO inbox_worker_assignments SELECT current_user,id FROM merchants']:
            with factory() as db:
                set_db_context(db,merchant_id=merchant)
                with pytest.raises(DBAPIError):db.execute(text(sql))
        with factory() as db:
            set_db_context(db,merchant_id=other_id)
            assert db.execute(text('SELECT id FROM payment_intents')).all()==[]
            assert db.execute(text('SELECT id FROM merchants WHERE id=:id'),{'id':other_id}).all()==[]
        # Reused pool connection has no transaction-local tenant scope.
        with factory() as db:assert db.execute(text('SELECT id FROM payment_intents')).all()==[]
        with pytest.raises(DBAPIError):process_once(factory,merchant=other_id)
        with admin.begin() as db:
            db.execute(text('GRANT SELECT (token_hash) ON sessions TO '+login))
        try:
            with monkeypatch.context() as scoped:
                scoped.setenv('INBOX_DATABASE_URL',url.render_as_string(hide_password=False))
                with pytest.raises(ValueError,match='privilege drift'):validate_database(factory,'inbox')
        finally:
            with admin.begin() as db:db.execute(text('REVOKE SELECT (token_hash) ON sessions FROM '+login))
        # Operator changes only this disposable login; existing pool is retired.
        replacement=uuid4().hex+uuid4().hex
        with admin.begin() as db:db.execute(text('ALTER ROLE '+login+" PASSWORD '"+replacement+"'"))
        engine.dispose()
        stale=create_engine(url)
        try:
            with pytest.raises(DBAPIError):
                with stale.connect() as db:db.execute(text('SELECT 1'))
        finally:stale.dispose()
        restarted=create_engine(url.set(password=replacement))
        try:
            restarted_factory=sessionmaker(bind=restarted,expire_on_commit=False)
            with monkeypatch.context() as scoped:
                scoped.setenv('INBOX_DATABASE_URL',url.set(password=replacement).render_as_string(hide_password=False))
                validate_database(restarted_factory,'inbox')
            assert process_once(restarted_factory,merchant=merchant)['outcome']=='idle'
        finally:restarted.dispose()
    finally:
        engine.dispose();admin.dispose()



def test_invoice_payment_against_cancellation(postgres_api):
    c=postgres_api;auth=_register(c);customer,_,price=setup_billing(c,auth)
    invoice=checked(c.post('/v1/invoices',headers={**auth,'Idempotency-Key':uuid4().hex},json={
        'customer_id':customer['id'],'lines':[{'price_id':price['id'],'quantity':1}]}),201)
    paid,canceled=_simultaneous([
        lambda:c.post('/v1/invoices/'+invoice['id']+'/pay',headers={**auth,'Idempotency-Key':uuid4().hex},json={'payment_token':'tok_success'}),
        lambda:c.post('/v1/invoices/'+invoice['id']+'/cancel',headers=auth,json={'reason':'Synthetic cancellation race'})])
    final=checked(c.get('/v1/invoices/'+invoice['id'],headers=auth))
    if final['status']=='paid':
        assert paid.status_code==200 and canceled.status_code==409
        assert final['attempt_count']==1
    else:
        assert final['status']=='void' and canceled.status_code==200 and paid.status_code==422
        assert final['attempt_count']==0
        assert checked(c.get('/v1/payment_intents',headers=auth))==[]
    entries=checked(c.get('/v1/ledger/entries',headers=auth))
    assert sum(e['amount']*(1 if e['side']=='debit' else -1) for e in entries)==0


def test_refund_against_reconciliation_and_payout(postgres_api):
    c=postgres_api;auth=_register(c)
    link=checked(c.post('/v1/payment_links',headers=auth,json={'amount':100000}),201)
    payment=checked(c.post('/v1/checkout/'+link['id']+'/pay',headers={'Idempotency-Key':uuid4().hex},json={'payment_token':'tok_success'}))
    allocation=checked(c.get('/v1/fees/summary',headers=auth))['allocations'][0]
    refund,payout=_simultaneous([
        lambda:c.post('/v1/payment_intents/'+payment['id']+'/refunds',headers={**auth,'Idempotency-Key':uuid4().hex},json={'amount':50000}),
        lambda:c.post('/v1/connect/accounts/'+allocation['account_id']+'/payouts',headers={**auth,'Idempotency-Key':uuid4().hex},json={'amount':98000})])
    checked(refund,201);assert payout.status_code in (201,422),payout.text
    batch={'source_id':'syn_'+uuid4().hex,'rows':[{'external_id':'row','payment_intent_id':payment['id'],'amount':50000}]}
    refund2,settlement=_simultaneous([
        lambda:c.post('/v1/payment_intents/'+payment['id']+'/refunds',headers={**auth,'Idempotency-Key':uuid4().hex},json={'amount':10000}),
        lambda:c.post('/v1/settlements/import',headers=auth,json=batch)])
    checked(refund2,201);row=checked(settlement,201)['rows'][0]
    assert (row['expected_amount'],row['status']) in [(50000,'matched'),(40000,'mismatch')]
    replay=checked(c.post('/v1/settlements/import',headers=auth,json=batch),201)
    assert replay['rows'][0]==row
    assert checked(c.get('/v1/operations/integrity',headers=auth))['anomalies']==[]



def test_allocation_against_account_restriction(postgres_api):
    from test_connect import connect_setup
    c=postgres_api;auth=_register(c);post,account,payment=connect_setup(c,auth)
    checked(post('/v1/connect/accounts/'+account['id']+'/onboarding',{'state':'verified','reason':'Synthetic verification'}))
    allocated,restricted=_simultaneous([
        lambda:post('/v1/connect/allocations',{'account_id':account['id'],'payment_intent_id':payment['id'],'platform_fee':1000},uuid4().hex),
        lambda:post('/v1/connect/accounts/'+account['id']+'/onboarding',{'state':'restricted','reason':'Synthetic restriction race'})])
    checked(restricted);assert allocated.status_code in (201,403),allocated.text
    assert checked(c.get('/v1/connect/accounts',headers=auth))[0]['state']=='restricted'
    assert checked(c.get('/v1/operations/integrity',headers=auth))['anomalies']==[]


def test_saved_fee_policy_survives_change_during_parallel_capture(postgres_api,monkeypatch):
    from test_inbox_worker import queue
    from backend.inbox_worker import process_once
    c=postgres_api;auth=_register(c)
    factory,merchant,_,_,_=queue(c,auth,monkeypatch,'qr')
    queue(c,auth,monkeypatch,'ewallet')
    monkeypatch.setenv('VELTRA_PLATFORM_FEE_BPS','500')
    rows=_simultaneous([lambda:process_once(factory,merchant=merchant)]*2)
    assert all(r['outcome']=='processed' for r in rows)
    report=checked(c.get('/v1/fees/summary',headers=auth))
    assert len(report['allocations'])==2
    assert all(a['platform_fee']==2000 and a['seller_amount']==98000 for a in report['allocations'])
    assert checked(c.get('/v1/operations/integrity',headers=auth))['anomalies']==[]



def test_due_subscription_retry_against_manual_invoice_retry(postgres_api):
    c=postgres_api;auth=_register(c);customer,_,price=setup_billing(c,auth,interval='monthly')
    sub=checked(c.post('/v1/subscriptions',headers={**auth,'Idempotency-Key':uuid4().hex},json={
        'customer_id':customer['id'],'price_id':price['id'],'payment_token':'tok_declined'}),201)
    checked(c.post('/v1/subscriptions/'+sub['id']+'/scenario',headers=auth,json={'payment_token':'tok_success'}))
    invoice=checked(c.get('/v1/invoices',headers=auth))[0]
    results=_simultaneous([
        lambda:c.post('/v1/billing/clock/advance',headers=auth,json={'days':3}),
        lambda:c.post('/v1/invoices/'+invoice['id']+'/pay',headers={**auth,'Idempotency-Key':uuid4().hex},json={'payment_token':'tok_success'})])
    for r in results:checked(r)
    invoices=checked(c.get('/v1/invoices',headers=auth))
    assert len(invoices)==1 and invoices[0]['attempt_count']==2 and invoices[0]['status']=='paid'
    assert len([p for p in checked(c.get('/v1/payment_intents',headers=auth)) if p['status']=='succeeded'])==1
    entries=checked(c.get('/v1/ledger/entries',headers=auth))
    assert len(entries)==2 and sum(e['amount']*(1 if e['side']=='debit' else -1) for e in entries)==0

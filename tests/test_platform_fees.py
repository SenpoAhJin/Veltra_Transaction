from uuid import uuid4
import pytest
from backend.platform_fees import fee_amount

@pytest.mark.parametrize('amount,expected',[(1,0),(24,0),(25,1),(75,2),(100000,2000),(10000000000,200000000)])
def test_rounding(amount,expected):
    assert fee_amount(amount,200)==expected

@pytest.mark.parametrize('amount',[0,-1,1.5,True,10000000001])
def test_invalid(amount):
    with pytest.raises(ValueError):fee_amount(amount,200)


def checkout(client,auth,token='tok_success',amount=100000):
    link=client.post('/v1/payment_links',headers=auth,json={'amount':amount,'description':'Sample Product'}).json()
    response=client.post('/v1/checkout/'+link['id']+'/pay',headers={'Idempotency-Key':str(uuid4())},json={'payment_token':token})
    assert response.status_code==200,response.text
    return link,response.json()


def test_checkout_fee_refund_history(client,auth,monkeypatch):
    link,payment=checkout(client,auth)
    summary=client.get('/v1/fees/summary',headers=auth).json()
    assert summary['total_platform_fees']==2000
    a=summary['allocations'][0]
    assert a['seller_amount']==98000 and a['amount']==100000
    monkeypatch.setenv('VELTRA_PLATFORM_FEE_BPS','300')
    assert client.post('/v1/checkout/'+link['id']+'/pay',headers={'Idempotency-Key':'retry'},json={'payment_token':'tok_success'}).json()['id']==payment['id']
    assert client.get('/v1/fees/summary',headers=auth).json()['allocations']==summary['allocations']
    journey=client.get('/v1/fees/payments/'+payment['id'],headers=auth)
    assert journey.status_code==200,journey.text
    assert journey.json()['receipt_id']==payment['id']
    assert client.get('/v1/checkout/'+link['id']+'/receipt').json()['receipt_id']==payment['id']
    assert client.get('/v1/admin/fees/any',headers=auth).status_code==403
    for i,amount in enumerate([1,33333,66666]):
        headers={**auth,'Idempotency-Key':'refund'+str(i)}
        url='/v1/payment_intents/'+payment['id']+'/refunds'
        r=client.post(url,headers=headers,json={'amount':amount})
        assert r.status_code==201,r.text
        assert client.post(url,headers=headers,json={'amount':amount}).json()['id']==r.json()['id']
    summary=client.get('/v1/fees/summary',headers=auth).json()
    assert summary['net_retained_platform_fees']==0
    assert sum(x['seller_amount'] for x in summary['compensations'])==98000
    entries=client.get('/v1/ledger/entries',headers=auth).json()
    assert sum(x['amount']*(1 if x['side']=='debit' else -1) for x in entries)==0


def test_pending_and_declined_no_earned_fees(client,auth):
    for token in ['tok_timeout','tok_declined']:
        link,payment=checkout(client,auth,token)
        replay=client.post('/v1/checkout/'+link['id']+'/pay',headers={'Idempotency-Key':str(uuid4())},json={'payment_token':'tok_success'})
        assert replay.json()['id']==payment['id']
    assert client.get('/v1/fees/summary',headers=auth).json()['total_platform_fees']==0
    r=client.post('/v1/payment_intents/'+payment['id']+'/resolve',headers=auth,json={'payment_token':'tok_success'})
    assert r.status_code==200 # terminal failure is immutable


def test_delayed_capture_and_isolation(client,auth):
    link,payment=checkout(client,auth,'tok_timeout')
    for _ in range(2):
        assert client.post('/v1/payment_intents/'+payment['id']+'/resolve',headers=auth,json={'payment_token':'tok_success'}).status_code==200
    assert len(client.get('/v1/fees/summary',headers=auth).json()['allocations'])==1
    other=client.post('/v1/auth/register',json={'merchant_name':'Other','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
    headers={'Authorization':'Bearer '+other['access_token']}
    assert client.get('/v1/fees/summary',headers=headers).json()['total_platform_fees']==0
    assert client.get('/v1/fees/payments/'+payment['id'],headers=headers).status_code==404

def test_capture_keeps_attempt_policy_and_future_policy_changes(client,auth,monkeypatch):
    link,payment=checkout(client,auth,'tok_timeout')
    monkeypatch.setenv('VELTRA_PLATFORM_FEE_BPS','300')
    client.post('/v1/payment_intents/'+payment['id']+'/resolve',headers=auth,json={'payment_token':'tok_success'})
    checkout(client,auth)
    allocations=client.get('/v1/fees/summary',headers=auth).json()['allocations']
    by_payment={a['payment_intent_id']:a for a in allocations}
    assert by_payment[payment['id']]['platform_fee']==2000
    assert by_payment[payment['id']]['policy_version'].endswith('bps-200')
    assert sorted(a['platform_fee'] for a in allocations)==[2000,3000]


def test_zero_fee_and_price_tenant_validation(client,auth):
    link,payment=checkout(client,auth,amount=1)
    allocation=client.get('/v1/fees/summary',headers=auth).json()['allocations'][0]
    assert allocation['platform_fee']==0 and allocation['seller_amount']==1
    refund=client.post('/v1/payment_intents/'+payment['id']+'/refunds',headers={**auth,'Idempotency-Key':'tiny-refund'},json={'amount':1})
    assert refund.status_code==201,refund.text
    assert client.post('/v1/payment_intents/'+payment['id']+'/refunds',headers={**auth,'Idempotency-Key':'excess'},json={'amount':1}).status_code==422
    assert client.post('/v1/payment_links',headers=auth,json={'amount':100000,'price_id':'another-tenant-price'}).status_code==422


def test_migration_from_actual_previous_fee_schema(tmp_path):
    import os,sqlite3,subprocess,sys
    database=tmp_path/'fee-upgrade.db'
    env={**os.environ,'DATABASE_URL':'sqlite:///'+str(database)}
    subprocess.run([sys.executable,'-m','alembic','upgrade','0015_merchant_onboarding'],env=env,check=True,capture_output=True)
    with sqlite3.connect(database) as db:
        for table,column in [('payment_intents','fee_policy'),('payment_intents','fee_bps'),('connect_allocations','policy_version'),('payment_links','price_id')]:
            if column in {c[1] for c in db.execute('PRAGMA table_info('+table+')')}:
                db.execute('ALTER TABLE '+table+' DROP COLUMN '+column)
        db.execute("INSERT INTO merchants (id,name,created_at) VALUES ('fee-upgrade','Existing Merchant','2026-12-15')")
    subprocess.run([sys.executable,'-m','alembic','upgrade','head'],env=env,check=True,capture_output=True)
    with sqlite3.connect(database) as db:
        assert db.execute("SELECT name FROM merchants WHERE id='fee-upgrade'").fetchone()==('Existing Merchant',)
        assert {'fee_policy','fee_bps'} <= {c[1] for c in db.execute('PRAGMA table_info(payment_intents)')}
        assert 'policy_version' in {c[1] for c in db.execute('PRAGMA table_info(connect_allocations)')}

def test_separate_cost_schedule_configuration(monkeypatch):
    from backend.platform_fees import separate_cost_policies
    monkeypatch.delenv('VELTRA_PROVIDER_COST_BPS',raising=False)
    monkeypatch.delenv('VELTRA_PLATFORM_FEE_TAX_BPS',raising=False)
    assert separate_cost_policies()['provider_cost']['bps'] is None
    monkeypatch.setenv('VELTRA_PROVIDER_COST_BPS','150')
    monkeypatch.setenv('VELTRA_PLATFORM_FEE_TAX_BPS','1200')
    policies=separate_cost_policies()
    assert policies['provider_cost']['bps']==150
    assert policies['platform_fee_tax']['bps']==1200
    assert policies['provider_cost']['applied'] is False
    assert policies['platform_fee_tax']['recorded_cost'] is None
    monkeypatch.setenv('VELTRA_PROVIDER_COST_BPS','-1')
    with pytest.raises(ValueError):separate_cost_policies()

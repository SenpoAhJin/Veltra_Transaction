from datetime import timedelta
from uuid import uuid4
import pytest
from sqlalchemy import select
from backend.app import PaymentLink, SessionToken, get_db, app, utcnow


def create(client, auth, **details):
    return client.post('/v1/payment_links', headers={**auth, 'Idempotency-Key':'creation'},
                       json={'amount':100000,'description':'Sample Product', **details})


def test_creation_replay_conflict_detail_isolation(client, auth):
    first = create(client, auth)
    assert first.status_code == 201
    link = first.json()
    assert create(client, auth).json()['id'] == link['id']
    assert create(client, auth, amount=1234).status_code == 409
    assert len(client.get('/v1/payment_links',headers=auth).json()) == 1
    assert client.get('/v1/payment_links/'+link['id'], headers=auth).json()['created_at']
    account = client.post('/v1/auth/register',json={'merchant_name':'Other Store','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
    other = {'Authorization':'Bearer '+account['access_token']}
    assert client.get('/v1/payment_links/'+link['id'],headers=other).status_code == 404
    assert client.post('/v1/payment_links/'+link['id']+'/disable',headers=other).status_code == 404
    assert create(client, other).json()['id'] != link['id']
    assert client.get('/v1/payment_links').status_code == 401


def test_disable_expire_and_completed_history(client, auth):
    link = create(client, auth).json()
    path = '/v1/payment_links/'+link['id']
    for _ in range(2):
        assert client.post(path+'/disable',headers=auth).json()['status'] == 'disabled'
    assert client.get(link['url']).status_code == 404
    assert client.post('/v1/checkout/'+link['id']+'/pay',headers={'Idempotency-Key':'pay'},json={'payment_token':'tok_success'}).status_code == 404
    assert create(client, auth).json()['id'] == link['id']
    expired = client.post('/v1/payment_links',headers=auth,json={'amount':100000,'expires_at':(utcnow()+timedelta(hours=1)).isoformat()}).json()
    with app.dependency_overrides[get_db]().__next__() as db:
        row = db.get(PaymentLink,expired['id']);row.expires_at = utcnow()-timedelta(seconds=1);db.commit()
    assert client.get('/v1/payment_links/'+expired['id'],headers=auth).json()['status'] == 'expired'
    assert client.get(expired['url']).status_code == 404
    assert client.post('/v1/checkout/'+expired['id']+'/pay',headers={'Idempotency-Key':'pay-expired'},json={'payment_token':'tok_success'}).status_code == 404
    paid = client.post('/v1/payment_links',headers=auth,json={'amount':100000}).json()
    payment = client.post('/v1/checkout/'+paid['id']+'/pay',headers={'Idempotency-Key':'paid'},json={'payment_token':'tok_success'}).json()
    assert client.post('/v1/payment_links/'+paid['id']+'/disable',headers=auth).json()['status'] == 'paid'
    assert client.post('/v1/checkout/'+paid['id']+'/pay',headers={'Idempotency-Key':'replay'},json={'payment_token':'tok_declined'}).json()['id'] == payment['id']
    assert client.get('/v1/checkout/'+paid['id']+'/receipt').json()['receipt_id'] == payment['id']
    report = client.get('/v1/fees/summary',headers=auth).json()
    assert report['total_platform_fees'] == 2000
    assert report['allocations'][0]['seller_amount'] == 98000


def test_pagination_search_status_and_intelligence(client, auth):
    for index in range(5):
        assert client.post('/v1/payment_links',headers=auth,json={'amount':100000,'description':f'Product {index}'}).status_code == 201
    first = client.get('/v1/payment_links?limit=2',headers=auth).json()
    second = client.get('/v1/payment_links?limit=2&offset=2',headers=auth).json()
    assert len(first) == len(second) == 2
    assert not {x['id'] for x in first} & {x['id'] for x in second}
    assert len(client.get('/v1/payment_links?q=Product%201',headers=auth).json()) == 1
    assert client.get('/v1/payment_links?q=%25',headers=auth).json() == []
    client.post('/v1/payment_links/'+first[0]['id']+'/disable',headers=auth)
    assert len(client.get('/v1/payment_links?status=disabled',headers=auth).json()) == 1
    answer = client.post('/v1/intelligence/ask',headers=auth,json={'question':'Show my active payment links'}).json()
    assert len(answer['facts']) == 4 and answer['read_only']
    detail = client.post('/v1/intelligence/ask',headers=auth,json={'question':'Why is this link unavailable?','context':{'type':'payment_link','id':first[0]['id']}}).json()
    assert detail['facts'][0]['status'] == 'disabled'
    fees = client.post('/v1/intelligence/ask',headers=auth,json={'question':'How much did Veltra charge?'} )
    assert fees.status_code == 200 and 'PHP 0.00' in fees.json()['answer']


@pytest.mark.parametrize('amount',[0,-1,True,1.1,10000000001])
def test_invalid_amount(client,auth,amount):
    assert create(client,auth,amount=amount).status_code == 422


def test_expiry_and_session_validation(client,auth):
    assert create(client,auth,expires_at='2020-01-01T00:00:00Z').status_code == 422
    assert create(client,auth,expires_at='2030-01-01T00:00:00').status_code == 422
    with app.dependency_overrides[get_db]().__next__() as db:
        session = db.scalar(select(SessionToken));session.expires_at=utcnow()-timedelta(seconds=1);db.commit()
    assert client.get('/v1/payment_links',headers=auth).status_code == 401


def test_upgrade_preserves_legacy_link_without_repricing(tmp_path):
    import os, sqlite3, subprocess, sys
    database=tmp_path/'links-upgrade.db'
    env={**os.environ,'DATABASE_URL':'sqlite:///'+str(database)}
    def migrate(target):
        result=subprocess.run([sys.executable,'-m','alembic','upgrade',target],env=env,capture_output=True,text=True)
        assert result.returncode==0,result.stderr
    migrate('0016_platform_fees')
    with sqlite3.connect(database) as db:
        db.execute("INSERT INTO merchants (id,name,created_at) VALUES ('legacy-store','Existing Store','2026-12-15')")
        db.execute("INSERT INTO payment_links (id,merchant_id,amount,currency,description,active,created_at) VALUES ('legacy-link','legacy-store',100000,'PHP','Existing Product',1,'2026-12-15')")
    migrate('head')
    with sqlite3.connect(database) as db:
        assert db.execute('SELECT amount,active,expires_at,creation_key,creation_hash FROM payment_links').fetchone()==(100000,1,None,None,None)
        assert db.execute('SELECT count(*) FROM connect_allocations').fetchone()==(0,)

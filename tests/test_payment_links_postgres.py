"""Creation and disable/capture races using a restricted PostgreSQL login."""
from uuid import uuid4
import pytest
from test_postgres_concurrency import postgres_api
from test_connect_postgres import parallel, account_auth

pytestmark = [pytest.mark.postgres,pytest.mark.financial,pytest.mark.security]


def test_creation_concurrency_and_lifecycle_race(postgres_api):
    client=postgres_api
    _,auth=account_auth(client)
    headers={**auth,'Idempotency-Key':uuid4().hex}
    def create():
        return client.post('/v1/payment_links',headers=headers,json={'amount':100000,'description':'Sample Product'})
    results=parallel([create,create])
    assert [r.status_code for r in results]==[201,201], [r.text for r in results]
    assert len({r.json()['id'] for r in results})==1
    link=results[0].json()
    assert client.post('/v1/payment_links',headers=headers,json={'amount':200000}).status_code==409
    def disable():
        return client.post('/v1/payment_links/'+link['id']+'/disable',headers=auth)
    def pay():
        return client.post('/v1/checkout/'+link['id']+'/pay',headers={'Idempotency-Key':uuid4().hex},json={'payment_token':'tok_success'})
    disabled,payment=parallel([disable,pay])
    assert disabled.status_code==200
    assert payment.status_code in (200,404),payment.text
    report=client.get('/v1/fees/summary',headers=auth).json()
    if payment.status_code==200:
        assert report['total_platform_fees']==2000
        assert client.get('/v1/checkout/'+link['id']+'/receipt').status_code==200
        assert pay().json()['id']==payment.json()['id']
    else:
        assert report['total_platform_fees']==0
        assert pay().status_code==404

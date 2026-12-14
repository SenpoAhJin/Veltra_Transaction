from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from backend.app import app
from backend.intelligence_api import CATALOG
from test_postgres_rls import restricted_postgres

pytestmark=[pytest.mark.postgres,pytest.mark.security,pytest.mark.integration]


def test_intelligence_under_forced_rls(restricted_postgres):
    with TestClient(app) as client:
        headers=[]
        for _ in range(2):
            result=client.post('/v1/auth/register',json={'merchant_name':'Intelligence RLS',
                'email':uuid4().hex+'@example.test','password':'synthetic-password-123'})
            assert result.status_code==201,result.text
            headers.append({'Authorization':'Bearer '+result.json()['access_token']})
        one,two=headers
        result=client.post('/v1/payment_intents',headers={**one,'Idempotency-Key':str(uuid4())},json={'amount':98765,'description':'RLS evidence'})
        assert result.status_code==201,result.text
        rid=result.json()['id']
        for kind in CATALOG:
            result=client.get('/v1/search',headers=one,params={'q':rid,'kind':kind})
            assert result.status_code==200,(kind,result.text)
        assert client.get('/v1/search',headers=one,params={'q':rid}).json()['results'][0]['id']==rid
        assert client.get('/v1/search',headers=two,params={'q':rid}).json()['results']==[]
        assert client.post('/v1/intelligence/ask',headers=one,json={'question':'Explain','context':{'type':'payment','id':rid}}).status_code==200
        assert client.post('/v1/intelligence/ask',headers=two,json={'question':'Explain','context':{'type':'payment','id':rid}}).status_code==404

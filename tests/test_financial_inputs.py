import pytest

pytestmark=[pytest.mark.financial,pytest.mark.security]


@pytest.mark.parametrize('amount',[1.5,True,'1000'])
def test_financial_apis_reject_coerced_minor_units(client,auth,amount):
    headers={**auth,'Idempotency-Key':'invalid-integer'}
    assert client.post('/v1/payment_intents',headers=headers,json={'amount':amount}).status_code==422
    assert client.post('/v1/payment_links',headers=auth,json={'amount':amount}).status_code==422
    assert client.post('/v1/prices',headers=auth,json={'product_id':'missing','unit_amount':amount}).status_code==422
    assert client.post('/v1/payment_intents/missing/refunds',headers=headers,json={'amount':amount}).status_code==422
    assert client.post('/v1/disputes',headers=auth,json={'payment_intent_id':'missing','processor_reference':'synthetic','reason':'Synthetic dispute','amount':amount}).status_code==422
    assert client.post('/v1/settlements/import',headers=auth,json={'source_id':'synthetic','rows':[{'external_id':'synthetic','payment_intent_id':'missing','amount':amount}]}).status_code==422


def test_customer_backend_rejects_blank_name_and_invalid_email(client,auth):
    assert client.post('/v1/customers',headers=auth,json={'name':'   ','email':'synthetic@example.test'}).status_code==422
    assert client.post('/v1/customers',headers=auth,json={'name':'Synthetic','email':'invalid-address'}).status_code==422

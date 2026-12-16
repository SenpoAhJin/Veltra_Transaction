from types import SimpleNamespace
from backend.intelligence_api import presentation


def test_persisted_payment_success_copy():
    facts=[{'status':'succeeded','amount_minor':100000,'currency':'PHP'}]
    result=presentation('evidence',None,facts,'did the customer pay?',SimpleNamespace(type='payment'))
    assert result['answer']=='Yes. The test payment of PHP 1,000.00 was successfully recorded.'
    assert facts[0]['status']=='succeeded'


def test_expired_link_explanation():
    result=presentation('evidence',None,[{'status':'expired'}],'why unavailable?',SimpleNamespace(type='payment_link'))
    assert result['answer']=='This payment link has expired.'

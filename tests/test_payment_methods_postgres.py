"""Restricted PostgreSQL locks, tenant policies and event race verification."""
from uuid import uuid4
import pytest
from sqlalchemy import select, text
from backend.app import app, User, set_db_context
from backend.payment_methods import PaymentAttempt, ProviderEventInbox, MerchantMethodConfiguration
from test_postgres_concurrency import postgres_api
from test_postgres_rls import restricted_postgres
from test_connect_postgres import parallel, account_auth
from test_payment_methods import payment, start, act, balances, send_event

pytestmark=[pytest.mark.postgres,pytest.mark.financial,pytest.mark.security]


@pytest.mark.parametrize('method',['card','ewallet','qr','bank_transfer','virtual_account','bank_redirect'])
def test_concurrent_attempt_and_confirmation(postgres_api,method,monkeypatch):
    client=postgres_api
    _,auth=account_auth(client)
    pid=payment(client,auth)
    def create():return start(client,auth,pid,method,scenario='timeout',key='concurrent')
    attempts=parallel([create,create])
    assert [r.status_code for r in attempts]==[201,201],[r.text for r in attempts]
    assert attempts[0].json()['id']==attempts[1].json()['id']
    attempt=attempts[0].json()
    def incoming():return send_event(client,auth,attempt,monkeypatch)
    results=parallel([incoming,incoming])
    assert [r.status_code for r in results]==[202,202],[r.text for r in results]
    assert len({r.json()['id'] for r in results})==1
    assert len(balances(client,auth))==6
    report=client.get('/v1/fees/summary',headers=auth).json()
    assert report['total_platform_fees']==2000 and len(report['allocations'])==1
    assert client.get('/v1/payment_methods/report',headers=auth).json()['duplicate_notifications']==1


def test_concurrent_manual_capture_and_refund(postgres_api):
    client=postgres_api
    _,auth=account_auth(client)
    pid=payment(client,auth)
    attempt=start(client,auth,pid,scenario='authorization').json()
    def capture():return act(client,auth,pid,attempt['id'],'capture')
    outcomes=parallel([capture,capture])
    assert [r.status_code for r in outcomes]==[200,200],[r.text for r in outcomes]
    assert len(balances(client,auth))==6
    def refund():return client.post(f'/v1/payment_intents/{pid}/refunds',headers={**auth,'Idempotency-Key':'same'},json={'amount':100000,'scenario':'pending'})
    pending=parallel([refund,refund])
    assert [r.status_code for r in pending]==[201,201]
    rid=pending[0].json()['id']
    def resolve():return client.post(f'/v1/payment_intents/{pid}/refunds/{rid}/resolve',headers=auth,json={'outcome':'success'})
    final=parallel([resolve,resolve])
    assert [r.status_code for r in final]==[200,200],[r.text for r in final]
    report=client.get('/v1/fees/summary',headers=auth).json()
    assert report['refunded_platform_fees']==2000 and len(report['compensations'])==1
    balances(client,auth)


def test_new_tables_forced_rls_and_pool_reuse(restricted_postgres):
    from fastapi.testclient import TestClient
    factory=restricted_postgres
    with TestClient(app) as client:
        one,auth=account_auth(client)
        _,other=account_auth(client)
        pid=payment(client,auth)
        attempt=start(client,auth,pid,'qr').json()
        profile=client.get('/v1/me',headers=auth).json()
        other_profile=client.get('/v1/me',headers=other).json()
        with factory() as db:
            flags=db.execute(text("SELECT relname,relrowsecurity,relforcerowsecurity FROM pg_class WHERE relname IN ('payment_attempts','provider_event_inbox','merchant_method_configurations','payment_method_consents','subscription_method_bindings')")).all()
            assert len(flags)==5 and all(r[1] and r[2] for r in flags)
            set_db_context(db,merchant_id=other_profile['merchant_id'])
            assert db.get(PaymentAttempt,attempt['id']) is None
            db.rollback()
            assert db.get(PaymentAttempt,attempt['id']) is None
            set_db_context(db,merchant_id=profile['merchant_id'])
            assert db.get(PaymentAttempt,attempt['id']) is not None
        assert client.get(f'/v1/payment_intents/{pid}/attempts',headers=other).status_code==404


def test_consent_bound_recurring_restricted_postgres(postgres_api):
    from test_payment_methods_extended import test_saved_consent_subscription_renewal_uses_method_engine
    _,auth=account_auth(postgres_api)
    test_saved_consent_subscription_renewal_uses_method_engine(postgres_api,auth)

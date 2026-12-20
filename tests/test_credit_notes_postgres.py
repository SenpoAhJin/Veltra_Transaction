"""Restricted-role financial serialization, RLS and database immutability."""
from uuid import uuid4
import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from backend.app import app, get_db, set_db_context
from backend.credit_notes import CreditNote
from test_postgres_concurrency import postgres_api, _register, _simultaneous
from test_credit_notes import prepare, credit, pay, inspect

pytestmark = [pytest.mark.postgres, pytest.mark.integration, pytest.mark.financial]


def test_restricted_adjusted_payment_and_refund(postgres_api):
    from test_credit_notes import test_partial_credit_adjusted_payment_refund_and_append_only_evidence as journey
    journey(postgres_api,_register(postgres_api))


@pytest.mark.parametrize('same_key',[True,False])
def test_concurrent_issuance_limit_and_replay(postgres_api,same_key):
    client,auth=postgres_api,_register(postgres_api)
    invoice=prepare(client,auth)
    key=uuid4().hex
    results=_simultaneous([lambda:credit(client,auth,invoice,6000,key),
        lambda:credit(client,auth,invoice,6000,key if same_key else None)])
    assert sorted(r.status_code for r in results)==([201,201] if same_key else [201,422])
    assert inspect(client,auth,invoice)['credited_amount']==6000


def test_credit_versus_payment_charges_only_serialized_balance(postgres_api):
    client,auth=postgres_api,_register(postgres_api)
    invoice=prepare(client,auth)
    results=_simultaneous([lambda:credit(client,auth,invoice),lambda:pay(client,auth,invoice)])
    assert results[0].status_code in {201,409} and results[1].status_code==200
    current=inspect(client,auth,invoice)
    assert current['status']=='paid' and current['amount_due']==0
    assert current['captured_amount']+current['credited_amount']==10000
    entries=client.get('/v1/ledger/entries',headers=auth).json()
    assert len(entries)==2 and {e['amount'] for e in entries}=={current['captured_amount']}


def test_credit_versus_void_preserves_history(postgres_api):
    client,auth=postgres_api,_register(postgres_api)
    invoice=prepare(client,auth)
    results=_simultaneous([lambda:credit(client,auth,invoice),lambda:client.post(
        f"/v1/invoices/{invoice['id']}/cancel",headers=auth,json={'reason':'Concurrent cancellation'})])
    assert results[0].status_code in {201,409} and results[1].status_code==200
    current=inspect(client,auth,invoice)
    assert current['status']=='void' and current['amount_due']==0
    assert current['credited_amount']==(2500 if results[0].status_code==201 else 0)
    assert client.get('/v1/ledger/entries',headers=auth).json()==[]


def test_credit_versus_renewal_preserves_period_and_plan(postgres_api):
    from test_subscription_changes import prepare as recurring
    client,auth=postgres_api,_register(postgres_api)
    sub,old,_=recurring(client,auth,'tok_declined')
    invoice=client.get('/v1/invoices',headers=auth).json()[0]
    results=_simultaneous([lambda:credit(client,auth,invoice,3500),lambda:client.post(
        '/v1/billing/clock/advance',headers=auth,json={'days':32})])
    assert results[0].status_code==201 and results[1].status_code==200
    current=inspect(client,auth,invoice)
    assert current['status']=='credited' and current['period_end']==invoice['period_end']
    assert current['lines']==invoice['lines'] and current['subscription_id']==sub['id']
    assert all(i['total']==old['unit_amount'] for i in client.get('/v1/invoices',headers=auth).json())
    assert client.get('/v1/ledger/entries',headers=auth).json()==[]


def test_forced_rls_append_only_constraints_and_worker_privileges(postgres_api):
    client,auth=postgres_api,_register(postgres_api)
    invoice=prepare(client,auth)
    note=credit(client,auth,invoice).json()
    other=_register(client)
    merchant=client.get('/v1/me',headers=auth).json()['merchant_id']
    foreign=client.get('/v1/me',headers=other).json()['merchant_id']
    generator=app.dependency_overrides[get_db]()
    db=next(generator)
    try:
        assert not db.execute(text('SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname=current_user')).scalar()
        assert tuple(db.execute(text("SELECT relrowsecurity,relforcerowsecurity FROM pg_class WHERE oid='credit_notes'::regclass")).one())==(True,True)
        assert not db.execute(text("SELECT has_table_privilege('veltra_inbox','credit_notes','SELECT')")).scalar()
        set_db_context(db,merchant_id=foreign)
        assert db.scalars(select(CreditNote).where(CreditNote.id==note['id'])).all()==[]
        assert db.execute(text('UPDATE credit_notes SET reason=:reason WHERE id=:id'),{'reason':'Foreign update','id':note['id']}).rowcount==0
        db.rollback()
        for statement, expected in (('UPDATE credit_notes SET amount=1 WHERE id=:id','immutable'),
                                    ('DELETE FROM credit_notes WHERE id=:id','permission denied')):
            set_db_context(db,merchant_id=merchant)
            with pytest.raises(DBAPIError,match=expected):
                db.execute(text(statement),{'id':note['id']})
            db.rollback()
        set_db_context(db,merchant_id=merchant)
        original=db.get(CreditNote,note['id'])
        values={c.name:getattr(original,c.name) for c in CreditNote.__table__.columns}
        for changes in ({'amount':9000},{'customer_id':str(uuid4())},{'actor_id':str(uuid4())},{'merchant_id':foreign}):
            set_db_context(db,merchant_id=merchant)
            candidate={**values,'id':str(uuid4()),'number':'CN-'+uuid4().hex[:12],'idempotency_key':uuid4().hex,**changes}
            with pytest.raises(DBAPIError):
                db.execute(CreditNote.__table__.insert().values(**candidate))
            db.rollback()
        set_db_context(db,merchant_id=merchant)
        with pytest.raises(DBAPIError):
            db.execute(CreditNote.__table__.insert().values(**{**values,'id':str(uuid4()),'number':'CN-'+uuid4().hex[:12]}))
        db.rollback()
    finally:
        generator.close()


def test_postgres_outbox_rollback(postgres_api,monkeypatch):
    from test_credit_notes import test_outbox_failure_rolls_back_note_and_invoice as journey
    journey(postgres_api,_register(postgres_api),monkeypatch)


def test_credit_versus_subscription_cancellation_never_reactivates(postgres_api):
    from test_subscription_changes import prepare as recurring
    client,auth=postgres_api,_register(postgres_api)
    sub,_,_=recurring(client,auth,'tok_declined')
    invoice=client.get('/v1/invoices',headers=auth).json()[0]
    results=_simultaneous([lambda:credit(client,auth,invoice,3500),lambda:client.post(
        f"/v1/subscriptions/{sub['id']}/cancel",headers=auth,json={'at_period_end':False})])
    assert results[0].status_code==201 and results[1].status_code==200
    assert inspect(client,auth,invoice)['status']=='credited'
    assert client.get('/v1/subscriptions',headers=auth).json()[0]['status']=='canceled'
    assert client.get('/v1/ledger/entries',headers=auth).json()==[]


def test_restricted_saved_method_fee_and_refund(postgres_api):
    from test_credit_notes import test_saved_method_retries_cannot_collect_old_invoice_intents as journey
    journey(postgres_api,_register(postgres_api))

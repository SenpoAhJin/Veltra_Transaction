"""Restricted PostgreSQL change, renewal and cancellation races."""
from uuid import uuid4
import pytest
from sqlalchemy import select, text
from backend.app import app, get_db, set_db_context
from backend.subscription_changes import SubscriptionChange
from test_postgres_concurrency import postgres_api, _register, _simultaneous
from test_subscription_changes import prepare, schedule
from test_subscription_changes import test_next_cycle_change_preserves_paid_history_and_applies_once as change_journey

pytestmark = [pytest.mark.postgres, pytest.mark.integration, pytest.mark.financial]


def test_restricted_change_journey(postgres_api):
    change_journey(postgres_api, _register(postgres_api))


def test_concurrent_schedule_replay_and_forced_rls(postgres_api):
    client, auth = postgres_api, _register(postgres_api)
    sub, _, new = prepare(client, auth)
    key = uuid4().hex
    results = _simultaneous([lambda: schedule(client, auth, sub, new, key)] * 2)
    assert [r.status_code for r in results] == [201, 201]
    assert results[0].json()['id'] == results[1].json()['id']
    other = _register(client)
    foreign_merchant = client.get('/v1/me', headers=other).json()['merchant_id']
    generator = app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        assert not db.execute(text('SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname=current_user')).scalar()
        flags = db.execute(text("SELECT relrowsecurity,relforcerowsecurity FROM pg_class WHERE oid='subscription_changes'::regclass")).one()
        assert tuple(flags) == (True, True)
        set_db_context(db, merchant_id=foreign_merchant)
        assert db.scalars(select(SubscriptionChange).where(SubscriptionChange.subscription_id == sub['id'])).all() == []
        assert db.execute(text('UPDATE subscription_changes SET reason=:reason WHERE id=:id'),
            {'reason': 'foreign update', 'id': results[0].json()['id']}).rowcount == 0
    finally:
        generator.close()


def test_renewal_and_cancel_change_race_has_one_consistent_invoice(postgres_api):
    client, auth = postgres_api, _register(postgres_api)
    sub, old, new = prepare(client, auth)
    assert schedule(client, auth, sub, new).status_code == 201
    path = f"/v1/subscriptions/{sub['id']}"
    results = _simultaneous([
        lambda: client.post(path + '/changes/cancel', headers=auth),
        lambda: client.post('/v1/billing/clock/advance', headers=auth, json={'days': 32})])
    assert all(r.status_code == 200 for r in results), [r.text for r in results]
    history = client.get(path + '/changes', headers=auth).json()
    invoices = client.get('/v1/invoices', headers=auth).json()
    assert len(invoices) == 2
    renewal = next(i for i in invoices if i['lines'][0]['price_id'] == new['id']) if history[0]['status'] == 'applied' else None
    if renewal:
        assert renewal['total'] == new['unit_amount']
    else:
        assert history[0]['status'] == 'canceled'
        assert all(i['total'] == old['unit_amount'] for i in invoices)


def test_schedule_and_subscription_cancellation_race(postgres_api):
    client, auth = postgres_api, _register(postgres_api)
    sub, _, new = prepare(client, auth, 'tok_declined')
    results = _simultaneous([
        lambda: schedule(client, auth, sub, new),
        lambda: client.post(f"/v1/subscriptions/{sub['id']}/cancel", headers=auth, json={'at_period_end': True})])
    assert results[0].status_code in {201, 409} and results[1].status_code == 200
    history = client.get(f"/v1/subscriptions/{sub['id']}/changes", headers=auth).json()
    assert all(h['status'] == 'canceled' for h in history)
    assert client.post('/v1/billing/clock/advance', headers=auth, json={'days': 32}).json()['subscription_invoices_processed'] == 0
    assert client.get('/v1/ledger/entries', headers=auth).json() == []


def test_schedule_and_renewal_race_uses_recorded_boundary(postgres_api):
    client, auth = postgres_api, _register(postgres_api)
    sub, old, new = prepare(client, auth)
    results = _simultaneous([
        lambda: schedule(client, auth, sub, new),
        lambda: client.post('/v1/billing/clock/advance', headers=auth, json={'days': 32})])
    assert results[0].status_code == 201 and results[1].status_code == 200
    history = client.get(f"/v1/subscriptions/{sub['id']}/changes", headers=auth).json()
    invoices = client.get('/v1/invoices', headers=auth).json()
    assert len(invoices) == 2 and len(history) == 1
    assert sorted(i['total'] for i in invoices) == (
        [old['unit_amount'], new['unit_amount']] if history[0]['status'] == 'applied' else
        [old['unit_amount'], old['unit_amount']])

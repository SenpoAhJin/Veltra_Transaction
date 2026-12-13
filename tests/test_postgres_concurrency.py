"""PostgreSQL concurrency checks for payment idempotency and ledger invariants.

Run against an isolated, migrated PostgreSQL database with the restricted API
role configured, for example by setting VELTRA_RLS_TEST_URL.
"""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.app import User, app, get_db, set_db_context
from sqlalchemy import select
from sqlalchemy import event as sql_event


pytestmark = [pytest.mark.postgres, pytest.mark.integration, pytest.mark.financial]


@pytest.fixture
def postgres_api():
    url = os.getenv("VELTRA_RLS_TEST_URL")
    if not url:
        pytest.skip("Set VELTRA_RLS_TEST_URL to an isolated migrated PostgreSQL database")

    engine = create_engine(url, pool_size=6, max_overflow=0, pool_pre_ping=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def _register(client: TestClient) -> dict[str, str]:
    result = client.post("/v1/auth/register", json={
        "merchant_name": "Concurrent Sandbox Merchant",
        "email": f"concurrency-{uuid4().hex}@example.test",
        "password": "concurrency-password-123",
    })
    assert result.status_code == 201, result.text
    return {"Authorization": "Bearer " + result.json()["access_token"]}


def _simultaneous(two_calls):
    barrier = Barrier(2)

    def invoke(call):
        barrier.wait(timeout=10)
        return call()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(invoke, call) for call in two_calls]
        return [future.result(timeout=30) for future in futures]


def _reviewer(client):
    auth = _register(client)
    merchant = client.get('/v1/me', headers=auth).json()['merchant_id']
    dependency = app.dependency_overrides[get_db]()
    db = next(dependency)
    try:
        set_db_context(db, merchant_id=merchant)
        db.scalar(select(User).where(User.merchant_id == merchant)).role = 'platform_reviewer'
        db.commit()
    finally:
        dependency.close()
    return auth


def _submit_identity(client, auth):
    response = client.post('/v1/identity/submit', headers=auth, json={
        'business_label': 'syn_business_race', 'individual_reference': 'syn_person_race',
        'ownership_reference': 'syn_owner_race'})
    assert response.status_code == 200, response.text
    return client.get('/v1/me', headers=auth).json()['merchant_id']


def test_postgres_identity_assignment_and_conflicting_decisions(postgres_api):
    client = postgres_api
    auth = _register(client)
    merchant = _submit_identity(client, auth)
    reviewers = [_reviewer(client), _reviewer(client)]
    path = f'/v1/admin/identity/{merchant}/review'
    results = _simultaneous([
        lambda: client.post(path, headers=reviewers[0], json={'action': 'assign', 'reason': 'First reviewer assignment'}),
        lambda: client.post(path, headers=reviewers[1], json={'action': 'assign', 'reason': 'Second reviewer assignment'})])
    assert sorted(r.status_code for r in results) == [200, 409]
    assigned = reviewers[next(i for i, r in enumerate(results) if r.status_code == 200)]
    decisions = _simultaneous([
        lambda: client.post(path, headers=assigned, json={'action': 'approve', 'reason': 'Synthetic approval race'}),
        lambda: client.post(path, headers=assigned, json={'action': 'reject', 'reason': 'Synthetic rejection race'})])
    assert sorted(r.status_code for r in decisions) == [200, 409]
    state = client.get('/v1/identity', headers=auth).json()['state']
    assert state in {'VERIFIED', 'REJECTED'}
    history = client.get('/v1/identity/history', headers=auth).json()
    assert len(history) == 3 and history[-1]['state'] == state


def test_postgres_identity_restriction_race_preserves_ledger(postgres_api):
    client = postgres_api
    auth, reviewer = _register(client), _reviewer(client)
    merchant = _submit_identity(client, auth)
    path = f'/v1/admin/identity/{merchant}/review'
    for action in ('assign', 'approve'):
        response = client.post(path, headers=reviewer, json={'action': action, 'reason': 'Synthetic review before race'})
        assert response.status_code == 200, response.text
    payment = client.post('/v1/payment_intents', headers={**auth, 'Idempotency-Key': 'restriction-race'},
                          json={'amount': 1200}).json()
    capture, restriction = _simultaneous([
        lambda: client.post(f"/v1/payment_intents/{payment['id']}/confirm", headers=auth,
                            json={'payment_token': 'tok_success'}),
        lambda: client.post(path, headers=reviewer, json={'action': 'restrict', 'reason': 'Synthetic account restriction'})])
    assert restriction.status_code == 200, restriction.text
    assert capture.status_code in {200, 403}, capture.text
    entries = client.get('/v1/ledger/entries', headers=auth).json()
    assert len(entries) == (2 if capture.status_code == 200 else 0)
    assert sum(e['amount'] for e in entries if e['side'] == 'debit') == sum(e['amount'] for e in entries if e['side'] == 'credit')
    assert client.get('/v1/identity', headers=auth).json()['state'] == 'RESTRICTED'


def test_postgres_duplicate_create_and_capture_are_serialized(postgres_api):
    client = postgres_api
    auth = _register(client)
    create_headers = {**auth, "Idempotency-Key": f"create-{uuid4().hex}"}
    body = {"amount": 12345, "description": "Concurrent idempotency check"}

    dependency = app.dependency_overrides[get_db]()
    db = next(dependency)
    engine = db.get_bind()
    dependency.close()
    inserts = Barrier(2)

    def force_duplicate_insert(connection, cursor, statement, parameters, context, executemany):
        # Both transactions must reach the insert: a merely simultaneous HTTP
        # start can otherwise pass without ever exercising rollback recovery.
        if statement.startswith('INSERT INTO idempotency_records'):
            inserts.wait(timeout=10)

    sql_event.listen(engine, 'before_cursor_execute', force_duplicate_insert)
    try:
        created = _simultaneous([
            lambda: client.post("/v1/payment_intents", headers=create_headers, json=body),
            lambda: client.post("/v1/payment_intents", headers=create_headers, json=body),
        ])
    finally:
        sql_event.remove(engine, 'before_cursor_execute', force_duplicate_insert)
    assert [response.status_code for response in created] == [201, 201]
    payment_ids = {response.json()["id"] for response in created}
    assert len(payment_ids) == 1
    payment_id = payment_ids.pop()

    confirmed = _simultaneous([
        lambda: client.post(f"/v1/payment_intents/{payment_id}/confirm", headers=auth,
                            json={"payment_token": "tok_success"}),
        lambda: client.post(f"/v1/payment_intents/{payment_id}/confirm", headers=auth,
                            json={"payment_token": "tok_success"}),
    ])
    assert [response.status_code for response in confirmed] == [200, 200]
    assert all(response.json()["status"] == "succeeded" for response in confirmed)

    entries = client.get("/v1/ledger/entries", headers=auth).json()
    assert len(entries) == 2
    assert sum(entry["amount"] for entry in entries if entry["side"] == "debit") == 12345
    assert sum(entry["amount"] for entry in entries if entry["side"] == "credit") == 12345


def test_postgres_concurrent_partial_refunds_cannot_exceed_capture(postgres_api):
    client = postgres_api
    auth = _register(client)
    created = client.post("/v1/payment_intents",
                          headers={**auth, "Idempotency-Key": f"refund-payment-{uuid4().hex}"},
                          json={"amount": 10000})
    assert created.status_code == 201, created.text
    payment_id = created.json()["id"]
    confirmed = client.post(f"/v1/payment_intents/{payment_id}/confirm", headers=auth,
                            json={"payment_token": "tok_success"})
    assert confirmed.status_code == 200 and confirmed.json()["status"] == "succeeded"

    refunds = _simultaneous([
        lambda: client.post(f"/v1/payment_intents/{payment_id}/refunds",
                            headers={**auth, "Idempotency-Key": f"refund-a-{uuid4().hex}"},
                            json={"amount": 6000}),
        lambda: client.post(f"/v1/payment_intents/{payment_id}/refunds",
                            headers={**auth, "Idempotency-Key": f"refund-b-{uuid4().hex}"},
                            json={"amount": 6000}),
    ])
    assert sorted(response.status_code for response in refunds) == [201, 422]

    entries = client.get("/v1/ledger/entries", headers=auth).json()
    debits = sum(entry["amount"] for entry in entries if entry["side"] == "debit")
    credits = sum(entry["amount"] for entry in entries if entry["side"] == "credit")
    assert len(entries) == 4
    assert debits == credits == 16000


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

from backend.app import app, get_db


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


def test_postgres_duplicate_create_and_capture_are_serialized(postgres_api):
    client = postgres_api
    auth = _register(client)
    create_headers = {**auth, "Idempotency-Key": f"create-{uuid4().hex}"}
    body = {"amount": 12345, "description": "Concurrent idempotency check"}

    created = _simultaneous([
        lambda: client.post("/v1/payment_intents", headers=create_headers, json=body),
        lambda: client.post("/v1/payment_intents", headers=create_headers, json=body),
    ])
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


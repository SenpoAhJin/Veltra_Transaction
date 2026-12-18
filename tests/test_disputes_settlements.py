from uuid import uuid4

from backend.app import app, get_db


def succeeded_payment(client, auth, amount=2500):
    created = client.post("/v1/payment_intents", headers={
        **auth, "Idempotency-Key": uuid4().hex,
    }, json={"amount": amount, "currency": "PHP", "description": "Synthetic settlement activity"})
    assert created.status_code == 201, created.text
    confirmed = client.post(f"/v1/payment_intents/{created.json()['id']}/confirm",
                            headers=auth, json={"payment_token": "tok_success"})
    assert confirmed.status_code == 200 and confirmed.json()["status"] == "succeeded", confirmed.text
    return confirmed.json()


def test_dispute_evidence_is_merchant_scoped_and_resolved_with_audit(client, auth):
    payment = succeeded_payment(client, auth)
    refund = client.post(f"/v1/payment_intents/{payment['id']}/refunds",
                         headers={**auth, "Idempotency-Key": "dispute-refund"}, json={"amount": 500})
    assert refund.status_code == 201, refund.text
    body = {
        "payment_intent_id": payment["id"], "processor_reference": "sandbox-case-1001",
        "amount": 2000, "reason": "Customer says the purchase was not recognized",
    }
    opened = client.post("/v1/disputes", headers=auth, json=body)
    assert opened.status_code == 201, opened.text
    dispute = opened.json()
    assert dispute["status"] == "needs_response" and dispute["amount"] == 2000
    assert client.post("/v1/disputes", headers=auth, json=body).json()["id"] == dispute["id"]
    too_large = client.post("/v1/disputes", headers=auth,
                            json={**body, "processor_reference": "sandbox-case-too-large", "amount": 2100})
    assert too_large.status_code == 422
    no_evidence = client.post(f"/v1/disputes/{dispute['id']}/resolve", headers=auth,
                              json={"outcome": "won"})
    assert no_evidence.status_code == 409

    evidence = client.post(f"/v1/disputes/{dispute['id']}/evidence", headers=auth,
                           json={"evidence_type": "receipt", "description": "Synthetic receipt for the order"})
    assert evidence.status_code == 201, evidence.text
    resolved = client.post(f"/v1/disputes/{dispute['id']}/resolve", headers=auth,
                           json={"outcome": "won"})
    assert resolved.status_code == 200 and resolved.json()["status"] == "won"
    assert len(resolved.json()["evidence"]) == 1
    assert client.post(f"/v1/disputes/{dispute['id']}/resolve", headers=auth,
                       json={"outcome": "won"}).json()["status"] == "won"
    assert client.post(f"/v1/disputes/{dispute['id']}/evidence", headers=auth,
                       json={"evidence_type": "note", "description": "Late evidence"}).status_code == 409

    second = client.post("/v1/auth/register", json={
        "merchant_name": "Other sandbox merchant", "email": "dispute-other@example.test",
        "password": "different-synthetic-password-1",
    })
    other = {"Authorization": "Bearer " + second.json()["access_token"]}
    assert client.get(f"/v1/disputes/{dispute['id']}", headers=other).status_code == 404
    assert client.get("/v1/disputes", headers=other).json() == []

    # Evidence is append-only; decision and evidence events remain in the outbox.
    db = next(app.dependency_overrides[get_db]())
    try:
        from sqlalchemy import select
        from backend.app import OutboxEvent
        types = {row.event_type for row in db.scalars(select(OutboxEvent)).all()}
        assert {"dispute.opened", "dispute.evidence_added", "dispute.resolved"} <= types
    finally:
        db.close()


def test_settlement_import_classifies_rows_and_replays_source_safely(client, auth):
    payment = succeeded_payment(client, auth, 2500)
    payment_two = succeeded_payment(client, auth, 5000)
    refund = client.post(f"/v1/payment_intents/{payment['id']}/refunds",
                         headers={**auth, "Idempotency-Key": "settlement-refund"}, json={"amount": 500})
    assert refund.status_code == 201
    missing_id = str(uuid4())
    body = {
        "source_id": "synthetic-provider-file-0001",
        "rows": [
            {"external_id": "settle-1", "payment_intent_id": payment["id"], "amount": 2000, "currency": "PHP"},
            {"external_id": "settle-missing", "payment_intent_id": missing_id, "amount": 1000, "currency": "PHP"},
            {"external_id": "settle-duplicate", "payment_intent_id": payment["id"], "amount": 2000, "currency": "PHP"},
            {"external_id": "settle-mismatch", "payment_intent_id": payment_two["id"], "amount": 4900, "currency": "PHP"},
        ],
    }
    imported = client.post("/v1/settlements/import", headers=auth, json=body)
    assert imported.status_code == 201, imported.text
    batch = imported.json()
    assert (batch["matched_count"], batch["missing_count"], batch["duplicate_count"], batch["mismatch_count"]) == (1, 1, 1, 1)
    assert [row["status"] for row in batch["rows"]] == ["matched", "missing", "duplicate", "mismatch"]
    assert batch["rows"][0]["expected_amount"] == 2000
    replay = client.post("/v1/settlements/import", headers=auth, json=body)
    assert replay.status_code == 201 and replay.json()["id"] == batch["id"]
    changed = {**body, "rows": [{**body["rows"][0], "amount": 1999}]}
    assert client.post("/v1/settlements/import", headers=auth, json=changed).status_code == 409
    assert client.get(f"/v1/settlements/{batch['id']}", headers=auth).json()["row_count"] == 4


def test_initial_dispute_evidence_is_atomic_and_retry_survives_refund(client, auth):
    payment = succeeded_payment(client, auth)
    body = {"payment_intent_id": payment["id"], "processor_reference": "syn_atomic",
            "amount": 2500, "reason": "Synthetic dispute",
            "evidence": [{"evidence_type": "receipt", "description": "Synthetic receipt"}]}
    invalid = {**body, "evidence": [{"evidence_type": " ", "description": "   "}]}
    assert client.post("/v1/disputes", headers=auth, json=invalid).status_code == 422
    assert client.get("/v1/disputes", headers=auth).json() == []
    opened = client.post("/v1/disputes", headers=auth, json=body)
    assert opened.status_code == 201, opened.text
    case = opened.json()
    assert len(case["evidence"]) == 1
    refund = client.post(f"/v1/payment_intents/{payment['id']}/refunds",
                         headers={**auth, "Idempotency-Key": "atomic-refund"}, json={"amount": 500})
    assert refund.status_code == 201
    replay = client.post("/v1/disputes", headers=auth, json=body)
    assert replay.status_code == 201 and replay.json()["id"] == case["id"]
    assert len(replay.json()["evidence"]) == 1
    changed = {**body, "evidence": [{"evidence_type": "receipt", "description": "Changed synthetic receipt"}]}
    assert client.post("/v1/disputes", headers=auth, json=changed).status_code == 409
    assert len(client.get("/v1/disputes", headers=auth).json()) == 1

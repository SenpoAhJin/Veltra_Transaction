from uuid import uuid4


def make_payment(client, auth, amount):
    created = client.post("/v1/payment_intents", headers={
        **auth, "Idempotency-Key": uuid4().hex,
    }, json={"amount": amount, "currency": "PHP", "description": "Synthetic risk case"})
    assert created.status_code == 201, created.text
    return created.json()


def rule(client, auth, *, key, name, rule_type, threshold, points, window=0):
    result = client.post("/v1/risk/rules", headers=auth, json={
        "rule_key": key, "name": name, "rule_type": rule_type,
        "threshold": threshold, "points": points, "window_minutes": window,
    })
    assert result.status_code == 201, result.text
    return result.json()


def test_versioned_rules_snapshot_reason_codes_and_human_review(client, auth):
    payment = make_payment(client, auth, 50000)
    first_version = rule(client, auth, key="high_amount", name="Old threshold",
                         rule_type="amount_threshold", threshold=1, points=50)
    second_version = rule(client, auth, key="high_amount", name="Current threshold",
                          rule_type="amount_threshold", threshold=10000, points=60)
    assert (first_version["version"], second_version["version"]) == (1, 2)

    velocity = rule(client, auth, key="rapid_attempts", name="Recent attempts",
                    rule_type="payment_velocity", threshold=2, points=40, window=30)
    payment_two = make_payment(client, auth, 50000)
    assessment = client.post("/v1/risk/assessments", headers=auth,
                             json={"payment_intent_id": payment_two["id"]})
    assert assessment.status_code == 201, assessment.text
    result = assessment.json()
    assert result["score"] == 100 and result["decision"] == "block"
    assert {reason["rule_key"] for reason in result["reasons"]} == {"high_amount", "rapid_attempts"}
    assert {reason["version"] for reason in result["reasons"] if reason["rule_key"] == "high_amount"} == {2}
    assert result["review"]["status"] == "pending"
    replay = client.post("/v1/risk/assessments", headers=auth,
                         json={"payment_intent_id": payment_two["id"]})
    assert replay.json()["id"] == result["id"]
    queue = client.get("/v1/risk/reviews", headers=auth)
    assert queue.status_code == 200 and len(queue.json()) == 1
    review_id = queue.json()[0]["id"]
    decided = client.post(f"/v1/risk/reviews/{review_id}/decision", headers=auth,
                          json={"outcome": "approved", "note": "Synthetic order reviewed and approved"})
    assert decided.status_code == 200 and decided.json()["status"] == "approved"
    assert decided.json()["reviewed_by"]
    assert client.post(f"/v1/risk/reviews/{review_id}/decision", headers=auth,
                       json={"outcome": "approved", "note": "Synthetic order reviewed and approved"}).json()["status"] == "approved"
    assert client.get("/v1/risk/reviews?status=pending", headers=auth).json() == []
    assert velocity["version"] == 1


def test_risk_rules_and_review_queue_are_tenant_scoped(client, auth):
    payment = make_payment(client, auth, 20000)
    rule(client, auth, key="review", name="Manual review threshold",
         rule_type="amount_threshold", threshold=10000, points=50)
    assessment = client.post("/v1/risk/assessments", headers=auth,
                             json={"payment_intent_id": payment["id"]}).json()
    second = client.post("/v1/auth/register", json={
        "merchant_name": "Another risk tenant", "email": "risk-other@example.test",
        "password": "other-synthetic-password-123",
    })
    other = {"Authorization": "Bearer " + second.json()["access_token"]}
    assert client.get("/v1/risk/rules", headers=other).json() == []
    assert client.get("/v1/risk/reviews", headers=other).json() == []
    assert client.get("/v1/risk/assessments", headers=other).json() == []
    assert client.post(f"/v1/risk/reviews/{assessment['review']['id']}/decision", headers=other,
                       json={"outcome": "rejected", "note": "Unauthorized tenant decision"}).status_code == 404


def test_risk_rule_configuration_is_validated(client, auth):
    missing_window = client.post("/v1/risk/rules", headers=auth, json={
        "rule_key": "bad_velocity", "name": "Invalid velocity", "rule_type": "payment_velocity",
        "threshold": 2, "points": 30, "window_minutes": 0,
    })
    assert missing_window.status_code == 422
    unknown = client.post("/v1/risk/rules", headers=auth, json={
        "rule_key": "unknown", "name": "Unknown", "rule_type": "ml_guess",
        "threshold": 2, "points": 30,
    })
    assert unknown.status_code == 422

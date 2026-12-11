from uuid import uuid4


def paid_payment(client, auth, amount, customer_id):
    created = client.post("/v1/payment_intents", headers={
        **auth, "Idempotency-Key": uuid4().hex,
    }, json={"amount": amount, "currency": "PHP", "customer_id": customer_id,
             "description": "Synthetic insight input"})
    assert created.status_code == 201, created.text
    confirmed = client.post(f"/v1/payment_intents/{created.json()['id']}/confirm",
                            headers=auth, json={"payment_token": "tok_success"})
    assert confirmed.status_code == 200
    return confirmed.json()


def test_graph_edges_are_built_idempotently_and_include_payment_evidence(client, auth):
    customer = client.post("/v1/customers", headers=auth,
                           json={"email": "graph@example.test", "name": "Graph Buyer"}).json()
    payment = paid_payment(client, auth, 2500, customer["id"])
    build = client.post("/v1/graph/build", headers=auth,
                        json={"customer_id": customer["id"]})
    assert build.status_code == 200 and build.json()["created_count"] == 1
    assert build.json()["evidence_basis"] == "merchant payment_intents.customer_id"
    replay = client.post("/v1/graph/build", headers=auth,
                         json={"customer_id": customer["id"]})
    assert replay.json()["created_count"] == 0 and replay.json()["relationship_count"] == 1
    relationships = client.get("/v1/graph/relationships", headers=auth,
                               params={"customer_id": customer["id"]})
    assert relationships.status_code == 200 and len(relationships.json()) == 1
    edge = relationships.json()[0]
    assert edge["source"] == {"type": "customer", "id": customer["id"]}
    assert edge["relation"] == "payment_intent_for"
    assert edge["target"] == {"type": "payment_intent", "id": payment["id"]}
    assert edge["evidence"]["reference"] == f"payment_intent:{payment['id']}"


def test_financial_insight_is_deterministic_evidenced_and_reports_uncertainty(client, auth):
    customer = client.post("/v1/customers", headers=auth,
                           json={"email": "forecast@example.test", "name": "Forecast Buyer"}).json()
    one = paid_payment(client, auth, 2000, customer["id"])
    two = paid_payment(client, auth, 3000, customer["id"])
    refund = client.post(f"/v1/payment_intents/{one['id']}/refunds",
                         headers={**auth, "Idempotency-Key": "forecast-refund"}, json={"amount": 500})
    assert refund.status_code == 201
    forecast = client.post("/v1/insights/forecast", headers=auth,
                           json={"horizon_days": 30})
    assert forecast.status_code == 201, forecast.text
    result = forecast.json()
    assert result["observed_payment_count"] == 2
    assert result["observed_net_amount"] == result["forecast_amount"] == 4500
    assert result["range"] == {"lower": 2250, "upper": 6750}
    assert "not a calibrated confidence interval" in result["uncertainty"]
    assert set(result["evidence"]["payment_ids"]) == {one["id"], two["id"]}
    assert result["evidence"]["refund_amounts_by_payment"][one["id"]] == 500
    second = client.post("/v1/auth/register", json={
        "merchant_name": "No history merchant", "email": "no-history@example.test",
        "password": "synthetic-no-history-password-123",
    })
    empty = client.post("/v1/insights/forecast",
                        headers={"Authorization": "Bearer " + second.json()["access_token"]},
                        json={"horizon_days": 7})
    assert empty.status_code == 201 and empty.json()["forecast_amount"] == 0
    assert "not meaningful" in empty.json()["uncertainty"]
    assert client.post("/v1/insights/forecast", headers=auth,
                       json={"horizon_days": 12}).status_code == 422


def test_graph_and_insights_are_tenant_scoped(client, auth):
    customer = client.post("/v1/customers", headers=auth,
                           json={"email": "tenant-graph@example.test", "name": "Tenant Graph"}).json()
    paid_payment(client, auth, 1000, customer["id"])
    client.post("/v1/graph/build", headers=auth, json={})
    second = client.post("/v1/auth/register", json={
        "merchant_name": "Graph Other Tenant", "email": "graph-other@example.test",
        "password": "another-synthetic-password-123",
    })
    other = {"Authorization": "Bearer " + second.json()["access_token"]}
    assert client.get("/v1/graph/relationships", headers=other).json() == []
    assert client.get("/v1/graph/relationships", headers=other,
                      params={"customer_id": customer["id"]}).status_code == 404
    assert client.get("/v1/insights/forecasts", headers=other).json() == []

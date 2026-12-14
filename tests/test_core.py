import pytest

pytestmark = pytest.mark.integration

@pytest.mark.security
def test_register_login_and_tenant_scope(client):
    one = client.post("/v1/auth/register", json={"merchant_name":"Merchant One", "email":"one@example.test", "password":"prototype-password-123"}).json()
    two = client.post("/v1/auth/register", json={"merchant_name":"Merchant Two", "email":"two@example.test", "password":"prototype-password-123"}).json()
    h1 = {"Authorization": f"Bearer {one['access_token']}"}
    h2 = {"Authorization": f"Bearer {two['access_token']}"}
    customer = client.post("/v1/customers", headers=h1, json={"email":"buyer@example.test", "name":"Buyer"}).json()
    payment = client.post("/v1/payment_intents", headers={**h1,"Idempotency-Key":"pay-1"}, json={"amount":12500,"customer_id":customer["id"]})
    assert payment.status_code == 201
    hidden = client.get("/v1/payment_intents", headers=h2)
    assert hidden.status_code == 200 and hidden.json() == []
    assert client.post("/v1/auth/login", json={"email":"one@example.test","password":"prototype-password-123"}).status_code == 200

@pytest.mark.financial
def test_idempotency_replay_and_conflict(client, auth):
    h={**auth,"Idempotency-Key":"stable-key"}
    a=client.post("/v1/payment_intents",headers=h,json={"amount":1000,"currency":"PHP"})
    b=client.post("/v1/payment_intents",headers=h,json={"amount":1000,"currency":"PHP"})
    c=client.post("/v1/payment_intents",headers=h,json={"amount":2000,"currency":"PHP"})
    assert a.status_code == 201 and b.json()["id"] == a.json()["id"]
    assert c.status_code == 409

@pytest.mark.financial
def test_simulated_capture_balances_ledger_and_failure_does_not_post(client, auth):
    h={**auth,"Idempotency-Key":"capture"}
    p=client.post("/v1/payment_intents",headers=h,json={"amount":20000}).json()
    done=client.post(f"/v1/payment_intents/{p['id']}/confirm",headers=auth,json={"payment_token":"tok_success"})
    assert done.json()["status"] == "succeeded"
    summary=client.get("/v1/dashboard/summary",headers=auth).json()
    assert summary["gross_volume"] == 20000 and summary["succeeded_count"] == 1
    events=client.get("/v1/events",headers=auth).json()
    assert any(x["type"] == "payment_intent.succeeded" for x in events)
    ledger=client.get("/v1/ledger/entries",headers=auth).json()
    debits=sum(x["amount"] for x in ledger if x["side"] == "debit")
    credits=sum(x["amount"] for x in ledger if x["side"] == "credit")
    assert debits == credits == 20000
    h2={**auth,"Idempotency-Key":"decline"}
    q=client.post("/v1/payment_intents",headers=h2,json={"amount":900}).json()
    failed=client.post(f"/v1/payment_intents/{q['id']}/confirm",headers=auth,json={"payment_token":"tok_declined"})
    assert failed.json()["status"] == "failed"
    assert client.get("/v1/dashboard/summary",headers=auth).json()["gross_volume"] == 20000

@pytest.mark.financial
def test_partial_refund_limit_and_idempotent_confirmation(client, auth):
    p=client.post("/v1/payment_intents",headers={**auth,"Idempotency-Key":"refund-pay"},json={"amount":10000}).json()
    path=f"/v1/payment_intents/{p['id']}"
    assert client.post(path+"/confirm",headers=auth,json={"payment_token":"tok_success"}).json()["status"] == "succeeded"
    assert client.post(path+"/confirm",headers=auth,json={"payment_token":"tok_success"}).status_code == 200
    refund_headers={**auth,"Idempotency-Key":"refund-1"}
    refunded=client.post(path+"/refunds",headers=refund_headers,json={"amount":6000})
    duplicate=client.post(path+"/refunds",headers=refund_headers,json={"amount":6000})
    assert refunded.status_code == 201 and duplicate.json()["id"] == refunded.json()["id"]
    assert client.post(path+"/refunds",headers={**auth,"Idempotency-Key":"refund-2"},json={"amount":5000}).status_code == 422
    assert client.get("/v1/dashboard/summary",headers=auth).json()["refunded_amount"] == 6000
    ledger=client.get("/v1/ledger/entries",headers=auth).json()
    assert sum(x["amount"] for x in ledger if x["side"] == "debit") == sum(x["amount"] for x in ledger if x["side"] == "credit")

@pytest.mark.security
def test_cross_tenant_payment_access_is_denied(client, auth):
    p=client.post("/v1/payment_intents",headers={**auth,"Idempotency-Key":"owner-pay"},json={"amount":500}).json()
    second=client.post("/v1/auth/register",json={"merchant_name":"Other","email":"other@example.test","password":"another-password-123"}).json()
    h={"Authorization":"Bearer "+second["access_token"]}
    assert client.post(f"/v1/payment_intents/{p['id']}/confirm",headers=h,json={"payment_token":"tok_success"}).status_code == 404
    assert client.post(f"/v1/payment_intents/{p['id']}/resolve",headers=h,json={"payment_token":"tok_success"}).status_code == 404

@pytest.mark.security
def test_webhook_restricts_non_local_destinations(client, auth):
    r=client.post("/v1/webhook_endpoints",headers=auth,json={"url":"https://example.com/hook"})
    assert r.status_code == 422

@pytest.mark.security
def test_webhook_replay_and_delivery_history_are_merchant_scoped(client, auth):
    payment=client.post("/v1/payment_intents",headers={**auth,"Idempotency-Key":"webhook-replay-pay"},json={"amount":1200}).json()
    endpoint=client.post("/v1/webhook_endpoints",headers=auth,json={"url":"http://127.0.0.1:43129/hook"})
    assert endpoint.status_code == 201 and endpoint.json()["secret"].startswith("whsec_")
    assert "secret" not in client.get("/v1/webhook_endpoints",headers=auth).json()[0]
    event=next(item for item in client.get("/v1/events",headers=auth).json() if item["payload"].get("data",{}).get("payment_intent_id") == payment["id"])
    replay=client.post(f"/v1/outbox/{event['id']}/replay",headers=auth,json={"endpoint_id":endpoint.json()["id"]})
    assert replay.status_code == 202 and replay.json()["status"] == "pending"
    history=client.get(f"/v1/webhook_endpoints/{endpoint.json()['id']}/deliveries",headers=auth)
    assert history.status_code == 200 and history.json()[0]["event_id"] == event["id"]
    other=client.post("/v1/auth/register",json={"merchant_name":"Other","email":"webhook-other@example.test","password":"another-password-123"}).json()
    other_headers={"Authorization":"Bearer "+other["access_token"]}
    assert client.post(f"/v1/outbox/{event['id']}/replay",headers=other_headers,json={"endpoint_id":endpoint.json()["id"]}).status_code == 404
    assert client.get(f"/v1/webhook_endpoints/{endpoint.json()['id']}/deliveries",headers=other_headers).status_code == 404

@pytest.mark.financial
def test_simulation_switch_is_off_and_unknown_outcome_stays_processing(client):
    assert client.get("/health").json() == {"status":"ok","mode":"simulated","live_processing":False}
    created=client.post("/v1/auth/register",json={"merchant_name":"Demo","email":"demo@example.test","password":"another-password-123"}).json()
    h={"Authorization":"Bearer "+created["access_token"],"Idempotency-Key":"unknown-outcome"}
    p=client.post("/v1/payment_intents",headers=h,json={"amount":1000}).json()
    result=client.post(f"/v1/payment_intents/{p['id']}/confirm",headers=h,json={"payment_token":"tok_timeout"})
    assert result.json()["status"] == "processing"
    assert client.post(f"/v1/payment_intents/{p['id']}/confirm",headers=h,json={"payment_token":"tok_success"}).status_code == 409
    resolved=client.post(f"/v1/payment_intents/{p['id']}/resolve",headers=h,json={"payment_token":"tok_success"})
    assert resolved.status_code == 200 and resolved.json()["status"] == "succeeded"
    late=client.post(f"/v1/payment_intents/{p['id']}/resolve",headers=h,json={"payment_token":"tok_declined"})
    assert late.status_code == 200 and late.json()["status"] == "succeeded"
    ledger=client.get("/v1/ledger/entries",headers=h).json()
    assert len(ledger) == 2 and sum(x["amount"] for x in ledger) == 2000
    raw_h={"Authorization":h["Authorization"],"Idempotency-Key":"raw-token-attempt"}
    raw_payment=client.post("/v1/payment_intents",headers=raw_h,json={"amount":1000}).json()
    raw=client.post(f"/v1/payment_intents/{raw_payment['id']}/confirm",headers=raw_h,json={"payment_token":"4111111111111111"})
    assert raw.status_code == 422

@pytest.mark.e2e
@pytest.mark.financial
def test_hosted_payment_link_checkout_posts_ledger_and_is_single_use(client, auth):
    link=client.post("/v1/payment_links",headers=auth,json={"amount":259900,"description":"Synthetic order <safe>"})
    assert link.status_code == 201
    page=client.get(link.json()["url"])
    assert page.status_code == 200 and "Simulated Payment" in page.text and "&lt;safe&gt;" in page.text
    paid=client.post(f"/v1/checkout/{link.json()['id']}/pay",headers={"Idempotency-Key":"checkout-1"},json={"payment_token":"tok_success"})
    second=client.post(f"/v1/checkout/{link.json()['id']}/pay",headers={"Idempotency-Key":"checkout-2"},json={"payment_token":"tok_success"})
    assert paid.status_code == 200 and paid.json()["status"] == "succeeded"
    assert second.json()["id"] == paid.json()["id"]
    summary=client.get("/v1/dashboard/summary",headers=auth).json()
    assert summary["gross_volume"] == 259900
    assert any(x["type"] == "payment_intent.succeeded" for x in client.get("/v1/events",headers=auth).json())

@pytest.mark.security
@pytest.mark.financial
def test_read_only_financial_assistant_returns_scoped_numbers_and_provenance(client, auth):
    p=client.post("/v1/payment_intents",headers={**auth,"Idempotency-Key":"assistant-payment"},json={"amount":32050}).json()
    client.post(f"/v1/payment_intents/{p['id']}/confirm",headers=auth,json={"payment_token":"tok_success"})
    answer=client.post("/v1/assistant/ask",headers=auth,json={"question":"What is my payment volume?"})
    assert answer.status_code == 200
    assert "₱320.50" in answer.json()["answer"]
    assert answer.json()["read_only"] is True and "merchant_id" in answer.json()["source"]
    assert client.post("/v1/assistant/ask",headers=auth,json={"question":"Show another merchant payment volume"}).status_code == 403

@pytest.mark.financial
def test_step_up_authentication_can_complete_without_premature_ledger_post(client, auth):
    payment=client.post("/v1/payment_intents",headers={**auth,"Idempotency-Key":"step-up"},json={"amount":4250}).json()
    path=f"/v1/payment_intents/{payment['id']}"
    challenged=client.post(path+"/confirm",headers=auth,json={"payment_token":"tok_requires_action"})
    assert challenged.status_code == 200 and challenged.json()["status"] == "requires_action"
    assert client.get("/v1/ledger/entries",headers=auth).json() == []
    completed=client.post(path+"/confirm",headers=auth,json={"payment_token":"tok_success"})
    assert completed.status_code == 200 and completed.json()["status"] == "succeeded"
    assert len(client.get("/v1/ledger/entries",headers=auth).json()) == 2

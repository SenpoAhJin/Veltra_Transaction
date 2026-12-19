from datetime import datetime, timezone

from sqlalchemy import select

from backend.app import BillingIdempotency, Invoice, LedgerEntry, LedgerTransaction, PaymentIntent
from backend.billing import add_period, aware


def setup_billing(client, auth, *, interval="one_time", amount=3500, name="Demo product"):
    customer = client.post("/v1/customers", headers=auth,
                           json={"email": "buyer@example.test", "name": "Buyer"})
    assert customer.status_code == 201, customer.text
    product = client.post("/v1/products", headers=auth,
                          json={"name": name, "description": "Synthetic subscription"})
    assert product.status_code == 201, product.text
    price = client.post("/v1/prices", headers=auth, json={
        "product_id": product.json()["id"], "unit_amount": amount,
        "currency": "PHP", "interval": interval,
    })
    assert price.status_code == 201, price.text
    return customer.json(), product.json(), price.json()


def test_invoice_snapshots_amount_is_idempotent_and_exports_safe_csv(client, auth):
    customer, _, price = setup_billing(client, auth, name="=HYPERLINK('bad')")
    body = {"customer_id": customer["id"], "lines": [{"price_id": price["id"], "quantity": 2}]}
    headers = {**auth, "Idempotency-Key": "invoice-create-1"}
    created = client.post("/v1/invoices", headers=headers, json=body)
    assert created.status_code == 201, created.text
    invoice = created.json()
    assert invoice["total"] == 7000
    assert invoice["lines"][0]["description"] == "=HYPERLINK('bad')"
    replay = client.post("/v1/invoices", headers=headers, json=body)
    assert replay.status_code == 201
    assert replay.json()["id"] == invoice["id"]
    mismatch = client.post("/v1/invoices", headers=headers,
                           json={"customer_id": customer["id"], "lines": [{"price_id": price["id"], "quantity": 3}]})
    assert mismatch.status_code == 409

    csv_response = client.get(f"/v1/invoices/{invoice['id']}/download", headers=auth)
    assert csv_response.status_code == 200
    assert "text/csv" in csv_response.headers["content-type"]
    assert "'=HYPERLINK('bad')" in csv_response.text


def test_invoice_decline_then_success_creates_balanced_charge_once(client, auth):
    from backend.app import app, get_db

    customer, _, price = setup_billing(client, auth)
    created = client.post("/v1/invoices", headers={**auth, "Idempotency-Key": "invoice-create-2"},
                          json={"customer_id": customer["id"], "lines": [{"price_id": price["id"], "quantity": 1}]})
    assert created.status_code == 201
    invoice_id = created.json()["id"]
    failed = client.post(f"/v1/invoices/{invoice_id}/pay", headers={**auth, "Idempotency-Key": "pay-decline"},
                         json={"payment_token": "tok_declined"})
    assert failed.status_code == 200, failed.text
    assert failed.json()["status"] == "open" and failed.json()["attempt_count"] == 1
    succeeded = client.post(f"/v1/invoices/{invoice_id}/pay", headers={**auth, "Idempotency-Key": "pay-success"},
                            json={"payment_token": "tok_success"})
    assert succeeded.status_code == 200, succeeded.text
    assert succeeded.json()["status"] == "paid" and succeeded.json()["attempt_count"] == 2
    repeated = client.post(f"/v1/invoices/{invoice_id}/pay", headers={**auth, "Idempotency-Key": "pay-success-replay"},
                           json={"payment_token": "tok_success"})
    assert repeated.status_code == 200 and repeated.json()["payment_intent_id"] == succeeded.json()["payment_intent_id"]

    # Assert persisted ledger rows balance and there is only one successful charge.
    override = app.dependency_overrides[get_db]
    generator = override()
    db = next(generator)
    try:
        invoice = db.get(Invoice, invoice_id)
        transaction = db.scalar(select(LedgerTransaction).where(
            LedgerTransaction.reference_id == invoice.payment_intent_id,
            LedgerTransaction.kind == "charge",
        ))
        entries = db.scalars(select(LedgerEntry).where(LedgerEntry.transaction_id == transaction.id)).all()
        assert len(entries) == 2
        assert sum(row.amount if row.side == "debit" else -row.amount for row in entries) == 0
        assert len(db.scalars(select(PaymentIntent).where(PaymentIntent.id == invoice.payment_intent_id)).all()) == 1
        assert len(db.scalars(select(BillingIdempotency).where(BillingIdempotency.key.like("invoice-attempt:%"))).all()) == 2
    finally:
        try:
            next(generator)
        except StopIteration:
            pass


def test_subscription_retry_and_renewal_follow_merchant_sandbox_clock(client, auth):
    customer, _, price = setup_billing(client, auth, interval="monthly", amount=19900)
    headers = {**auth, "Idempotency-Key": "sub-create-1"}
    body = {"customer_id": customer["id"], "price_id": price["id"], "payment_token": "tok_declined"}
    created = client.post("/v1/subscriptions", headers=headers, json=body)
    assert created.status_code == 201, created.text
    sub = created.json()
    assert sub["status"] == "past_due"
    retry_date = datetime.fromisoformat(sub["next_payment_attempt_at"].replace("Z", "+00:00"))
    clock = client.get("/v1/billing/clock", headers=auth).json()
    now = datetime.fromisoformat(clock["current_time"].replace("Z", "+00:00"))
    days = max(1, (retry_date.date() - now.date()).days)
    # Move one extra day to cover the deterministic daily retry schedule.
    advanced = client.post("/v1/billing/clock/advance", headers=auth, json={"days": days + 1})
    assert advanced.status_code == 200, advanced.text
    assert advanced.json()["subscription_invoices_processed"] >= 1
    current = client.get("/v1/subscriptions", headers=auth).json()[0]
    assert current["status"] == "past_due"

    changed = client.post(f"/v1/subscriptions/{sub['id']}/scenario", headers=auth,
                          json={"payment_token": "tok_success"})
    assert changed.status_code == 200
    # First retry was declined. The second attempt is due two days after that.
    advanced = client.post("/v1/billing/clock/advance", headers=auth, json={"days": 3})
    assert advanced.status_code == 200 and advanced.json()["subscription_invoices_processed"] >= 1
    assert client.get("/v1/subscriptions", headers=auth).json()[0]["status"] == "active"

    current = client.get("/v1/subscriptions", headers=auth).json()[0]
    end = datetime.fromisoformat(current["current_period_end"].replace("Z", "+00:00"))
    clock = client.get("/v1/billing/clock", headers=auth).json()
    now = datetime.fromisoformat(clock["current_time"].replace("Z", "+00:00"))
    days = (end.date() - now.date()).days
    advanced = client.post("/v1/billing/clock/advance", headers=auth, json={"days": max(1, days)})
    assert advanced.status_code == 200
    assert advanced.json()["subscription_invoices_processed"] == 1
    assert client.get("/v1/subscriptions", headers=auth).json()[0]["status"] == "active"


def test_period_arithmetic_clamps_month_end_and_leap_year():
    assert add_period(datetime(2026, 1, 31, 12, tzinfo=timezone.utc), "monthly") == datetime(2026, 2, 28, 12, tzinfo=timezone.utc)
    assert add_period(datetime(2024, 2, 29, 12, tzinfo=timezone.utc), "yearly") == datetime(2025, 2, 28, 12, tzinfo=timezone.utc)


def test_past_due_subscription_cancels_before_retry_at_period_end(client, auth):
    customer, _, price = setup_billing(client, auth, interval="monthly")
    created = client.post("/v1/subscriptions", headers={**auth, "Idempotency-Key": "overdue-cancel"},
                          json={"customer_id": customer["id"], "price_id": price["id"],
                                "payment_token": "tok_declined"})
    assert created.status_code == 201, created.text
    sub = created.json()
    assert sub["status"] == "past_due"
    assert client.post(f"/v1/subscriptions/{sub['id']}/cancel", headers=auth,
                       json={"at_period_end": True}).status_code == 200
    before = client.get("/v1/invoices", headers=auth).json()
    assert client.post(f"/v1/subscriptions/{sub['id']}/scenario", headers=auth,
                       json={"payment_token": "tok_success"}).status_code == 200
    advanced = client.post("/v1/billing/clock/advance", headers=auth, json={"days": 32})
    assert advanced.status_code == 200, advanced.text
    current = client.get("/v1/subscriptions", headers=auth).json()[0]
    assert current["status"] == "canceled"
    assert current["next_payment_attempt_at"] is None
    assert aware(datetime.fromisoformat(current["canceled_at"])) == aware(datetime.fromisoformat(sub["current_period_end"]))
    after = client.get("/v1/invoices", headers=auth).json()
    assert [(i["id"], i["attempt_count"], i["status"]) for i in after] == [
        (i["id"], i["attempt_count"], i["status"]) for i in before]
    assert advanced.json()["subscription_invoices_processed"] == 0
    replay = client.post("/v1/billing/clock/advance", headers=auth, json={"days": 1})
    assert replay.status_code == 200 and replay.json()["subscription_invoices_processed"] == 0
    assert client.get("/v1/ledger/entries", headers=auth).json() == []


def test_subscription_period_end_cancellation_and_billing_console(client, auth):
    assert "/billing" in client.get("/").text
    assert '/assets/operations.js' in client.get('/billing').text
    assert 'Create Billing Customer' in client.get('/assets/operations.js').text
    customer, _, price = setup_billing(client, auth, interval="monthly", amount=9900)
    created = client.post("/v1/subscriptions", headers={**auth, "Idempotency-Key": "cancel-sub-1"},
                          json={"customer_id": customer["id"], "price_id": price["id"], "payment_token": "tok_success"})
    assert created.status_code == 201, created.text
    sub = created.json()
    canceled = client.post(f"/v1/subscriptions/{sub['id']}/cancel", headers=auth,
                           json={"at_period_end": True})
    assert canceled.status_code == 200 and canceled.json()["cancel_at_period_end"] is True
    end = datetime.fromisoformat(sub["current_period_end"].replace("Z", "+00:00"))
    clock = client.get("/v1/billing/clock", headers=auth).json()
    now = datetime.fromisoformat(clock["current_time"].replace("Z", "+00:00"))
    days = max(1, (end.date() - now.date()).days)
    advanced = client.post("/v1/billing/clock/advance", headers=auth, json={"days": days})
    assert advanced.status_code == 200
    current = client.get("/v1/subscriptions", headers=auth).json()[0]
    assert current["status"] == "canceled"

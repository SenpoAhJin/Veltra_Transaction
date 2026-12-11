import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker

from backend.app import (Customer, LedgerEntry, PaymentIntent, app, get_db,
                         set_db_context, utcnow)
from backend.webhook_worker import WorkerSessionLocal, process_once

pytestmark = [pytest.mark.postgres, pytest.mark.security, pytest.mark.integration]


@pytest.fixture
def restricted_postgres():
    url = os.getenv("VELTRA_RLS_TEST_URL")
    if not url:
        pytest.skip("Set VELTRA_RLS_TEST_URL to a migrated PostgreSQL test database with scripts/postgres_roles.sql applied")
    engine = create_engine(url, pool_size=1, max_overflow=0, pool_pre_ping=True)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def override_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    try:
        yield factory
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_postgresql_rls_restricted_role_context_and_pool_reuse(restricted_postgres):
    factory = restricted_postgres
    email_one = f"rls-one-{uuid4().hex}@example.test"
    email_two = f"rls-two-{uuid4().hex}@example.test"
    with TestClient(app) as client:
        first = client.post("/v1/auth/register", json={
            "merchant_name": "RLS Tenant One",
            "email": email_one,
            "password": "postgres-rls-password-1",
        })
        second = client.post("/v1/auth/register", json={
            "merchant_name": "RLS Tenant Two",
            "email": email_two,
            "password": "postgres-rls-password-2",
        })
        assert first.status_code == second.status_code == 201, (first.text, second.text)
        one = {"Authorization": "Bearer " + first.json()["access_token"]}
        two = {"Authorization": "Bearer " + second.json()["access_token"]}
        customer_one = client.post("/v1/customers", headers=one,
                                   json={"email": "one@example.test", "name": "Tenant One"})
        customer_two = client.post("/v1/customers", headers=two,
                                   json={"email": "two@example.test", "name": "Tenant Two"})
        assert customer_one.status_code == customer_two.status_code == 201
        product = client.post("/v1/products", headers=one,
                              json={"name": "RLS test product", "description": "synthetic"})
        assert product.status_code == 201, product.text
        price = client.post("/v1/prices", headers=one,
                            json={"product_id": product.json()["id"], "unit_amount": 1234,
                                  "currency": "PHP", "interval": "one_time"})
        assert price.status_code == 201, price.text
        invoice = client.post("/v1/invoices", headers={**one, "Idempotency-Key": uuid4().hex},
                              json={"customer_id": customer_one.json()["id"],
                                    "lines": [{"price_id": price.json()["id"], "quantity": 1}]})
        assert invoice.status_code == 201, invoice.text
        assert client.get("/v1/invoices", headers=two).json() == []
        payment = client.post("/v1/payment_intents", headers={**one, "Idempotency-Key": uuid4().hex},
                              json={"amount": 3450, "customer_id": customer_one.json()["id"]})
        assert payment.status_code == 201, payment.text
        assert [item["id"] for item in client.get("/v1/customers", headers=one).json()] == [customer_one.json()["id"]]
        assert [item["id"] for item in client.get("/v1/customers", headers=two).json()] == [customer_two.json()["id"]]
        assert client.post(f"/v1/payment_intents/{payment.json()['id']}/confirm", headers=two,
                           json={"payment_token": "tok_success"}).status_code == 404
        link = client.post("/v1/payment_links", headers=one,
                           json={"amount": 1500, "description": "RLS public checkout"})
        assert link.status_code == 201, link.text
        checkout_page = client.get(link.json()["url"])
        assert checkout_page.status_code == 200 and "SIMULATED" in checkout_page.text
        checkout = client.post(f"/v1/checkout/{link.json()['id']}/pay",
                               headers={"Idempotency-Key": uuid4().hex},
                               json={"payment_token": "tok_success"})
        assert checkout.status_code == 200 and checkout.json()["status"] == "succeeded", checkout.text

        merchant_a = first.json()["merchant_id"]
        merchant_b = second.json()["merchant_id"]
        with factory() as db:
            role = db.execute(text("""
                SELECT current_user, rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls
                FROM pg_roles WHERE rolname=current_user
            """)).one()
            assert role[1:] == (False, False, False, False, False)
            assert db.execute(text("SELECT pg_has_role(current_user, 'veltra_runtime', 'MEMBER')")).scalar_one()
            protected = db.execute(text("""
                SELECT c.relname FROM pg_class c
                JOIN pg_namespace n ON n.oid=c.relnamespace
                WHERE n.nspname='public' AND c.relkind='r'
                  AND c.relname IN ('merchants','users','sessions','customers','payment_intents',
                    'payment_links','idempotency_records','ledger_transactions','ledger_entries',
                    'refunds','outbox_events','webhook_endpoints','webhook_deliveries','webhook_delivery_jobs',
                    'products','prices','subscriptions','invoices','invoice_line_items',
                    'billing_idempotency','sandbox_clocks')
                  AND c.relrowsecurity AND c.relforcerowsecurity
            """)).scalars().all()
            assert len(protected) == 21
            set_db_context(db, merchant_id=merchant_a)
            assert db.scalar(select(Customer).where(Customer.merchant_id == merchant_b)) is None
            assert db.scalar(select(LedgerEntry).where(LedgerEntry.merchant_id == merchant_b)) is None
            assert db.execute(text("SELECT COUNT(*) FROM invoices WHERE merchant_id=:mid"),
                              {"mid": merchant_b}).scalar_one() == 0
            assert db.execute(text("SELECT COUNT(*) FROM products WHERE merchant_id=:mid"),
                              {"mid": merchant_b}).scalar_one() == 0
            db.add(PaymentIntent(id=str(uuid4()), merchant_id=merchant_b, amount=777,
                                currency="PHP", status="requires_payment_method", description="cross tenant",
                                livemode=False, created_at=utcnow(), updated_at=utcnow()))
            with pytest.raises(DBAPIError):
                db.commit()
            db.rollback()

        # The single pooled connection is reused; SET LOCAL context must disappear at transaction end.
        with factory() as db:
            set_db_context(db, merchant_id=merchant_a)
            assert db.scalar(select(Customer).where(Customer.merchant_id == merchant_a)) is not None
            db.commit()
        with factory() as db:
            setting = db.execute(text("SELECT current_setting('app.merchant_id', true)")).scalar_one()
            assert setting in (None, "")
            assert db.scalars(select(Customer)).all() == []

        login = client.post("/v1/auth/login", json={
            "email": email_one,
            "password": "postgres-rls-password-1",
        })
        assert login.status_code == 200, login.text


def test_postgresql_worker_uses_separate_non_superuser_bypass_role():
    if not os.getenv("WORKER_DATABASE_URL"):
        pytest.skip("Set WORKER_DATABASE_URL to a test login granted to veltra_worker")
    with WorkerSessionLocal() as db:
        role = db.execute(text("SELECT current_user, rolsuper, rolbypassrls FROM pg_roles WHERE rolname=current_user")).one()
        assert role == ("veltra_worker", False, True)
        assert db.execute(text("SELECT has_table_privilege(current_user, 'invoices', 'SELECT')")).scalar_one() is False
        assert db.execute(text("SELECT has_table_privilege(current_user, 'webhook_delivery_jobs', 'SELECT')")).scalar_one() is True
    result = process_once(WorkerSessionLocal)
    assert set(result) == {"enqueued", "attempted", "delivered", "retried", "dead_lettered"}

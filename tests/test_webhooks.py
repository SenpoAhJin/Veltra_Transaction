import json
import threading
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from backend.app import Base, Merchant, OutboxEvent, WebhookDelivery, WebhookDeliveryJob, WebhookEndpoint, utcnow
from backend.webhook_worker import process_once, verify_signature

pytestmark = pytest.mark.integration


class ReceiverState:
    secret = "whsec_test_secret"
    responses = [503, 204]
    received = []
    processed = set()


class Receiver(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        event_id = self.headers.get("Veltra-Event-Id", "")
        signature = self.headers.get("Veltra-Signature", "")
        timestamp = int(signature.split(",", 1)[0].split("=", 1)[1])
        ReceiverState.received.append((event_id, body, self.headers, verify_signature(
            ReceiverState.secret, event_id, body, signature, now=timestamp,
        )))
        ReceiverState.processed.add(event_id)
        status = ReceiverState.responses.pop(0) if ReceiverState.responses else 204
        self.send_response(status)
        self.end_headers()

    def log_message(self, *_args):
        pass


@pytest.fixture
def webhook_runtime(tmp_path):
    ReceiverState.responses = [503, 204]
    ReceiverState.received = []
    ReceiverState.processed = set()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Receiver)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    engine = create_engine(f"sqlite:///{tmp_path / 'webhooks.sqlite3'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as db:
        merchant = Merchant(name="Webhook Test")
        db.add(merchant)
        db.flush()
        endpoint = WebhookEndpoint(merchant_id=merchant.id,
                                   url=f"http://127.0.0.1:{server.server_port}/events",
                                   secret=ReceiverState.secret, enabled=True)
        event = OutboxEvent(merchant_id=merchant.id, event_type="payment_intent.succeeded",
                            payload=json.dumps({"payment_intent_id": "synthetic-payment", "amount": 1200}),
                            created_at=utcnow())
        db.add_all([endpoint, event])
        db.commit()
        identifiers = (endpoint.id, event.id)
    try:
        yield factory, identifiers
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
        engine.dispose()


def test_signed_delivery_failure_retries_and_recovers(webhook_runtime):
    factory, (endpoint_id, event_id) = webhook_runtime
    now = utcnow()

    first = process_once(factory, now=now, timeout=2)
    assert first == {"enqueued": 1, "attempted": 1, "delivered": 0, "retried": 1, "dead_lettered": 0}
    with factory() as db:
        job = db.scalar(select(WebhookDeliveryJob).where(WebhookDeliveryJob.event_id == event_id))
        assert job.status == "retry" and job.attempt_count == 1
        assert job.next_attempt_at.replace(tzinfo=now.tzinfo) >= now + timedelta(seconds=2)
        job.next_attempt_at = now - timedelta(seconds=1)
        db.commit()

    second = process_once(factory, now=now + timedelta(seconds=3), timeout=2)
    assert second["delivered"] == 1 and second["retried"] == 0
    assert len(ReceiverState.received) == 2
    assert all(row[0] == event_id and row[3] for row in ReceiverState.received)
    assert ReceiverState.processed == {event_id}
    envelope = json.loads(ReceiverState.received[0][1])
    assert envelope["id"] == event_id and envelope["data"]["amount"] == 1200

    with factory() as db:
        job = db.scalar(select(WebhookDeliveryJob).where(WebhookDeliveryJob.event_id == event_id))
        attempts = db.scalars(select(WebhookDelivery).where(
            WebhookDelivery.event_id == event_id,
            WebhookDelivery.endpoint_id == endpoint_id,
        ).order_by(WebhookDelivery.attempt)).all()
        event = db.get(OutboxEvent, event_id)
        assert job.status == "delivered" and job.attempt_count == 2
        assert [(a.attempt, a.status, a.response_code) for a in attempts] == [
            (1, "failed", 503), (2, "delivered", 204),
        ]
        assert event.delivered_at is not None


def test_signature_rejects_tampering_and_stale_timestamps():
    now = 1_800_000_000
    body = b'{"id":"evt_test"}'
    from backend.webhook_worker import signature

    signed = signature(ReceiverState.secret, now, "evt_test", body)
    assert verify_signature(ReceiverState.secret, "evt_test", body, signed, now=now)
    assert not verify_signature(ReceiverState.secret, "evt_test", body + b" ", signed, now=now)
    assert not verify_signature(ReceiverState.secret, "evt_test", body, signed, now=now + 301)


def test_delivery_worker_rejects_non_localhost_even_if_database_is_tampered(webhook_runtime):
    factory, (endpoint_id, event_id) = webhook_runtime
    with factory() as db:
        endpoint = db.get(WebhookEndpoint, endpoint_id)
        endpoint.url = "http://127.0.0.1.evil.example/hook"
        db.commit()
    result = process_once(factory, now=utcnow(), timeout=1)
    assert result["retried"] == 1
    with factory() as db:
        job = db.scalar(select(WebhookDeliveryJob).where(WebhookDeliveryJob.event_id == event_id))
        assert "allowlist" in job.last_error
    assert ReceiverState.received == []


def test_failed_deliveries_become_dead_letters_after_five_attempts(webhook_runtime):
    factory, (endpoint_id, event_id) = webhook_runtime
    ReceiverState.responses = [503] * 5
    now = utcnow()
    results = []
    expected_backoffs = [2, 4, 8, 16]
    for number in range(5):
        results.append(process_once(factory, now=now + timedelta(seconds=number * 400), timeout=2))
        with factory() as db:
            job = db.scalar(select(WebhookDeliveryJob).where(WebhookDeliveryJob.event_id == event_id))
            if number < 4:
                assert job.next_attempt_at.replace(tzinfo=now.tzinfo) >= now + timedelta(seconds=number * 400 + expected_backoffs[number])
            if job.status == "retry":
                job.next_attempt_at = now - timedelta(seconds=1)
                db.commit()
    assert sum(result["attempted"] for result in results) == 5
    assert results[-1]["dead_lettered"] == 1
    with factory() as db:
        job = db.scalar(select(WebhookDeliveryJob).where(WebhookDeliveryJob.event_id == event_id))
        attempts = db.scalars(select(WebhookDelivery).where(
            WebhookDelivery.event_id == event_id,
            WebhookDelivery.endpoint_id == endpoint_id,
        )).all()
        assert job.status == "dead_letter" and job.attempt_count == 5
        assert len(attempts) == 5


def test_worker_recovers_an_expired_processing_lease_after_restart(webhook_runtime):
    factory, (endpoint_id, event_id) = webhook_runtime
    ReceiverState.responses = [204]
    now = utcnow()
    with factory() as db:
        job = WebhookDeliveryJob(event_id=event_id, endpoint_id=endpoint_id,
                                 status="processing", attempt_count=0,
                                 next_attempt_at=now - timedelta(minutes=2),
                                 lease_until=now - timedelta(seconds=1))
        db.add(job)
        db.commit()
    result = process_once(factory, now=now, timeout=2)
    assert result["delivered"] == 1
    assert len(ReceiverState.received) == 1 and ReceiverState.received[0][3]

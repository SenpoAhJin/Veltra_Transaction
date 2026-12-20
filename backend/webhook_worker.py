"""Durable, at-least-once sandbox webhook worker."""
from __future__ import annotations

import hashlib
import hmac
import argparse
import json
import os
import ipaddress
import socket
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from urllib.parse import urlsplit
from uuid import uuid4

from sqlalchemy import and_, create_engine, event as sqlalchemy_event, or_, select, update, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from backend.app import (OutboxEvent, SessionLocal, WebhookDelivery,
                         WebhookDeliveryJob, WebhookEndpoint, utcnow)

MAX_ATTEMPTS = 5
MAX_BACKOFF_SECONDS = 300
LEASE_SECONDS = 60
WORKER_DATABASE_URL = os.getenv("WORKER_DATABASE_URL")
if WORKER_DATABASE_URL:
    worker_connect_args = {"check_same_thread": False} if WORKER_DATABASE_URL.startswith("sqlite") else {}
    worker_engine = create_engine(WORKER_DATABASE_URL, connect_args=worker_connect_args, pool_pre_ping=True)
    if WORKER_DATABASE_URL.startswith(("postgresql:", "postgresql+")):
        @sqlalchemy_event.listens_for(worker_engine, "connect")
        def _assume_worker_role(dbapi_connection, _record):
            # A transactional SET ROLE disappears on Session.close()/pool rollback.
            # Establish this session-wide identity outside a transaction, before
            # SQLAlchemy lends the connection to any delivery operation.
            previous = dbapi_connection.autocommit
            dbapi_connection.autocommit = True
            try:
                with dbapi_connection.cursor() as cursor:
                    cursor.execute("SET ROLE veltra_worker")
            finally:
                dbapi_connection.autocommit = previous
    WorkerSessionLocal = sessionmaker(bind=worker_engine, expire_on_commit=False)
else:
    WorkerSessionLocal = SessionLocal


def signature(secret: str, timestamp: int, event_id: str, body: bytes) -> str:
    signed = str(timestamp).encode() + b"." + event_id.encode() + b"." + body
    digest = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={digest}"


def verify_signature(secret: str, event_id: str, body: bytes, header: str,
                     *, now: int | None = None, tolerance_seconds: int = 300) -> bool:
    try:
        fields = dict(part.split("=", 1) for part in header.split(","))
        timestamp = int(fields["t"])
        candidate = fields["v1"]
    except (ValueError, KeyError):
        return False
    current = int(time.time()) if now is None else now
    if abs(current - timestamp) > tolerance_seconds:
        return False
    expected = signature(secret, timestamp, event_id, body).split("v1=", 1)[1]
    return hmac.compare_digest(candidate, expected)


def _validated_local_url(url: str) -> bool:
    try:
        parsed = urlsplit(url)
        port = parsed.port or 80
        if not 1 <= port <= 65535:
            return False
        if (parsed.scheme != "http" or parsed.hostname not in {"localhost", "127.0.0.1"}
                or parsed.username is not None or parsed.password is not None or parsed.fragment):
            return False
        resolved = socket.getaddrinfo(parsed.hostname, port, type=socket.SOCK_STREAM)
        addresses = {item[4][0].split("%", 1)[0] for item in resolved}
        return bool(addresses) and all(ipaddress.ip_address(address).is_loopback for address in addresses)
    except (OSError, ValueError):
        return False


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _deliver(endpoint: WebhookEndpoint, event: OutboxEvent, timeout: float) -> tuple[int | None, str | None]:
    if not _validated_local_url(endpoint.url):
        return None, "endpoint URL is outside the localhost sandbox allowlist"
    envelope = {
        "id": event.id,
        "type": event.event_type,
        "created_at": event.created_at.isoformat(),
        "data": json.loads(event.payload),
    }
    body = json.dumps(envelope, separators=(",", ":"), sort_keys=True).encode()
    timestamp = int(utcnow().timestamp())
    request = urllib.request.Request(
        endpoint.url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Veltra-Event-Id": event.id,
            "Veltra-Signature": signature(endpoint.secret, timestamp, event.id, body),
        },
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            code = response.status
            response.read(4096)
            return code, None if 200 <= code < 300 else f"receiver returned HTTP {code}"
    except urllib.error.HTTPError as exc:
        code = exc.code
        exc.close()
        return code, f"receiver returned HTTP {code}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return None, f"delivery failed: {type(reason).__name__}"


def enqueue_pending(session: Session, *, limit: int = 250, now: datetime | None = None) -> int:
    """Create one durable job per existing event and enabled endpoint."""
    jobs = 0
    events = session.scalars(
        select(OutboxEvent)
        .join(WebhookEndpoint, and_(
            WebhookEndpoint.merchant_id == OutboxEvent.merchant_id,
            WebhookEndpoint.enabled.is_(True),
        ))
        .outerjoin(WebhookDeliveryJob, and_(
            WebhookDeliveryJob.event_id == OutboxEvent.id,
            WebhookDeliveryJob.endpoint_id == WebhookEndpoint.id,
        ))
        .where(WebhookDeliveryJob.id.is_(None))
        .distinct()
        .order_by(OutboxEvent.created_at)
        .limit(limit)
    ).all()
    for event in events:
        endpoints = session.scalars(select(WebhookEndpoint).where(
            WebhookEndpoint.merchant_id == event.merchant_id,
            WebhookEndpoint.enabled.is_(True),
        )).all()
        for endpoint in endpoints:
            exists_job = session.scalar(select(WebhookDeliveryJob.id).where(
                WebhookDeliveryJob.event_id == event.id,
                WebhookDeliveryJob.endpoint_id == endpoint.id,
            ).limit(1))
            if exists_job:
                continue
            session.add(WebhookDeliveryJob(event_id=event.id, endpoint_id=endpoint.id,
                                           status="pending", next_attempt_at=now or utcnow()))
            jobs += 1
    if jobs:
        try:
            session.commit()
        except IntegrityError:
            # Another worker may have discovered the same event/endpoint pair.
            session.rollback()
            return 0
    return jobs


def _claim_one(factory: sessionmaker, now: datetime) -> str | None:
    with factory() as session:
        candidate = session.scalar(select(WebhookDeliveryJob).where(
            or_(
                and_(WebhookDeliveryJob.status.in_(["pending", "retry"]),
                     WebhookDeliveryJob.next_attempt_at <= now),
                and_(WebhookDeliveryJob.status == "processing",
                     WebhookDeliveryJob.lease_until <= now),
            )
        ).order_by(WebhookDeliveryJob.next_attempt_at).limit(1))
        if not candidate:
            return None
        prior_status = candidate.status
        claimed = session.execute(update(WebhookDeliveryJob).where(
            WebhookDeliveryJob.id == candidate.id,
            WebhookDeliveryJob.status == prior_status,
        ).values(status="processing", lease_until=now + timedelta(seconds=LEASE_SECONDS)))
        if claimed.rowcount != 1:
            session.rollback()
            return None
        session.commit()
        return candidate.id


def process_once(factory: sessionmaker = WorkerSessionLocal, *, now: datetime | None = None,
                 timeout: float | None = None) -> dict[str, int]:
    current = now or utcnow()
    from backend.notification_worker import process_once as process_notifications
    process_notifications(factory, now=current)
    with factory() as session:
        enqueued = enqueue_pending(session, now=current)
    job_id = _claim_one(factory, current)
    if not job_id:
        return {"enqueued": enqueued, "attempted": 0, "delivered": 0, "retried": 0, "dead_lettered": 0}
    with factory() as session:
        job = session.get(WebhookDeliveryJob, job_id)
        event = session.get(OutboxEvent, job.event_id)
        endpoint = session.get(WebhookEndpoint, job.endpoint_id)
        if not event or not endpoint or not endpoint.enabled:
            code, error = None, "event or enabled endpoint no longer exists"
        else:
            code, error = _deliver(endpoint, event, timeout or float(os.getenv("WEBHOOK_TIMEOUT_SECONDS", "5")))
        attempt = job.attempt_count + 1
        delivered = error is None and code is not None and 200 <= code < 300
        status = "delivered" if delivered else ("dead_letter" if attempt >= MAX_ATTEMPTS else "retry")
        session.add(WebhookDelivery(
            event_id=job.event_id, endpoint_id=job.endpoint_id, attempt=attempt,
            status="delivered" if delivered else "failed", response_code=code,
        ))
        job.attempt_count = attempt
        job.status = status
        job.lease_until = None
        job.last_error = None if delivered else (error or f"receiver returned HTTP {code}")[:240]
        if status == "retry":
            delay = min(2 ** attempt, MAX_BACKOFF_SECONDS)
            job.next_attempt_at = current + timedelta(seconds=delay)
        session.flush()
        if delivered:
            pending = session.scalar(select(func.count()).select_from(WebhookDeliveryJob).where(
                WebhookDeliveryJob.event_id == job.event_id,
                WebhookDeliveryJob.status != "delivered",
            ))
            if pending == 0:
                event.delivered_at = utcnow()
        session.commit()
        return {
            "enqueued": enqueued,
            "attempted": 1,
            "delivered": int(delivered),
            "retried": int(status == "retry"),
            "dead_lettered": int(status == "dead_letter"),
        }


def run_forever(factory: sessionmaker = WorkerSessionLocal, *, poll_seconds: float = 1.0) -> None:
    while True:
        result = process_once(factory)
        if not result["attempted"]:
            time.sleep(poll_seconds)


def main() -> int:
    parser = argparse.ArgumentParser(description="Veltra sandbox webhook worker")
    parser.add_argument("--once", action="store_true", help="enqueue pending events and attempt one due delivery")
    parser.add_argument("--poll-seconds", type=float, default=1.0)
    args = parser.parse_args()
    if args.poll_seconds < 0.1:
        parser.error("--poll-seconds must be at least 0.1")
    if os.getenv("DATABASE_URL", "").startswith(("postgresql:", "postgresql+")) and not WORKER_DATABASE_URL:
        parser.error("PostgreSQL requires WORKER_DATABASE_URL with the separately provisioned worker role.")
    if args.once:
        print(json.dumps(process_once(), sort_keys=True))
    else:
        run_forever(poll_seconds=args.poll_seconds)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


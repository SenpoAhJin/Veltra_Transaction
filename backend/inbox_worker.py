"""Tenant-scoped durable inbound processing. Never use the outbound BYPASSRLS role."""
from __future__ import annotations

import argparse
import json
import os
import time
from functools import lru_cache
from datetime import timedelta
from uuid import uuid4, UUID

from fastapi import HTTPException
from sqlalchemy import select, update, or_, and_, text, func

from backend.app import SessionLocal, set_db_context, utcnow, event
from backend.payment_methods import ProviderEventInbox as Inbox, PaymentAttempt, payment_lock, process_event, aware

def worker_factory():
    """Optional dedicated inbox login; never use the outbound worker connection."""
    url = os.getenv('INBOX_DATABASE_URL')
    if not url:
        return SessionLocal
    return dedicated_factory(url)


@lru_cache(maxsize=1)
def dedicated_factory(url):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    return sessionmaker(bind=create_engine(url, pool_pre_ping=True), expire_on_commit=False)


MAX_ATTEMPTS = 5
LEASE_SECONDS = 60
MAX_BACKOFF_SECONDS = 300


from backend.inbox_models import InboxProcessingHistory, InboxWorkerHeartbeat


def tenant_context(db, merchant):
    set_db_context(db, merchant_id=merchant)
    if db.get_bind().dialect.name == 'postgresql':
        db.execute(text("SELECT set_config('lock_timeout','5000',true), set_config('statement_timeout','20000',true)"))


def history(db, row, outcome, error=None):
    db.add(InboxProcessingHistory(merchant_id=row.merchant_id, inbox_id=row.id,
        lease_token=row.lease_token, outcome=outcome, error_type=error))


def eligible(now):
    return or_(and_(Inbox.status.in_(['pending', 'retry_scheduled']),
                    or_(Inbox.next_attempt_at.is_(None), Inbox.next_attempt_at <= now)),
               and_(Inbox.status == 'leased', Inbox.lease_until <= now))


def claim(factory, merchant, *, now=None):
    current = now or utcnow()
    with factory() as db:
        tenant_context(db, merchant)
        row = db.scalar(select(Inbox).where(Inbox.merchant_id == merchant, eligible(current))
            .order_by(Inbox.created_at, Inbox.id).with_for_update(skip_locked=True).limit(1))
        if row is None:
            return None
        token = str(uuid4())
        changed = db.execute(update(Inbox).where(Inbox.id == row.id, Inbox.merchant_id == merchant,
            eligible(current)).values(status='leased', lease_token=token,
                lease_until=current + timedelta(seconds=LEASE_SECONDS), attempt_count=Inbox.attempt_count + 1)
            .execution_options(synchronize_session=False))
        if changed.rowcount != 1:
            db.rollback()
            return None
        db.refresh(row)
        history(db, row, 'claimed')
        db.commit()
        return row.id, token


def locked(db, merchant, inbox_id, token):
    tenant_context(db, merchant)
    row = db.scalar(select(Inbox).where(Inbox.id == inbox_id, Inbox.merchant_id == merchant)
        .with_for_update().execution_options(populate_existing=True))
    if (not row or row.status != 'leased' or row.lease_token != token
            or not row.lease_until or aware(row.lease_until) <= utcnow()):
        return None
    return row


def execute(factory, merchant, inbox_id, token):
    """Payment lock precedes inbox lock, matching API order. Outcome and money commit together."""
    try:
        with factory() as db:
            tenant_context(db, merchant)
            receipt = db.scalar(select(Inbox).where(Inbox.id == inbox_id, Inbox.merchant_id == merchant))
            if receipt is None: return 'lost_lease'
            attempt = db.scalar(select(PaymentAttempt).where(PaymentAttempt.id == receipt.attempt_id,
                PaymentAttempt.merchant_id == merchant))
            if attempt is None: raise ValueError('Invalid persisted attempt mapping')
            payment = payment_lock(db, merchant, attempt.payment_intent_id)
            attempt = db.get(PaymentAttempt, attempt.id, populate_existing=True)
            row = locked(db, merchant, inbox_id, token)
            if row is None: return 'lost_lease'
            if row.attempt_count > MAX_ATTEMPTS:
                row.status, row.reason = 'dead_lettered', 'Crash retry budget exhausted'
            else:
                row.status = 'pending'
                process_event(db, payment, attempt, row)
            row.processed_at = utcnow()
            history(db, row, row.status)
            row.lease_token = row.lease_until = None
            outcome = row.status
            db.commit()
            return outcome
    except Exception as error:
        # Never persist exception messages: they can contain SQL, payloads or credentials.
        with factory() as db:
            row = locked(db, merchant, inbox_id, token)
            if row is None: return 'lost_lease'
            permanent = isinstance(error, ValueError) or (isinstance(error, HTTPException) and error.status_code < 500)
            row.status = 'dead_lettered' if permanent or row.attempt_count >= MAX_ATTEMPTS else 'retry_scheduled'
            row.reason = 'Permanent processing failure' if permanent else 'Transient processing failure'
            row.next_attempt_at = utcnow() + timedelta(seconds=min(2 ** row.attempt_count, MAX_BACKOFF_SECONDS))
            history(db, row, row.status, type(error).__name__)
            row.lease_token = row.lease_until = None
            outcome = row.status
            db.commit()
            return outcome


def heartbeat(factory, merchant, worker_id, success=False):
    from backend.runtime import REVISION
    with factory() as db:
        tenant_context(db, merchant)
        row = db.get(InboxWorkerHeartbeat, (merchant, worker_id))
        if row is None:
            row = InboxWorkerHeartbeat(merchant_id=merchant, worker_id=worker_id, revision=REVISION)
            db.add(row)
        row.seen_at = utcnow()
        if success: row.last_success_at = utcnow()
        db.commit()


def process_once(factory=SessionLocal, *, merchant, worker_id=None):
    worker_id = worker_id or str(uuid4())
    heartbeat(factory, merchant, worker_id)
    item = claim(factory, merchant)
    outcome = execute(factory, merchant, *item) if item else 'idle'
    heartbeat(factory, merchant, worker_id, outcome == 'processed')
    return {'attempted': int(item is not None), 'outcome': outcome}


def replay(db, merchant, inbox_id, actor):
    set_db_context(db, merchant_id=merchant)
    row = db.scalar(select(Inbox).where(Inbox.id == inbox_id, Inbox.merchant_id == merchant).with_for_update())
    if row is None: raise HTTPException(404, 'Event not found')
    if row.status == 'dead_lettered':
        row.status, row.reason = 'pending', None
        row.attempt_count = 0
        row.replay_count += 1
        row.next_attempt_at = utcnow()
        history(db, row, 'replayed')
        event(db, merchant, 'provider_event.replayed', {'inbox_id': row.id, 'actor_id': actor})
        db.commit()
    return {'status': row.status, 'reason': row.reason}


def diagnostics(db, merchant, *, stale_seconds=30, queue_age_seconds=300):
    set_db_context(db, merchant_id=merchant)
    rows = db.scalars(select(Inbox).where(Inbox.merchant_id == merchant)).all()
    beats = db.scalars(select(InboxWorkerHeartbeat).where(InboxWorkerHeartbeat.merchant_id == merchant)).all()
    now = utcnow()
    counts = {status: sum(r.status == status for r in rows) for status in
        ['pending', 'leased', 'retry_scheduled', 'dead_lettered', 'processed', 'unmatched', 'rejected', 'ignored']}
    queued = [r for r in rows if r.status in {'pending', 'leased', 'retry_scheduled'}]
    age = max([(now - aware(r.created_at)).total_seconds() for r in queued], default=0)
    fresh = [b for b in beats if (now - aware(b.seen_at)).total_seconds() <= stale_seconds]
    successes = [r.processed_at for r in rows if r.status == 'processed' and r.processed_at]
    failures = db.scalar(select(func.count()).select_from(InboxProcessingHistory).where(
        InboxProcessingHistory.merchant_id == merchant,
        InboxProcessingHistory.error_type.is_not(None), InboxProcessingHistory.created_at >= now - timedelta(days=1)))
    oldest_payment = db.scalar(select(func.min(PaymentAttempt.created_at)).where(
        PaymentAttempt.merchant_id == merchant,
        PaymentAttempt.status.in_(['processing', 'unconfirmed', 'requires_action', 'requires_capture'])))
    alerts = []
    if not fresh: alerts.append('worker_heartbeat_stale')
    if age > queue_age_seconds: alerts.append('queue_age_exceeded')
    if counts['dead_lettered']: alerts.append('dead_letters_present')
    if counts['retry_scheduled']: alerts.append('processing_retries_present')
    return {'database_reachable': True, 'counts': counts, 'oldest_pending_seconds': age,
        'failed_processing_attempts_24h': failures,
        'oldest_pending_payment_seconds': (now - aware(oldest_payment)).total_seconds() if oldest_payment else 0,
        'fresh_worker_count': len(fresh), 'last_processed_at': max(successes) if successes else None,
        'workers': [{'revision': b.revision, 'heartbeat_at': b.seen_at,
                     'last_success_at': b.last_success_at} for b in fresh], 'alerts': alerts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['once', 'run', 'status', 'retry'])
    parser.add_argument('merchant', nargs='?', type=lambda v: str(UUID(v)))
    parser.add_argument('inbox_id', nargs='?')
    parser.add_argument('--poll-seconds', type=float, default=1)
    parser.add_argument('--project-root')
    args = parser.parse_args()
    factory = worker_factory()
    def validate_role():
        with factory() as db:
            if db.get_bind().dialect.name == 'postgresql':
                privileges = db.execute(text('SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname=current_user')).one()
                if any(privileges): parser.error('Inbox worker requires a non-superuser, non-BYPASSRLS runtime login')
                from backend.service_worker import validate_database
                validate_database(factory, 'inbox')
    if not 0.1 <= args.poll_seconds <= 30: parser.error('poll interval must be between 0.1 and 30 seconds')
    worker = str(uuid4())
    if args.project_root:
        from pathlib import Path
        if Path(args.project_root).resolve() != Path(__file__).resolve().parents[1]:
            parser.error('project root does not match this worker')
    merchants = [args.merchant] if args.merchant else [str(UUID(v.strip())) for v in
        os.getenv('VELTRA_INBOX_MERCHANT_IDS', '').split(',') if v.strip()]
    if args.command in {'status', 'retry'}:
        validate_role()
        if not args.merchant: parser.error('status and retry require a merchant UUID')
        with factory() as db:
            if args.command == 'retry':
                if not args.inbox_id: parser.error('retry requires an inbox ID')
                result = replay(db, args.merchant, args.inbox_id, 'local_operator')
            else: result = diagnostics(db, args.merchant)
            print(json.dumps(result, default=str))
        return
    while True:
        try:
            validate_role()
            scope = merchants
            if not scope:
                from backend.app import engine, Merchant
                if engine.dialect.name != 'sqlite':
                    parser.error('PostgreSQL requires a merchant UUID or VELTRA_INBOX_MERCHANT_IDS')
                with factory() as db: scope = list(db.scalars(select(Merchant.id)))
            result = {'attempted': 0}
            for merchant in scope:
                item = process_once(factory, merchant=merchant, worker_id=worker)
                result['attempted'] += item['attempted']
                if item['attempted'] or args.command == 'once': print(json.dumps(item), flush=True)
        except Exception as error:
            print(json.dumps({'outcome': 'database_or_worker_failure', 'error_type': type(error).__name__}), flush=True)
            if args.command == 'once': raise SystemExit(1)
            result = {'attempted': 0}
        if args.command == 'once': return
        if not result['attempted']: time.sleep(args.poll_seconds)


if __name__ == '__main__': main()

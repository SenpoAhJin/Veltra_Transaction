"""Local synthetic mailbox delivery, polled by the existing outbound worker."""
from datetime import timedelta
from uuid import uuid4
from sqlalchemy import and_, or_, select, update
from backend.app import OutboxEvent, utcnow
from backend.billing_notifications import BillingNotification, NotificationAttempt, NotificationPreference

MAX_ATTEMPTS = 5
LEASE_SECONDS = 60


def claim(factory, now, merchant=None):
    due = or_(and_(BillingNotification.status.in_(['pending', 'retry']), BillingNotification.next_attempt_at <= now),
              and_(BillingNotification.status == 'processing', BillingNotification.lease_until <= now))
    with factory() as db:
        query = select(BillingNotification.id).where(due)
        if merchant:
            query = query.where(BillingNotification.merchant_id == merchant)
        identifier = db.scalar(query
            .order_by(BillingNotification.next_attempt_at, BillingNotification.id).limit(1)
            .with_for_update(skip_locked=True))
        if not identifier:
            return None
        token = str(uuid4())
        result = db.execute(update(BillingNotification).where(BillingNotification.id == identifier, due)
            .values(status='processing', lease_token=token, lease_until=now + timedelta(seconds=LEASE_SECONDS)))
        if result.rowcount != 1:
            db.rollback()
            return None
        db.commit()
        return identifier, token


def deliver(row):
    """The row is the mailbox message. Never perform external I/O here."""
    if row.transport != 'synthetic' or not row.body.startswith('SYNTHETIC ONLY'):
        raise ValueError('Invalid synthetic message')


def process_once(factory, *, now=None, merchant=None):
    current = now or utcnow()
    claimed = claim(factory, current, merchant)
    if not claimed:
        return {'attempted': 0, 'delivered': 0}
    identifier, token = claimed
    with factory() as db:
        row = db.scalar(select(BillingNotification).where(BillingNotification.id == identifier,
            BillingNotification.status == 'processing', BillingNotification.lease_token == token).with_for_update())
        if not row:
            return {'attempted': 0, 'delivered': 0}
        preference = db.get(NotificationPreference, row.merchant_id)
        if preference and not preference.enabled:
            row.status, row.lease_token, row.lease_until = 'suppressed', None, None
            db.commit()
            return {'attempted': 0, 'delivered': 0}
        source = db.scalar(select(OutboxEvent.id).where(OutboxEvent.id == row.source_event_id,
            OutboxEvent.merchant_id == row.merchant_id))
        error = None
        try:
            if not source:
                raise ValueError('Invalid source scope')
            deliver(row)
        except Exception:
            # Do not persist exception strings containing customer data or secrets.
            error = 'Synthetic local delivery failed'
        row.attempt_count += 1
        # Each replay grants one further bounded group of five attempts.
        row.status = 'delivered' if error is None else ('dead_letter' if row.attempt_count % MAX_ATTEMPTS == 0 else 'retry')
        row.last_error = error
        row.lease_until = row.lease_token = None
        if error is None:
            row.delivered_at = current
        else:
            row.next_attempt_at = current + timedelta(seconds=min(2 ** min(row.attempt_count, 9), 300))
        db.add(NotificationAttempt(merchant_id=row.merchant_id, notification_id=row.id,
            attempt=row.attempt_count, status='failed' if error else 'delivered', error=error, attempted_at=current))
        # Publication, attempt and acknowledgement are one database commit.
        db.commit()
        return {'attempted': 1, 'delivered': int(error is None)}

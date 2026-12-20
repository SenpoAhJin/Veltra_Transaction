"""Synthetic customer delivery projections of the existing transactional outbox.

No network transport, authentication links or provider credentials belong here.
The delivered row itself is the local mailbox message, so publication and worker
acknowledgement commit together. Outbox webhook acknowledgement is independent.
"""
from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, StrictBool
from sqlalchemy import (Boolean, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint,
                        Index, Integer, String, Text, UniqueConstraint, or_, and_, select)
from sqlalchemy.orm import Mapped, Session, mapped_column

from backend.app import (Base, Customer, Invoice, Merchant, OutboxEvent, Subscription, User,
                         current_user, get_db, utcnow)
from backend.credit_notes import CreditNote

SUPPORTED = {'invoice.created', 'invoice.paid', 'invoice.payment_failed',
             'invoice.voided', 'credit_note.issued', 'customer.subscription.canceled'}
Index('uq_notification_event_owner', OutboxEvent.merchant_id, OutboxEvent.id, unique=True)
Index('uq_notification_customer_owner', Customer.merchant_id, Customer.id, unique=True)
Index('uq_notification_credit_owner', CreditNote.merchant_id, CreditNote.id,
      CreditNote.invoice_id, CreditNote.customer_id, unique=True)


class NotificationPreference(Base):
    __tablename__ = 'billing_notification_preferences'
    merchant_id: Mapped[str] = mapped_column(ForeignKey('merchants.id'), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class BillingNotification(Base):
    __tablename__ = 'billing_notifications'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    customer_id: Mapped[str] = mapped_column(String(36), nullable=False)
    source_event_id: Mapped[str] = mapped_column(String(36), nullable=False)
    notification_type: Mapped[str] = mapped_column(String(100), nullable=False)
    object_reference: Mapped[str] = mapped_column(String(80), nullable=False)
    invoice_id: Mapped[str | None] = mapped_column(String(36))
    credit_note_id: Mapped[str | None] = mapped_column(String(36))
    template_version: Mapped[str] = mapped_column(String(16), default='en-v1', nullable=False)
    transport: Mapped[str] = mapped_column(String(16), default='synthetic', nullable=False)
    recipient: Mapped[str] = mapped_column(String(254), nullable=False)
    subject: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default='pending', nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_token: Mapped[str | None] = mapped_column(String(36))
    last_error: Mapped[str | None] = mapped_column(String(160))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        ForeignKeyConstraint(['merchant_id', 'source_event_id'], ['outbox_events.merchant_id', 'outbox_events.id']),
        ForeignKeyConstraint(['merchant_id', 'customer_id'], ['customers.merchant_id', 'customers.id']),
        ForeignKeyConstraint(['merchant_id', 'invoice_id', 'customer_id'], ['invoices.merchant_id', 'invoices.id', 'invoices.customer_id']),
        ForeignKeyConstraint(['merchant_id', 'credit_note_id', 'invoice_id', 'customer_id'],
            ['credit_notes.merchant_id', 'credit_notes.id', 'credit_notes.invoice_id', 'credit_notes.customer_id']),
        UniqueConstraint('source_event_id', 'notification_type', 'customer_id', name='uq_billing_notification_logical'),
        UniqueConstraint('merchant_id', 'id', name='uq_billing_notification_owner'),
        CheckConstraint("transport = 'synthetic' AND template_version = 'en-v1'", name='ck_notification_synthetic'),
        CheckConstraint("status IN ('pending','processing','retry','delivered','dead_letter','suppressed')", name='ck_notification_status'),
        CheckConstraint('attempt_count >= 0', name='ck_notification_attempt_count'),
        CheckConstraint('recipient = customer_id', name='ck_notification_recipient'),
        CheckConstraint("(status = 'delivered' AND delivered_at IS NOT NULL) OR (status <> 'delivered' AND delivered_at IS NULL)", name='ck_notification_delivery'),
        Index('ix_notification_history', 'merchant_id', 'created_at', 'id'),
        Index('ix_notification_due', 'status', 'next_attempt_at'),
    )


class NotificationAttempt(Base):
    __tablename__ = 'billing_notification_attempts'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    notification_id: Mapped[str] = mapped_column(String(36), nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    error: Mapped[str | None] = mapped_column(String(160))
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (
        ForeignKeyConstraint(['merchant_id', 'notification_id'], ['billing_notifications.merchant_id', 'billing_notifications.id']),
        UniqueConstraint('notification_id', 'attempt', name='uq_notification_attempt'),
        CheckConstraint("attempt > 0 AND status IN ('delivered','failed')", name='ck_notification_attempt'),
    )


def php(amount):
    # Exact integer formatting; no float conversion of money.
    return f'PHP {amount // 100:,}.{amount % 100:02d}'


def enqueue(db, source, data):
    """Snapshot only allowlisted fields in the same transaction as the event.

    Deliberately no legacy-event backfill: historical payloads lack immutable
    recipient/amount context. Future events are captured regardless of startup.
    """
    if source.event_type not in SUPPORTED:
        return
    db.flush()  # Persist original business changes and assign the outbox identity.
    invoice = db.scalar(select(Invoice).where(Invoice.id == data.get('invoice_id'),
        Invoice.merchant_id == source.merchant_id)) if data.get('invoice_id') else None
    subscription = db.scalar(select(Subscription).where(Subscription.id == data.get('subscription_id'),
        Subscription.merchant_id == source.merchant_id)) if not invoice else None
    if not invoice and not subscription:
        raise ValueError('Billing notification business object is outside event scope')
    customer_id = invoice.customer_id if invoice else subscription.customer_id
    customer = db.scalar(select(Customer).where(Customer.id == customer_id, Customer.merchant_id == source.merchant_id))
    if not customer:
        raise ValueError('Billing notification customer is outside event scope')
    ref = invoice.invoice_number if invoice else 'SUB-' + subscription.id.replace('-', '')[:12].upper()
    kind = source.event_type
    messages = []
    if kind == 'invoice.created':
        messages.append((kind, 'Invoice created', f'{ref}: {php(data["amount_due"])} due. Review this synthetic invoice in Billing before simulating payment.'))
    elif kind == 'invoice.paid':
        payment_ref = 'PAY-' + invoice.payment_intent_id.replace('-', '')[:12].upper()
        messages.append((kind, 'Payment received (synthetic)', f'{ref}: recorded simulated payment of {php(data["amount_paid"])}. Reference {payment_ref}.'))
    elif kind == 'invoice.payment_failed':
        messages.append((kind, 'Payment failed', f'{ref}: collection did not complete. Review Billing and the recorded retry schedule with your merchant. Do not share payment credentials.'))
    elif kind == 'invoice.voided':
        messages.append((kind, 'Invoice voided', f'{ref} is no longer payable through this canceled invoice workflow. No refund was created.'))
    elif kind == 'credit_note.issued':
        note = db.scalar(select(CreditNote).where(CreditNote.id == data['credit_note_id'],
            CreditNote.merchant_id == source.merchant_id, CreditNote.invoice_id == invoice.id,
            CreditNote.customer_id == customer.id))
        if not note:
            raise ValueError('Credit note is outside event scope')
        messages.append((kind, 'Credit note issued', f'{note.number} for {ref}: credited {php(data["amount"])}. Remaining outstanding amount: {php(data["amount_due"])}. No refund was created.'))
        if data['amount_due'] == 0:
            messages.append(('invoice.fully_credited', 'Invoice fully credited', f'{ref}: no payment is currently required. This invoice was fully credited, not cash-paid. No refund was created.'))
    else:
        messages.append((kind, 'Subscription canceled', f'{ref}: subscription canceled. Existing unpaid invoices remain separate obligations. No refund was created.'))
    preference = db.get(NotificationPreference, source.merchant_id)
    for notification_type, title, content in messages:
        if db.scalar(select(BillingNotification.id).where(BillingNotification.source_event_id == source.id,
            BillingNotification.notification_type == notification_type, BillingNotification.customer_id == customer.id)):
            continue
        db.add(BillingNotification(merchant_id=source.merchant_id, customer_id=customer.id,
            source_event_id=source.id, notification_type=notification_type, object_reference=ref,
            invoice_id=invoice.id if invoice else None, credit_note_id=data.get('credit_note_id'),
            recipient=customer.id, subject='Veltra / ' + title,
            body='SYNTHETIC ONLY — local preview; no email sent.\n\n' + content + '\n\nThis is not proof of a real payment. Live processing is disabled.',
            status='suppressed' if preference and not preference.enabled else 'pending'))


router = APIRouter(prefix='/v1/billing/notifications', tags=['Synthetic billing notifications'])


def writer(user):
    if user.role not in {'owner', 'finance'}:
        raise HTTPException(403, 'Owner or finance role required')


def output(row):
    from backend.billing import aware
    result = {name: getattr(row, name) for name in ('id', 'customer_id', 'source_event_id',
        'notification_type', 'object_reference', 'invoice_id', 'credit_note_id', 'template_version',
        'transport', 'subject', 'status', 'attempt_count', 'last_error')}
    for name in ('created_at', 'delivered_at', 'next_attempt_at'):
        value = getattr(row, name)
        result[name] = aware(value) if value else None
    # Recipient association is immutable; ordinary history need not expose email.
    result['recipient'] = 'Customer ' + row.customer_id[:8] + ' (local synthetic inbox)'
    result['live_processing'] = False
    return result


class PreferenceIn(BaseModel):
    enabled: StrictBool
    class Config:
        extra = 'forbid'


@router.get('/preferences')
def preferences(response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    response.headers['Cache-Control'] = 'no-store'
    row = db.get(NotificationPreference, user.merchant_id)
    return {'enabled': row.enabled if row else True, 'transport': 'synthetic', 'external_delivery': False}


@router.post('/preferences')
def set_preferences(body: PreferenceIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    writer(user)
    from backend.governance_api import record
    db.scalar(select(Merchant).where(Merchant.id == user.merchant_id).with_for_update())
    row = db.get(NotificationPreference, user.merchant_id)
    before = row.enabled if row else True
    if row is None:
        row = NotificationPreference(merchant_id=user.merchant_id)
        db.add(row)
    row.enabled = body.enabled
    record(db, user, user.merchant_id, user.merchant_id, 'billing.notification_preference',
           'Synthetic delivery preference', {'enabled': before}, {'enabled': body.enabled})
    db.commit()
    return {'enabled': body.enabled, 'transport': 'synthetic', 'external_delivery': False}


@router.get('')
def history(response: Response, after: str = Query(default='', max_length=36),
            limit: int = Query(default=50, ge=1, le=100), invoice_id: str | None = Query(default=None, max_length=36),
            user: User = Depends(current_user), db: Session = Depends(get_db)):
    response.headers['Cache-Control'] = 'no-store'
    query = select(BillingNotification).where(BillingNotification.merchant_id == user.merchant_id)
    if invoice_id:
        query = query.where(BillingNotification.invoice_id == invoice_id)
    if after:
        cursor = db.scalar(select(BillingNotification).where(BillingNotification.id == after,
            BillingNotification.merchant_id == user.merchant_id))
        if not cursor or (invoice_id and cursor.invoice_id != invoice_id):
            raise HTTPException(404, 'Notification cursor not found')
        query = query.where(or_(BillingNotification.created_at < cursor.created_at,
            and_(BillingNotification.created_at == cursor.created_at, BillingNotification.id < cursor.id)))
    rows = db.scalars(query.order_by(BillingNotification.created_at.desc(), BillingNotification.id.desc()).limit(limit + 1)).all()
    return {'data': [output(row) for row in rows[:limit]], 'next': rows[limit-1].id if len(rows) > limit else None}


def find(db, user, identifier):
    row = db.scalar(select(BillingNotification).where(BillingNotification.id == identifier,
        BillingNotification.merchant_id == user.merchant_id).with_for_update())
    if not row:
        raise HTTPException(404, 'Notification not found')
    return row


@router.get('/{notification_id}')
def preview(notification_id: str, response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    response.headers['Cache-Control'] = 'no-store'
    row = find(db, user, notification_id)
    attempts = db.scalars(select(NotificationAttempt).where(NotificationAttempt.merchant_id == user.merchant_id,
        NotificationAttempt.notification_id == row.id).order_by(NotificationAttempt.attempt)).all()
    return {**output(row), 'body': row.body, 'attempts': [{'attempt': a.attempt, 'status': a.status,
        'error': a.error, 'attempted_at': a.attempted_at} for a in attempts]}


@router.post('/{notification_id}/replay')
def replay(notification_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    writer(user)
    row = find(db, user, notification_id)
    if row.status != 'dead_letter':
        raise HTTPException(409, 'Only dead-letter notifications may be replayed')
    from backend.governance_api import record
    record(db, user, user.merchant_id, row.id, 'billing.notification_replay',
        'Replay synthetic local delivery', {'status': row.status}, {'status': 'pending'})
    row.status, row.next_attempt_at, row.last_error = 'pending', utcnow(), None
    row.lease_token = row.lease_until = None
    # Attempts remain monotonic across authorized replays.
    db.commit()
    return output(row)

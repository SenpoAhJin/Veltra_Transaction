"""Append-only commercial reductions of unpaid invoices; never a refund engine."""
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field, conint, validator
from sqlalchemy import (BigInteger, CheckConstraint, DateTime, ForeignKeyConstraint,
                        Index, String, UniqueConstraint, func, select)
from sqlalchemy.orm import Mapped, Session, mapped_column

from backend.app import (Base, Invoice, Merchant, PaymentIntent, Subscription, User,
                         current_user, event, get_db, utcnow)

# Candidate keys allow the new record to enforce ownership, including the invoice's
# original customer. These indexes do not rewrite historical invoice values.
Index('uq_credit_invoice_owner', Invoice.merchant_id, Invoice.id, Invoice.customer_id, unique=True)
Index('uq_credit_actor_owner', User.merchant_id, User.id, unique=True)


class CreditNote(Base):
    __tablename__ = 'credit_notes'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    invoice_id: Mapped[str] = mapped_column(String(36), nullable=False)
    customer_id: Mapped[str] = mapped_column(String(36), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(36), nullable=False)
    number: Mapped[str] = mapped_column(String(32), nullable=False, default=lambda: 'CN-' + uuid4().hex[:12].upper())
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default='issued')
    effect: Mapped[str] = mapped_column(String(24), nullable=False, default='reduce_amount_due')
    idempotency_key: Mapped[str] = mapped_column(String(255), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (
        ForeignKeyConstraint(['merchant_id', 'invoice_id', 'customer_id'],
                             ['invoices.merchant_id', 'invoices.id', 'invoices.customer_id']),
        ForeignKeyConstraint(['merchant_id', 'actor_id'], ['users.merchant_id', 'users.id']),
        UniqueConstraint('merchant_id', 'idempotency_key', name='uq_credit_key'),
        UniqueConstraint('merchant_id', 'number', name='uq_credit_number'),
        CheckConstraint('amount > 0', name='ck_credit_positive'),
        CheckConstraint("currency = 'PHP' AND status = 'issued' AND effect = 'reduce_amount_due'", name='ck_credit_contract'),
        CheckConstraint('length(trim(reason)) >= 5', name='ck_credit_reason'),
        Index('ix_credit_history', 'merchant_id', 'invoice_id', 'created_at', 'id'),
    )


def balance(db, invoice):
    credits = int(db.scalar(select(func.coalesce(func.sum(CreditNote.amount), 0)).where(
        CreditNote.merchant_id == invoice.merchant_id, CreditNote.invoice_id == invoice.id)) or 0)
    payment = db.get(PaymentIntent, invoice.payment_intent_id) if invoice.payment_intent_id else None
    captured = payment.amount if payment and payment.status == 'succeeded' else 0
    return {'original_amount': invoice.total, 'credited_amount': credits,
            'amount_due': max(0, invoice.total - credits - captured) if invoice.status != 'void' else 0,
            'captured_amount': captured, 'currency': invoice.currency,
            'status': invoice.status, 'livemode': False}


def output(row):
    from backend.billing import aware
    result = {name: getattr(row, name) for name in (
        'id', 'invoice_id', 'customer_id', 'number', 'amount', 'currency', 'reason', 'status', 'effect', 'created_at')}
    result.update(created_at=aware(row.created_at).astimezone(timezone.utc), refund_status='not_requested', livemode=False)
    return result


class CreditIn(BaseModel):
    amount: conint(strict=True, gt=0, le=100_000_000_00)
    currency: str = Field(default='PHP', min_length=3, max_length=3)
    reason: str = Field(min_length=5, max_length=500)

    @validator('reason')
    def nonblank(cls, value):
        if len(value.strip()) < 5:
            raise ValueError('Provide an adjustment reason of at least five characters')
        return value.strip()


router = APIRouter(prefix='/v1')


def find_invoice(db, user, invoice_id, lock=False):
    if lock:
        # Same lock order as clock/payment/cancellation: merchant, subscription,
        # invoice, payment. Merchant lock also serializes merchant-wide replay keys.
        db.scalar(select(Merchant).where(Merchant.id == user.merchant_id).with_for_update(key_share=True))
    row = db.scalar(select(Invoice).where(Invoice.id == invoice_id, Invoice.merchant_id == user.merchant_id))
    if not row:
        raise HTTPException(404, 'Invoice not found')
    if lock:
        if row.subscription_id:
            db.scalar(select(Subscription).where(Subscription.id == row.subscription_id,
                Subscription.merchant_id == user.merchant_id).with_for_update())
        row = db.scalar(select(Invoice).where(Invoice.id == row.id,
            Invoice.merchant_id == user.merchant_id).with_for_update().execution_options(populate_existing=True))
    return row


@router.post('/invoices/{invoice_id}/credit-notes', status_code=201)
def issue(invoice_id: str, body: CreditIn,
          idempotency_key: str = Header(alias='Idempotency-Key', min_length=1, max_length=255),
          user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.billing_api import _hash
    if user.role not in {'owner', 'finance'}:
        raise HTTPException(403, 'Financial permission required')
    invoice = find_invoice(db, user, invoice_id, True)
    digest = _hash({'invoice_id': invoice_id, **body.dict()})
    prior = db.scalar(select(CreditNote).where(CreditNote.merchant_id == user.merchant_id,
                                             CreditNote.idempotency_key == idempotency_key))
    if prior:
        if prior.request_hash != digest:
            raise HTTPException(409, 'Credit note key was already used with different details')
        return output(prior)
    if invoice.status not in {'open', 'past_due'}:
        raise HTTPException(409, 'Only unpaid open invoices support credits. Paid credits require an approved accounting contract; refunds are separate.')
    if body.currency != invoice.currency:
        raise HTTPException(422, 'Credit currency must match the invoice')
    if invoice.payment_intent_id:
        payment = db.scalar(select(PaymentIntent).where(PaymentIntent.id == invoice.payment_intent_id,
            PaymentIntent.merchant_id == user.merchant_id).with_for_update())
        if not payment or payment.status != 'failed':
            raise HTTPException(409, 'Resolve the existing payment before adjusting this invoice')
    before = balance(db, invoice)
    if body.amount > before['amount_due']:
        raise HTTPException(422, 'Adjustment exceeds the remaining amount due')
    note = CreditNote(merchant_id=user.merchant_id, invoice_id=invoice.id, customer_id=invoice.customer_id,
        actor_id=user.id, amount=body.amount, currency=body.currency, reason=body.reason,
        idempotency_key=idempotency_key, request_hash=digest)
    db.add(note)
    db.flush()
    remaining = before['amount_due'] - body.amount
    if remaining == 0:
        invoice.status = 'credited'
        invoice.next_payment_attempt_at = None
        if invoice.subscription_id:
            subscription = db.get(Subscription, invoice.subscription_id)
            # A fully credited debt clears the retry blocker but never reactivates
            # canceled subscriptions or changes plan/boundary history.
            unpaid = db.scalar(select(Invoice.id).where(Invoice.subscription_id == subscription.id,
                Invoice.merchant_id == user.merchant_id, Invoice.id != invoice.id,
                Invoice.status.in_(['open', 'past_due'])).limit(1))
            if subscription.status == 'past_due' and not unpaid:
                subscription.status = 'active'
                subscription.next_payment_attempt_at = None
    event(db, user.merchant_id, 'credit_note.issued', {
        'credit_note_id': note.id, 'invoice_id': invoice.id, 'amount': note.amount,
        'currency': note.currency, 'actor_id': user.id, 'reason': note.reason,
        'effect': note.effect, 'amount_due': remaining, 'refund_created': False})
    result = output(note)
    db.commit()
    return result


@router.get('/invoices/{invoice_id}/credit-notes')
def history(invoice_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    find_invoice(db, user, invoice_id)
    rows = db.scalars(select(CreditNote).where(CreditNote.merchant_id == user.merchant_id,
        CreditNote.invoice_id == invoice_id).order_by(CreditNote.created_at.desc(), CreditNote.id.desc()).limit(100)).all()
    return [output(row) for row in rows]


@router.get('/credit-notes/{credit_note_id}')
def get_note(credit_note_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.scalar(select(CreditNote).where(CreditNote.id == credit_note_id, CreditNote.merchant_id == user.merchant_id))
    if not row:
        raise HTTPException(404, 'Credit note not found')
    return output(row)


@router.get('/invoices/{invoice_id}/balance')
def get_balance(invoice_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return balance(db, find_invoice(db, user, invoice_id))

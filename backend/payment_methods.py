"""Original Veltra synthetic method engine. No provider networking or credentials."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
from datetime import timedelta, timezone
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field, StrictBool, conint
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, String, Text, UniqueConstraint, select, text
from sqlalchemy.orm import Mapped, Session, mapped_column

from backend.app import (Base, Merchant, PaymentIntent, PaymentLink, User, current_user,
                         event, get_db, link_expired, post_ledger, set_db_context, utcnow, UI_DIR)
from backend.connect_api import owner
from backend.platform_fees import apply_fee, snapshot_policy

router = APIRouter()


def definition(identifier, name, *, capture='automatic', authentication='none', redirect=False,
               asynchronous=True, recurring=False, dispute=False, refund=True, enabled=True):
    return dict(id=identifier, display_name=name, currencies=['PHP'], countries=['PH'],
        minimum_amount=1, maximum_amount=10_000_000_000, capture_behavior=capture,
        authentication_behavior=authentication, refund_support=refund, partial_refund_support=refund,
        recurring_support=recurring, saved_method_support=recurring, redirect_support=redirect,
        asynchronous_confirmation=asynchronous, expires_after_seconds=900,
        dispute_support=dispute, settlement_model='synthetic_evidence_only',
        simulator_available=enabled, provider_available=False, merchant_eligibility='sandbox_only')


REGISTRY = {
    'card': definition('card', 'Test Card', capture='automatic_or_manual',
        authentication='synthetic_challenge', asynchronous=False, recurring=True, dispute=True),
    'ewallet': definition('ewallet', 'Test E-Wallet', authentication='synthetic_approval'),
    'qr': definition('qr', 'Test QR Reference'),
    'bank_transfer': definition('bank_transfer', 'Test Bank Transfer', refund=False),
    'virtual_account': definition('virtual_account', 'Test Virtual Account', refund=False),
    'bank_redirect': definition('bank_redirect', 'Test Bank Redirect',
        authentication='synthetic_bank_approval', redirect=True),
    'bank_debit': definition('bank_debit', 'Bank Debit (Unavailable)', enabled=False, refund=False),
    'digital_wallet': definition('digital_wallet', 'Digital Wallet (Unavailable)', enabled=False),
}
TERMINAL = {'succeeded', 'failed', 'canceled', 'expired'}
SCENARIOS = {'success', 'declined', 'insufficient_funds', 'expired_card', 'authentication_required',
             'authentication_failure', 'authorization', 'authorization_expiry', 'capture_failure',
             'timeout', 'unknown', 'delayed', 'cancel'}
CARD_ONLY = {'insufficient_funds', 'expired_card', 'authentication_required',
             'authentication_failure', 'authorization', 'authorization_expiry', 'capture_failure'}


class MerchantMethodConfiguration(Base):
    __tablename__ = 'merchant_method_configurations'
    merchant_id: Mapped[str] = mapped_column(ForeignKey('merchants.id'), primary_key=True)
    method_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)


class PaymentAttempt(Base):
    __tablename__ = 'payment_attempts'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey('merchants.id'), index=True)
    payment_intent_id: Mapped[str] = mapped_column(ForeignKey('payment_intents.id'), index=True)
    method_id: Mapped[str] = mapped_column(String(32))
    operation_key: Mapped[str] = mapped_column(String(255))
    request_hash: Mapped[str] = mapped_column(String(64))
    scenario: Mapped[str] = mapped_column(String(32))
    capture_mode: Mapped[str] = mapped_column(String(16), default='automatic')
    status: Mapped[str] = mapped_column(String(32), default='created')
    authentication_status: Mapped[str] = mapped_column(String(24), default='not_required')
    authorization_status: Mapped[str] = mapped_column(String(24), default='not_applicable')
    capture_status: Mapped[str] = mapped_column(String(24), default='not_captured')
    failure_reason: Mapped[str | None] = mapped_column(String(80), nullable=True)
    synthetic_reference: Mapped[str] = mapped_column(String(80), unique=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[object] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint("method_id IN ('card','ewallet','qr','bank_transfer','virtual_account','bank_redirect')", name='ck_attempt_method'),
        CheckConstraint("status IN ('created','requires_action','processing','unconfirmed','requires_capture','succeeded','failed','canceled','expired')", name='ck_attempt_status'),
        CheckConstraint("capture_mode IN ('automatic','manual')", name='ck_attempt_capture_mode'),
        CheckConstraint("capture_status != 'captured' OR status = 'succeeded'", name='ck_attempt_captured_success'),
        UniqueConstraint('merchant_id', 'payment_intent_id', 'operation_key', name='uq_attempt_operation'),
        Index('uq_attempt_success', 'payment_intent_id', unique=True,
              postgresql_where=text("status = 'succeeded'"), sqlite_where=text("status = 'succeeded'")),
    )


class ProviderEventInbox(Base):
    __tablename__ = 'provider_event_inbox'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey('merchants.id'), index=True)
    attempt_id: Mapped[str] = mapped_column(ForeignKey('payment_attempts.id'), index=True)
    provider: Mapped[str] = mapped_column(String(32), default='veltra_simulator')
    event_key: Mapped[str] = mapped_column(String(100))
    payload: Mapped[str] = mapped_column(Text)
    payload_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(32), default='pending')
    reason: Mapped[str | None] = mapped_column(String(80), nullable=True)
    duplicates: Mapped[int] = mapped_column(default=0)
    attempt_count: Mapped[int] = mapped_column(default=0, server_default='0')
    replay_count: Mapped[int] = mapped_column(default=0, server_default='0')
    next_attempt_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    lease_token: Mapped[str | None] = mapped_column(String(36), nullable=True)
    lease_until: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    processed_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=utcnow)
    __table_args__ = (UniqueConstraint('merchant_id', 'provider', 'event_key', name='uq_inbound_event'),
        CheckConstraint("status IN ('pending','leased','retry_scheduled','processed','unmatched','ignored','rejected','dead_lettered')", name='ck_inbox_state'),
        CheckConstraint("status != 'leased' OR (lease_token IS NOT NULL AND lease_until IS NOT NULL)", name='ck_inbox_lease'),
        Index('ix_inbox_due', 'merchant_id', 'status', 'next_attempt_at', 'lease_until'))


class PaymentMethodConsent(Base):
    __tablename__ = 'payment_method_consents'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey('merchants.id'), index=True)
    customer_id: Mapped[str] = mapped_column(ForeignKey('customers.id'), index=True)
    method_id: Mapped[str] = mapped_column(String(32))
    reference: Mapped[str] = mapped_column(String(80), unique=True)
    scope: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=utcnow)


class SubscriptionMethodBinding(Base):
    __tablename__ = 'subscription_method_bindings'
    subscription_id: Mapped[str] = mapped_column(ForeignKey('subscriptions.id'), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(ForeignKey('merchants.id'), index=True)
    consent_id: Mapped[str] = mapped_column(ForeignKey('payment_method_consents.id'))


def recurring_consent(db, merchant, customer, reference):
    row = db.scalar(select(PaymentMethodConsent).where(PaymentMethodConsent.merchant_id == merchant,
        PaymentMethodConsent.customer_id == customer, PaymentMethodConsent.reference == reference,
        PaymentMethodConsent.scope == 'synthetic_recurring'))
    if not row: raise HTTPException(422,'A matching synthetic recurring consent is required')
    if not next(m for m in methods(db,merchant) if m['id']==row.method_id)['enabled']:
        raise HTTPException(422,'Saved synthetic payment method is disabled')
    return row


class StrictInput(BaseModel):
    class Config:
        extra = 'forbid'


class AttemptIn(StrictInput):
    method_id: str = Field(max_length=32)
    scenario: str = Field(default='success', max_length=32)
    capture_mode: Literal['automatic', 'manual'] = 'automatic'


class ActionIn(StrictInput):
    action: Literal['approve', 'fail', 'cancel', 'expire', 'capture', 'recover']


class EventIn(StrictInput):
    provider: Literal['veltra_simulator'] = 'veltra_simulator'
    event_key: str = Field(min_length=1, max_length=100)
    attempt_id: str = Field(min_length=1, max_length=36)
    outcome: Literal['success', 'failed', 'canceled', 'expired', 'unknown']
    amount: conint(strict=True, gt=0, le=10_000_000_000)
    currency: Literal['PHP'] = 'PHP'
    reference: str = Field(min_length=1, max_length=80)


def serialize(row):
    return {c.name: getattr(row, c.name) for c in row.__table__.columns}


def aware(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def methods(db, merchant):
    configured = {r.method_id: r.enabled for r in db.scalars(select(MerchantMethodConfiguration).where(
        MerchantMethodConfiguration.merchant_id == merchant)).all()}
    return [{**value, 'enabled': value['simulator_available'] and configured.get(key, True)}
            for key, value in REGISTRY.items()]


def payment_lock(db, merchant, payment_id):
    # Transaction-local RLS context is lost after durable inbox receipt commits.
    # merchant comes only from the authenticated user or a resolved checkout link.
    set_db_context(db, merchant_id=merchant)
    row = db.scalar(select(PaymentIntent).where(PaymentIntent.id == payment_id,
        PaymentIntent.merchant_id == merchant).with_for_update().execution_options(populate_existing=True))
    if not row: raise HTTPException(404, 'Payment not found')
    if row.livemode: raise HTTPException(409, 'Only synthetic payments are supported')
    return row


def latest(db, payment):
    return db.scalar(select(PaymentAttempt).where(PaymentAttempt.merchant_id == payment.merchant_id,
        PaymentAttempt.payment_intent_id == payment.id).order_by(PaymentAttempt.created_at.desc(), PaymentAttempt.id.desc()))


def require_legacy(db, payment):
    if latest(db, payment):
        raise HTTPException(409, 'Use the payment attempt action endpoint for this payment')


def capabilities(db, payment, capability):
    attempt = db.scalar(select(PaymentAttempt).where(PaymentAttempt.payment_intent_id == payment.id,
        PaymentAttempt.merchant_id == payment.merchant_id, PaymentAttempt.status == 'succeeded'))
    if attempt and not REGISTRY[attempt.method_id][capability]:
        raise HTTPException(409, 'This synthetic payment method does not support this operation')


def transition(db, payment, attempt, status, reason=None):
    attempt.status = status
    attempt.failure_reason = reason
    payment.status = status
    event(db, payment.merchant_id, 'payment_attempt.' + status,
          {'payment_intent_id': payment.id, 'attempt_id': attempt.id, 'method_id': attempt.method_id,
           'authentication_status': attempt.authentication_status,
           'authorization_status': attempt.authorization_status, 'capture_status': attempt.capture_status,
           'reason': reason})


def capture(db, payment, attempt):
    if attempt.status == 'succeeded': return
    if payment.status == 'succeeded': raise HTTPException(409, 'Payment already captured')
    if attempt.method_id == 'card' and attempt.authorization_status != 'authorized':
        raise HTTPException(409, 'A valid authorization is required')
    if attempt.scenario == 'capture_failure':
        attempt.capture_status = 'failed'
        transition(db, payment, attempt, 'failed', 'Simulated capture failed')
        return
    attempt.capture_status = 'captured'
    transition(db, payment, attempt, 'succeeded')
    post_ledger(db, payment.merchant_id, payment.id, 'charge', 'provider_clearing',
                'merchant_payable', payment.amount, payment.currency)
    apply_fee(db, payment)
    event(db, payment.merchant_id, 'payment_intent.succeeded',
          {'payment_intent_id': payment.id, 'amount': payment.amount, 'currency': payment.currency})


def authorize(db, payment, attempt):
    attempt.authorization_status = 'authorized'
    # Simulator duration is an explicit local rule, not a network guarantee.
    attempt.expires_at = utcnow() + timedelta(seconds=900)
    transition(db, payment, attempt, 'requires_capture')
    if attempt.capture_mode == 'automatic': capture(db, payment, attempt)


def expire_if_due(db, payment, attempt):
    if attempt.status not in TERMINAL and aware(attempt.expires_at) <= utcnow():
        if attempt.authentication_status == 'pending': attempt.authentication_status = 'expired'
        if attempt.authorization_status == 'authorized': attempt.authorization_status = 'expired'
        transition(db, payment, attempt, 'expired', 'Synthetic payment window expired')


def start(db, payment, body, key, *, internal_invoice=False):
    if not internal_invoice:
        from backend.app import BillingIdempotency
        if db.scalar(select(BillingIdempotency.id).where(
                BillingIdempotency.merchant_id == payment.merchant_id,
                BillingIdempotency.resource_type == 'payment_intent',
                BillingIdempotency.resource_id == payment.id,
                BillingIdempotency.key.like('invoice-attempt:%'))):
            raise HTTPException(409, 'Pay this invoice through Billing using its current amount due')
    digest = hashlib.sha256(body.json(sort_keys=True).encode()).hexdigest()
    prior = db.scalar(select(PaymentAttempt).where(PaymentAttempt.merchant_id == payment.merchant_id,
        PaymentAttempt.payment_intent_id == payment.id, PaymentAttempt.operation_key == key))
    if prior:
        if prior.request_hash != digest: raise HTTPException(409, 'Attempt key has different details')
        return prior
    active = latest(db, payment)
    if active: expire_if_due(db, payment, active)
    if payment.status == 'succeeded' or (active and active.status not in TERMINAL):
        raise HTTPException(409, 'Recover the existing payment attempt')
    if not active and payment.status != 'requires_payment_method':
        raise HTTPException(409, 'Existing legacy payment must be recovered through its original flow')
    method = next((m for m in methods(db, payment.merchant_id) if m['id'] == body.method_id), None)
    if not method or not method['enabled']: raise HTTPException(422, 'Payment method is unavailable')
    if payment.currency not in method['currencies'] or not method['minimum_amount'] <= payment.amount <= method['maximum_amount']:
        raise HTTPException(422, 'Amount or currency is not eligible')
    if body.scenario not in SCENARIOS or (body.method_id != 'card' and body.scenario in CARD_ONLY):
        raise HTTPException(422, 'Scenario is not supported by this method')
    if body.capture_mode == 'manual' and body.method_id != 'card':
        raise HTTPException(422, 'This method does not support manual capture')
    if not payment.fee_policy: payment.fee_policy, payment.fee_bps = snapshot_policy()
    mode = 'manual' if body.scenario in {'authorization', 'authorization_expiry'} else body.capture_mode
    row = PaymentAttempt(merchant_id=payment.merchant_id, payment_intent_id=payment.id,
        method_id=body.method_id, operation_key=key, request_hash=digest, scenario=body.scenario,
        capture_mode=mode, synthetic_reference='NONPAYABLE-VELTRA-' + uuid4().hex,
        expires_at=utcnow() + timedelta(seconds=900))
    db.add(row); db.flush()
    if body.scenario == 'cancel': transition(db, payment, row, 'canceled')
    elif body.method_id == 'card':
        if body.scenario in {'declined', 'insufficient_funds', 'expired_card'}:
            row.authorization_status = 'declined'
            reason = {'declined':'Simulated issuer decline', 'insufficient_funds':'Simulated insufficient funds',
                      'expired_card':'Simulated expired card'}[body.scenario]
            transition(db, payment, row, 'failed', reason)
        elif body.scenario in {'authentication_required', 'authentication_failure'}:
            row.authentication_status = 'pending'
            transition(db, payment, row, 'requires_action')
        elif body.scenario in {'timeout', 'unknown', 'delayed'}:
            transition(db, payment, row, 'processing' if body.scenario != 'unknown' else 'unconfirmed')
        else: authorize(db, payment, row)
    else:
        row.authentication_status = 'pending' if body.method_id in {'ewallet','bank_redirect'} else 'not_required'
        transition(db, payment, row, 'requires_action' if row.authentication_status == 'pending' else 'processing')
    return row


def process_event(db, payment, attempt, inbox):
    if inbox.status != 'pending': return
    if len(inbox.payload.encode()) > 4096: raise ValueError('Persisted event exceeds schema limit')
    body = EventIn.parse_raw(inbox.payload)
    if (inbox.merchant_id != payment.merchant_id or attempt.merchant_id != payment.merchant_id
            or attempt.payment_intent_id != payment.id or body.attempt_id != attempt.id
            or inbox.provider != body.provider
            or hashlib.sha256(body.json(sort_keys=True).encode()).hexdigest() != inbox.payload_hash):
        raise ValueError('Invalid persisted event mapping')
    expire_if_due(db, payment, attempt)
    if body.amount != payment.amount or body.currency != payment.currency or body.reference != attempt.synthetic_reference:
        inbox.status, inbox.reason = 'unmatched', 'Amount, currency or reference did not match'
    elif attempt.status in TERMINAL:
        inbox.status, inbox.reason = 'ignored', 'Payment attempt already has a final outcome'
    elif body.outcome == 'unknown':
        transition(db, payment, attempt, 'unconfirmed')
        inbox.status = 'processed'
    elif body.outcome in {'failed', 'canceled', 'expired'}:
        if attempt.authentication_status == 'pending': attempt.authentication_status = 'failed' if body.outcome == 'failed' else body.outcome
        if attempt.authorization_status == 'authorized': attempt.authorization_status = 'released' if body.outcome != 'expired' else 'expired'
        transition(db, payment, attempt, body.outcome, 'Simulated provider reported ' + body.outcome)
        inbox.status = 'processed'
    elif attempt.method_id == 'card' and attempt.authentication_status == 'pending':
        inbox.status, inbox.reason = 'rejected', 'Customer authentication has not completed'
    else:
        if attempt.authentication_status == 'pending': attempt.authentication_status = 'approved'
        if attempt.method_id == 'card': authorize(db, payment, attempt)
        else: capture(db, payment, attempt)
        inbox.status = 'processed'
    event(db, payment.merchant_id, 'provider_event.' + inbox.status,
          {'payment_intent_id': payment.id, 'attempt_id': attempt.id, 'inbox_id': inbox.id, 'reason': inbox.reason})


def receive(db, payment, attempt, body, *, defer=False):
    # Event identifiers belong to the provider/tenant, not just one payment.
    # Serialize claims across different payment locks as well as same-attempt retries.
    db.scalar(select(Merchant).where(Merchant.id == payment.merchant_id).with_for_update(key_share=True))
    digest = hashlib.sha256(body.json(sort_keys=True).encode()).hexdigest()
    prior = db.scalar(select(ProviderEventInbox).where(ProviderEventInbox.merchant_id == payment.merchant_id,
        ProviderEventInbox.provider == body.provider, ProviderEventInbox.event_key == body.event_key))
    if prior:
        if prior.payload_hash != digest: raise HTTPException(409, 'Event identifier has conflicting content')
        prior.duplicates += 1
        db.commit()
        if defer: return prior
        # Retry pending inbox work after an interrupted processing transaction.
        payment = payment_lock(db, payment.merchant_id, payment.id)
        attempt = db.get(PaymentAttempt, attempt.id, populate_existing=True)
        prior = db.scalar(select(ProviderEventInbox).where(ProviderEventInbox.id == prior.id,
            ProviderEventInbox.merchant_id == payment.merchant_id).with_for_update().execution_options(populate_existing=True))
        process_event(db, payment, attempt, prior)
        db.commit()
        return prior
    inbox = ProviderEventInbox(merchant_id=payment.merchant_id, attempt_id=attempt.id,
        event_key=body.event_key, provider=body.provider, payload=body.json(sort_keys=True), payload_hash=digest)
    db.add(inbox)
    # Durable receipt is independent of application processing; pending rows can be replayed.
    db.commit()
    if defer: return inbox
    payment = payment_lock(db, payment.merchant_id, payment.id)
    attempt = db.get(PaymentAttempt, attempt.id, populate_existing=True)
    inbox = db.scalar(select(ProviderEventInbox).where(ProviderEventInbox.id == inbox.id,
        ProviderEventInbox.merchant_id == payment.merchant_id).with_for_update().execution_options(populate_existing=True))
    process_event(db, payment, attempt, inbox)
    db.commit()
    return inbox


def perform(db, payment, attempt, action):
    expire_if_due(db, payment, attempt)
    if attempt.status in TERMINAL: return attempt
    if action == 'approve' and attempt.authentication_status == 'approved' and attempt.status == 'requires_capture':
        return attempt
    if action == 'capture':
        if attempt.method_id != 'card' or attempt.status != 'requires_capture':
            raise HTTPException(409, 'No eligible authorization to capture')
        capture(db, payment, attempt)
    elif action == 'expire':
        if attempt.authentication_status == 'pending': attempt.authentication_status = 'expired'
        if attempt.authorization_status == 'authorized': attempt.authorization_status = 'expired'
        transition(db, payment, attempt, 'expired', 'Explicit synthetic expiry')
    elif action == 'cancel':
        if attempt.authorization_status == 'authorized': attempt.authorization_status = 'released'
        if attempt.authentication_status == 'pending': attempt.authentication_status = 'canceled'
        transition(db, payment, attempt, 'canceled')
    elif attempt.method_id == 'card' and attempt.authentication_status == 'pending':
        if action not in {'approve', 'fail'}: raise HTTPException(409, 'Complete synthetic authentication first')
        attempt.authentication_status = 'approved' if action == 'approve' and attempt.scenario != 'authentication_failure' else 'failed'
        event(db, payment.merchant_id, 'payment_authentication.' + attempt.authentication_status,
              {'payment_intent_id':payment.id,'attempt_id':attempt.id})
        if attempt.authentication_status == 'failed': transition(db, payment, attempt, 'failed', 'Synthetic authentication failed')
        else: authorize(db, payment, attempt)
    else:
        if action == 'approve' and attempt.method_id in {'card','qr','bank_transfer','virtual_account'}:
            raise HTTPException(409, 'This method requires simulated confirmation, not approval')
        if action == 'recover' and attempt.method_id == 'card' and attempt.status not in {'processing','unconfirmed'}:
            raise HTTPException(409, 'No uncertain outcome to recover')
        outcome = 'failed' if action == 'fail' or attempt.scenario == 'declined' else 'success'
        body = EventIn(event_key='action:' + attempt.id + ':' + action, attempt_id=attempt.id,
            outcome=outcome, amount=payment.amount, reference=attempt.synthetic_reference)
        receive(db, payment, attempt, body)
    return attempt


def checkout_scope(db, link_id, lock=False):
    set_db_context(db, public_checkout=True)
    link = db.get(PaymentLink, link_id)
    if not link: raise HTTPException(404, 'Checkout unavailable')
    set_db_context(db, public_checkout=False, merchant_id=link.merchant_id)
    if lock:
        link = db.scalar(select(PaymentLink).where(PaymentLink.id == link_id).with_for_update().execution_options(populate_existing=True))
    return link


def checkout_start(db, link_id, body, key):
    link = checkout_scope(db, link_id, True)
    if not link.active or link_expired(link): raise HTTPException(404, 'Checkout unavailable')
    if link.payment_intent_id: payment = payment_lock(db, link.merchant_id, link.payment_intent_id)
    else:
        payment = PaymentIntent(merchant_id=link.merchant_id, amount=link.amount, currency=link.currency,
            description=link.description, livemode=False)
        db.add(payment); db.flush()
        link.payment_intent_id = payment.id
    start(db, payment, body, key)
    db.commit()
    return payment


@router.get('/v1/payment_methods')
def list_methods(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return methods(db, user.merchant_id)


class ConfigurationIn(StrictInput):
    enabled: StrictBool


@router.put('/v1/payment_methods/{method_id}')
def configure(method_id: str, body: ConfigurationIn, user: User = Depends(owner), db: Session = Depends(get_db)):
    # Shared merchant lock serializes first-write upserts and eligibility changes.
    db.scalar(select(Merchant).where(Merchant.id == user.merchant_id).with_for_update(key_share=True))
    if method_id not in REGISTRY or not REGISTRY[method_id]['simulator_available']:
        raise HTTPException(422, 'Only implemented synthetic methods can be configured')
    row = db.get(MerchantMethodConfiguration, (user.merchant_id, method_id))
    before = row.enabled if row else True
    if not row: row = MerchantMethodConfiguration(merchant_id=user.merchant_id, method_id=method_id)
    row.enabled = body.enabled
    db.add(row)
    event(db, user.merchant_id, 'payment_method.configuration_changed',
          {'method_id':method_id,'before':before,'enabled':body.enabled,'actor_id':user.id})
    db.commit()
    return {'method_id':method_id,'enabled':row.enabled,'provider_available':False}


@router.post('/v1/payment_intents/{payment_id}/attempts', status_code=201)
def create_attempt(payment_id: str, body: AttemptIn,
        key: str = Header(alias='Idempotency-Key', min_length=1, max_length=255),
        user: User = Depends(current_user), db: Session = Depends(get_db)):
    payment = payment_lock(db, user.merchant_id, payment_id)
    row = start(db, payment, body, key)
    db.commit()
    return serialize(row)


@router.get('/v1/payment_intents/{payment_id}/attempts')
def attempts(payment_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    payment_lock(db, user.merchant_id, payment_id)
    return [serialize(row) for row in db.scalars(select(PaymentAttempt).where(
        PaymentAttempt.merchant_id == user.merchant_id, PaymentAttempt.payment_intent_id == payment_id)
        .order_by(PaymentAttempt.created_at)).all()]


@router.post('/v1/payment_intents/{payment_id}/attempts/{attempt_id}/actions')
def action(payment_id: str, attempt_id: str, body: ActionIn,
           user: User = Depends(current_user), db: Session = Depends(get_db)):
    payment = payment_lock(db, user.merchant_id, payment_id)
    row = db.scalar(select(PaymentAttempt).where(PaymentAttempt.id == attempt_id,
        PaymentAttempt.payment_intent_id == payment.id, PaymentAttempt.merchant_id == user.merchant_id))
    if not row: raise HTTPException(404, 'Attempt not found')
    perform(db, payment, row, body.action)
    db.commit()
    return serialize(row)


@router.get('/v1/checkout/{link_id}/methods')
def checkout_methods(link_id: str, db: Session = Depends(get_db)):
    link = checkout_scope(db, link_id)
    if not link.active or link_expired(link): raise HTTPException(404, 'Checkout unavailable')
    return [m for m in methods(db, link.merchant_id) if m['enabled'] and
            m['minimum_amount'] <= link.amount <= m['maximum_amount'] and link.currency in m['currencies']]


@router.get('/v1/checkout/{link_id}/state')
def checkout_state(link_id: str, db: Session = Depends(get_db)):
    link = checkout_scope(db, link_id)
    if not link.payment_intent_id: return {'status':'requires_payment_method','attempt':None}
    payment = payment_lock(db, link.merchant_id, link.payment_intent_id)
    row = latest(db, payment)
    if row: expire_if_due(db, payment, row)
    db.commit()
    # Operation keys, event payloads and tenant identifiers are never public.
    return {'status':payment.status, 'attempt':None if not row else {
        k:v for k,v in serialize(row).items() if k in {'method_id','status','authentication_status',
        'authorization_status','capture_status','failure_reason','synthetic_reference','expires_at'}},
        'livemode':False}


@router.get('/checkout/{link_id}/test-bank', response_class=HTMLResponse)
def test_bank_page(link_id: str, db: Session = Depends(get_db)):
    link = checkout_scope(db,link_id)
    if not link.active or link_expired(link): raise HTTPException(404,'Checkout unavailable')
    payment = payment_lock(db,link.merchant_id,link.payment_intent_id)
    attempt = latest(db,payment)
    if not attempt or attempt.method_id != 'bank_redirect': raise HTTPException(404,'No bank redirect attempt')
    return (UI_DIR/'test-bank.html').read_text(encoding='utf-8')


@router.post('/v1/checkout/{link_id}/actions')
def checkout_action(link_id: str, body: ActionIn, db: Session = Depends(get_db)):
    link = checkout_scope(db, link_id, True)
    if not link.active or link_expired(link): raise HTTPException(404, 'Checkout unavailable')
    if body.action == 'capture': raise HTTPException(403, 'Capture requires merchant authorization')
    payment = payment_lock(db, link.merchant_id, link.payment_intent_id)
    row = latest(db, payment)
    if not row: raise HTTPException(404, 'No synthetic attempt')
    perform(db, payment, row, body.action)
    db.commit()
    return {'status':payment.status,'livemode':False}


@router.post('/v1/simulator/events', status_code=202)
async def inbound(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    secret = os.getenv('VELTRA_SIMULATOR_EVENT_SECRET')
    if not secret: raise HTTPException(503, 'Signed simulator inbox is not configured')
    raw = await request.body()
    if len(raw) > 4096: raise HTTPException(413, 'Event is too large')
    timestamp = request.headers.get('X-Veltra-Timestamp','')
    signature = request.headers.get('X-Veltra-Signature','')
    from backend.provider_adapter import adapter_for
    if not adapter_for().verify_event(raw, timestamp, signature, secret, utcnow().timestamp()):
        raise HTTPException(401, 'Invalid simulator signature or timestamp')
    try: body = adapter_for().map_event(raw)
    except ValueError: raise HTTPException(422, 'Invalid synthetic event schema')
    row = db.scalar(select(PaymentAttempt).where(PaymentAttempt.id == body.attempt_id,
        PaymentAttempt.merchant_id == user.merchant_id))
    if not row: raise HTTPException(404, 'Attempt not found')
    payment = payment_lock(db, user.merchant_id, row.payment_intent_id)
    row = db.get(PaymentAttempt, row.id, populate_existing=True)
    inbox = receive(db, payment, row, body, defer=os.getenv('VELTRA_INBOX_DEFER_PROCESSING') == '1')
    return {'id':inbox.id,'status':inbox.status,'duplicates':inbox.duplicates,'reason':inbox.reason}


@router.post('/v1/simulator/events/{inbox_id}/retry')
def retry_event(inbox_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.inbox_worker import replay
    owner(user)
    inbox = db.scalar(select(ProviderEventInbox).where(ProviderEventInbox.id == inbox_id,
        ProviderEventInbox.merchant_id == user.merchant_id))
    if not inbox: raise HTTPException(404, 'Event not found')
    if inbox.status == 'dead_lettered': return replay(db, user.merchant_id, inbox_id, user.id)
    attempt = db.get(PaymentAttempt, inbox.attempt_id)
    payment = payment_lock(db, user.merchant_id, attempt.payment_intent_id)
    attempt = db.get(PaymentAttempt, attempt.id, populate_existing=True)
    inbox = db.scalar(select(ProviderEventInbox).where(ProviderEventInbox.id == inbox.id,
        ProviderEventInbox.merchant_id == user.merchant_id).with_for_update().execution_options(populate_existing=True))
    if inbox.status == 'pending':
        event(db, user.merchant_id, 'provider_event.manual_retry', {'inbox_id':inbox.id,'actor_id':user.id})
    process_event(db, payment, attempt, inbox)
    db.commit()
    return {'status':inbox.status,'reason':inbox.reason}


@router.get('/v1/payment_methods/report')
def method_report(user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.app import Refund, Dispute, SettlementRow
    from backend.connect_api import ConnectAllocation, ConnectCompensation, ConnectPayout
    rows = db.scalars(select(PaymentAttempt).where(PaymentAttempt.merchant_id == user.merchant_id)).all()
    inbox = db.scalars(select(ProviderEventInbox).where(ProviderEventInbox.merchant_id == user.merchant_id)).all()
    payments = {p.id:p for p in db.scalars(select(PaymentIntent).where(PaymentIntent.merchant_id == user.merchant_id)).all()}
    refunds = db.scalars(select(Refund).where(Refund.merchant_id==user.merchant_id,Refund.status=='succeeded')).all()
    disputes = db.scalars(select(Dispute).where(Dispute.merchant_id==user.merchant_id)).all()
    allocations = db.scalars(select(ConnectAllocation).where(ConnectAllocation.merchant_id==user.merchant_id)).all()
    compensations = db.scalars(select(ConnectCompensation).where(ConnectCompensation.merchant_id==user.merchant_id)).all()
    settlements = db.scalars(select(SettlementRow).where(SettlementRow.merchant_id==user.merchant_id,SettlementRow.status=='matched')).all()
    payouts = db.scalars(select(ConnectPayout).where(ConnectPayout.merchant_id==user.merchant_id)).all()
    captured_ids = {key:{r.payment_intent_id for r in rows if r.method_id==key and r.status=='succeeded'} for key in REGISTRY}
    return {'livemode':False,'funds_collected':False,'success_rate_basis':'successful_attempts / recorded_attempts',
        'methods':[{'method_id':key,'display_name':value['display_name'],
            'attempts':sum(r.method_id==key for r in rows),
            'successful_attempts':sum(r.method_id==key and r.status=='succeeded' for r in rows),
            'success_rate':(sum(r.method_id==key and r.status=='succeeded' for r in rows)/sum(r.method_id==key for r in rows)) if any(r.method_id==key for r in rows) else None,
            'captured_amount':sum(payments[r.payment_intent_id].amount for r in rows if r.method_id==key and r.capture_status=='captured'),
            'authorized_amount':sum(payments[r.payment_intent_id].amount for r in rows if r.method_id==key and r.status=='requires_capture'),
            'pending_amount':sum(payments[r.payment_intent_id].amount for r in rows if r.method_id==key and r.status in {'processing','unconfirmed','requires_action'}),
            'platform_fee_revenue':sum(a.platform_fee for a in allocations if a.payment_intent_id in captured_ids[key]),
            'merchant_allocation':sum(a.seller_amount for a in allocations if a.payment_intent_id in captured_ids[key]),
            'refunded_amount':sum(r.amount for r in refunds if r.payment_intent_id in captured_ids[key]),
            'dispute_amount':sum(r.amount for r in disputes if r.payment_intent_id in captured_ids[key]),
            'settlement_evidence':[{'row_id':r.id,'amount':r.amount,'simulated':True} for r in settlements if r.payment_intent_id in captured_ids[key]]}
            for key,value in REGISTRY.items() if value['simulator_available']],
        'unmatched_transfers':sum(r.status=='unmatched' for r in inbox),
        'duplicate_notifications':sum(r.duplicates for r in inbox),
        'provider_event_failures':sum(r.status=='rejected' for r in inbox),
        'pending_events':sum(r.status=='pending' for r in inbox),
        'refunded_platform_fees':sum(c.platform_fee for c in compensations),
        'payout_evidence':[{'payout_id':p.id,'amount':p.amount,'simulated':True} for p in payouts],
        'payout_attribution':'connected account; not attributable to an individual payment method',
        'provider_costs':None,'net_profit':None}


class ConsentIn(StrictInput):
    customer_id: str = Field(max_length=36)
    method_id: Literal['card'] = 'card'
    scope: Literal['future_customer_initiated', 'synthetic_recurring']
    consent: Literal[True]


@router.post('/v1/payment_method_consents', status_code=201)
def save_consent(body: ConsentIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.app import Customer
    if not db.scalar(select(Customer).where(Customer.id == body.customer_id, Customer.merchant_id == user.merchant_id)):
        raise HTTPException(404, 'Customer not found')
    if not next(m for m in methods(db,user.merchant_id) if m['id']==body.method_id)['enabled']:
        raise HTTPException(422,'Method is disabled')
    row = PaymentMethodConsent(merchant_id=user.merchant_id, customer_id=body.customer_id,
        method_id=body.method_id, scope=body.scope, reference='syn_saved_' + uuid4().hex)
    db.add(row); db.flush()
    event(db,user.merchant_id,'payment_method.synthetic_consent_recorded',{'consent_id':row.id,'scope':row.scope,'actor_id':user.id})
    db.commit()
    return {**serialize(row),'actual_mandate':False,'livemode':False}


@router.get('/payment-methods', response_class=HTMLResponse)
def settings_page():
    return (UI_DIR / 'payment-methods.html').read_text(encoding='utf-8')


def method_answer(db, user, body):
    """Read-only answers from authorized attempt evidence; never infer provider causes."""
    q = body.question.casefold()
    if any(w in q for w in ['forecast','predict','next month','next week']): return None
    method_question = any(w in q for w in ['wallet','qr payment','bank transfer','card payment','payment method',
        'still processing', 'confirmation arrive', 'confirmation arrived', 'awaiting confirmation'])
    if not method_question: return None
    facts, unknowns = [], []
    if body.context:
        if body.context.type != 'payment': return None
        payment = db.scalar(select(PaymentIntent).where(PaymentIntent.id == body.context.id,
            PaymentIntent.merchant_id == user.merchant_id))
        if not payment: raise HTTPException(404,'Payment not found')
        attempt = latest(db,payment)
        if not attempt: return None
        label = REGISTRY[attempt.method_id]['display_name']
        state = {'succeeded':'captured','failed':'failed','processing':'waiting for confirmation',
            'unconfirmed':'unconfirmed','requires_action':'waiting for test approval',
            'requires_capture':'authorized and waiting for merchant capture','expired':'expired',
            'canceled':'canceled'}.get(attempt.status,'being prepared')
        answer = f'The {label.lower()} is {state}.'
        notifications = db.scalars(select(ProviderEventInbox).where(ProviderEventInbox.merchant_id == user.merchant_id,
            ProviderEventInbox.attempt_id == attempt.id).order_by(ProviderEventInbox.created_at.desc())).all()
        if notifications:
            notification = notifications[0]
            if notification.status in {'pending', 'leased', 'retry_scheduled'}:
                answer += ' A test confirmation arrived and is awaiting processing.'
            elif notification.status == 'dead_lettered':
                answer += ' A test confirmation arrived but could not be processed. Ask the merchant to review it.'
            elif notification.status == 'unmatched':
                answer += ' An incoming test confirmation did not match the payment details.'
            else:
                answer += ' A test confirmation was received and reviewed against the recorded payment.'
        else:
            answer += ' No incoming test confirmation is recorded for this attempt.'
        if attempt.failure_reason: answer += ' ' + attempt.failure_reason + '.'
        elif attempt.status != 'succeeded': unknowns.append('No final external provider outcome is established.')
        if attempt.method_id in {'bank_transfer','virtual_account'} and attempt.status not in TERMINAL:
            unmatched = db.scalar(select(ProviderEventInbox).where(ProviderEventInbox.merchant_id == user.merchant_id,
                ProviderEventInbox.attempt_id == attempt.id, ProviderEventInbox.status == 'unmatched'))
            answer += ' An incoming test amount or reference did not match.' if unmatched else ' No matching successful incoming confirmation is recorded.'
        facts = [{'type':'payment','id':payment.id,'reference':'payment:'+payment.id,
            'status':payment.status,'source_table':'payment_attempts','merchant_id':user.merchant_id,
            'url':'/payments?payment='+payment.id,'method':label,'authentication':attempt.authentication_status,
            'authorization':attempt.authorization_status,'capture':attempt.capture_status}]
    elif any(w in q for w in ['success rate','highest','by method','which payment']):
        report = method_report(user=user,db=db)
        observed = [r for r in report['methods'] if r['attempts']]
        observed.sort(key=lambda r:r['successful_attempts']/r['attempts'],reverse=True)
        answer = ('Recorded synthetic success rates: ' + '; '.join(
            f"{r['display_name']}: {r['successful_attempts']} of {r['attempts']} attempts ({r['successful_attempts']/r['attempts']:.0%})"
            for r in observed) + '.') if observed else 'No synthetic method attempts are recorded yet.'
        facts = [{'type':'method_summary','id':r['method_id'],'reference':'method:'+r['method_id'],
            'status':'recorded','source_table':'payment_attempts','merchant_id':user.merchant_id,
            'url':'/payment-methods',**r} for r in observed]
    else:
        answer = 'Select the payment in Payments so I can inspect its recorded method and confirmation evidence.'
        unknowns = ['No payment was selected; I cannot establish its outcome.']
    answer += ' These are synthetic records; no real money was moved.'
    return {'answer':answer,'presentation':{'state':'ANSWER_AVAILABLE','answer':answer,'explanation':None},
        'intent':{'name':'payment_method_evidence'},'scope':'authenticated merchant','summary':None,
        'provider':'local_deterministic','source':'authenticated merchant database evidence',
        'external_data_shared':False,'computed_at':utcnow(),'timezone':body.timezone,'period':'all time',
        'facts':facts,'unknowns':unknowns,'rule_results':[],'recommendations':['Inspect the recorded payment details.'],
        'relationships':[],'prediction':None,'read_only':True,'livemode':False,
        'claims':[{'classification':'FACT','reference':f['reference']} for f in facts],
        'constraints':['No actions were executed.']}


class RefundResolutionIn(StrictInput):
    outcome: Literal['success', 'failure']


@router.post('/v1/payment_intents/{payment_id}/refunds/{refund_id}/resolve')
def resolve_refund(payment_id: str, refund_id: str, body: RefundResolutionIn,
                   user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.app import Refund
    from backend.connect_api import compensate_refund
    payment = payment_lock(db, user.merchant_id, payment_id)
    refund = db.scalar(select(Refund).where(Refund.id == refund_id, Refund.merchant_id == user.merchant_id,
        Refund.payment_intent_id == payment.id).execution_options(populate_existing=True))
    if not refund: raise HTTPException(404,'Refund not found')
    if refund.status != 'pending': return serialize(refund)
    capabilities(db,payment,'refund_support')
    refund.status = 'succeeded' if body.outcome == 'success' else 'failed'
    if refund.status == 'succeeded':
        post_ledger(db,payment.merchant_id,refund.id,'refund','merchant_payable','provider_clearing',refund.amount,payment.currency)
        compensate_refund(db,payment,refund,user)
    event(db,payment.merchant_id,'refund.'+refund.status,{'payment_intent_id':payment.id,'refund_id':refund.id,'amount':refund.amount})
    db.commit()
    return serialize(refund)

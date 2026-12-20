"""Deterministic sandbox billing services using integer minor units."""
from __future__ import annotations

import hashlib
import json
from calendar import monthrange
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import (BillingIdempotency, Customer, Invoice, InvoiceLineItem,
                         PaymentIntent, Price, Product, SandboxClock,
                         Subscription, event, post_ledger, utcnow)


def aware(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def add_period(value: datetime, interval: str) -> datetime:
    value = aware(value)
    if interval == "monthly":
        month_index = value.year * 12 + value.month - 1 + 1
        year, month = divmod(month_index, 12)
        month += 1
        day = min(value.day, monthrange(year, month)[1])
        return value.replace(year=year, month=month, day=day)
    if interval == "yearly":
        year = value.year + 1
        day = min(value.day, monthrange(year, value.month)[1])
        return value.replace(year=year, day=day)
    raise ValueError("Only monthly and yearly prices have billing periods")


def get_clock(db: Session, merchant_id: str) -> SandboxClock:
    clock = db.get(SandboxClock, merchant_id)
    if clock is None:
        clock = SandboxClock(merchant_id=merchant_id, current_time=utcnow())
        db.add(clock)
        db.flush()
    return clock


def create_invoice(db: Session, *, merchant_id: str, customer: Customer,
                   lines: list[tuple[Price, int]], subscription_id: str | None = None,
                   period_start: datetime | None = None, period_end: datetime | None = None,
                   due_at: datetime | None = None) -> Invoice:
    subtotal = sum(price.unit_amount * quantity for price, quantity in lines)
    if subtotal <= 0 or subtotal > 100_000_000_00:
        raise ValueError("Invoice total is outside the supported sandbox range")
    invoice = Invoice(
        merchant_id=merchant_id,
        customer_id=customer.id,
        subscription_id=subscription_id,
        invoice_number="INV-" + uuid4().hex[:12].upper(),
        status="open",
        currency="PHP",
        subtotal=subtotal,
        total=subtotal,
        period_start=period_start,
        period_end=period_end,
        due_at=due_at,
    )
    db.add(invoice)
    db.flush()
    for price, quantity in lines:
        product = db.get(Product, price.product_id)
        if not product or product.merchant_id != merchant_id:
            raise ValueError("Price is not available to this merchant")
        db.add(InvoiceLineItem(
            merchant_id=merchant_id,
            invoice_id=invoice.id,
            price_id=price.id,
            description=product.name,
            quantity=quantity,
            unit_amount=price.unit_amount,
            amount=price.unit_amount * quantity,
        ))
    db.flush()
    event(db, merchant_id, "invoice.created", {
        "invoice_id": invoice.id, "amount_due": invoice.total,
        "currency": invoice.currency, "subscription_id": subscription_id,
    })
    return invoice


def _retry_at(now: datetime, attempt: int) -> datetime:
    return now + timedelta(days=min(2 ** max(0, attempt - 1), 30))


def attempt_invoice_payment(db: Session, invoice: Invoice, payment_token: str,
                            now: datetime) -> Invoice:
    if payment_token not in {"tok_success", "tok_declined"}:
        raise ValueError("Billing accepts only tok_success or tok_declined scenarios")
    if invoice.status == "paid":
        return invoice
    if invoice.status not in {"open", "past_due"}:
        raise ValueError(f"Invoice cannot be paid in {invoice.status} state")
    from backend.credit_notes import balance
    amount_due = balance(db, invoice)['amount_due']
    if amount_due <= 0:
        raise ValueError('Invoice has no remaining amount due')

    attempt_number = invoice.attempt_count + 1
    request_key = f"invoice-attempt:{invoice.id}:{attempt_number}"
    request_hash = hashlib.sha256(json.dumps({
        "invoice_id": invoice.id,
        "attempt": attempt_number,
        "payment_token": payment_token,
    }, sort_keys=True).encode()).hexdigest()
    prior = db.scalar(select(BillingIdempotency).where(
        BillingIdempotency.merchant_id == invoice.merchant_id,
        BillingIdempotency.key == request_key,
    ))
    if prior:
        if prior.request_hash != request_hash:
            raise ValueError("Billing retry idempotency conflict")
        invoice.payment_intent_id = prior.resource_id
        return invoice

    payment = PaymentIntent(
        merchant_id=invoice.merchant_id,
        amount=amount_due,
        currency=invoice.currency,
        description=f"Invoice {invoice.invoice_number}",
        livemode=False,
    )
    db.add(payment)
    db.flush()
    invoice.attempt_count = attempt_number
    invoice.payment_intent_id = payment.id
    db.add(BillingIdempotency(
        merchant_id=invoice.merchant_id,
        key=request_key,
        request_hash=request_hash,
        resource_type="payment_intent",
        resource_id=payment.id,
    ))
    event(db, invoice.merchant_id, "payment_intent.created", {
        "payment_intent_id": payment.id, "amount": payment.amount,
        "currency": payment.currency, "invoice_id": invoice.id,
    })
    method_attempt = None
    if invoice.subscription_id:
        from backend.payment_methods import (SubscriptionMethodBinding, PaymentMethodConsent,
            recurring_consent, start, AttemptIn)
        binding = db.get(SubscriptionMethodBinding,invoice.subscription_id)
        if binding:
            consent = db.get(PaymentMethodConsent,binding.consent_id)
            recurring_consent(db,invoice.merchant_id,invoice.customer_id,consent.reference)
            method_attempt = start(db,payment,AttemptIn(method_id=consent.method_id,
                scenario='success' if payment_token=='tok_success' else 'declined'),request_key, internal_invoice=True)
            event(db,invoice.merchant_id,'payment_attempt.synthetic_recurring',{
                'payment_intent_id':payment.id,'attempt_id':method_attempt.id,
                'consent_id':consent.id,'transaction_initiator':'merchant','actual_mandate':False})
    if payment_token == "tok_success":
        payment.status = "succeeded"
        invoice.status = "paid"
        invoice.paid_at = now
        invoice.next_payment_attempt_at = None
        if method_attempt is None:
            post_ledger(db, invoice.merchant_id, payment.id, "charge", "provider_clearing",
                        "merchant_payable", payment.amount, payment.currency)
            event(db, invoice.merchant_id, "payment_intent.succeeded", {
                "payment_intent_id": payment.id, "amount": payment.amount,
                "currency": payment.currency, "invoice_id": invoice.id,
            })
        event(db, invoice.merchant_id, "invoice.paid", {
            "invoice_id": invoice.id, "amount_paid": payment.amount,
            "currency": invoice.currency,
        })
        if invoice.subscription_id:
            subscription = db.get(Subscription, invoice.subscription_id)
            if subscription and subscription.status == "past_due":
                subscription.status = "active"
                subscription.next_payment_attempt_at = None
    else:
        payment.status = "failed"
        invoice.status = "open"
        invoice.next_payment_attempt_at = _retry_at(now, attempt_number)
        event(db, invoice.merchant_id, "payment_intent.payment_failed", {
            "payment_intent_id": payment.id, "invoice_id": invoice.id,
        })
        event(db, invoice.merchant_id, "invoice.payment_failed", {
            "invoice_id": invoice.id, "attempt": attempt_number,
            "next_payment_attempt_at": invoice.next_payment_attempt_at.isoformat(),
        })
        if invoice.subscription_id:
            subscription = db.get(Subscription, invoice.subscription_id)
            if subscription and subscription.status != "canceled":
                subscription.status = "past_due"
                subscription.next_payment_attempt_at = invoice.next_payment_attempt_at
    db.flush()
    return invoice


def process_due_subscriptions(db: Session, merchant_id: str, now: datetime) -> int:
    now = aware(now)
    subscriptions = db.scalars(select(Subscription).where(
        Subscription.merchant_id == merchant_id,
        Subscription.status.in_(["active", "past_due"]),
    ).order_by(Subscription.current_period_end).with_for_update()).all()
    created_or_retried = 0
    for subscription in subscriptions:
        period_end = aware(subscription.current_period_end)
        # Scheduled cancellation takes precedence over collecting overdue invoices.
        # Keep the unpaid invoice as history, but do not automatically retry it
        # after the subscription's effective cancellation boundary.
        if subscription.cancel_at_period_end and period_end <= now:
            from backend.subscription_changes import cancel_pending_change
            cancel_pending_change(db, subscription, now, 'subscription_canceled')
            subscription.status = "canceled"
            subscription.canceled_at = period_end
            subscription.next_payment_attempt_at = None
            event(db, merchant_id, "customer.subscription.canceled", {"subscription_id": subscription.id})
            continue
        if subscription.status == "past_due":
            retry_at = aware(subscription.next_payment_attempt_at) if subscription.next_payment_attempt_at else None
            if retry_at is None or retry_at > now:
                continue
            invoice = db.scalar(select(Invoice).where(
                Invoice.subscription_id == subscription.id,
                Invoice.status == "open",
            ).order_by(Invoice.period_start.desc()).with_for_update())
            if invoice:
                attempt_invoice_payment(db, invoice, "tok_success" if subscription.payment_outcome == "success" else "tok_declined", now)
                created_or_retried += 1
            continue

        while period_end <= now and subscription.status == "active":
            period_start = period_end
            from backend.subscription_changes import apply_pending_change
            apply_pending_change(db, subscription, period_start, now)
            price = db.scalar(select(Price).where(
                Price.id == subscription.price_id,
                Price.merchant_id == merchant_id,
                Price.active.is_(True),
            ))
            if not price:
                subscription.status = "past_due"
                break
            new_end = add_period(period_start, price.interval)
            subscription.current_period_start = period_start
            subscription.current_period_end = new_end
            invoice = create_invoice(
                db, merchant_id=merchant_id,
                customer=db.get(Customer, subscription.customer_id),
                lines=[(price, 1)], subscription_id=subscription.id,
                period_start=period_start, period_end=new_end, due_at=period_start,
            )
            attempt_invoice_payment(db, invoice,
                                    "tok_success" if subscription.payment_outcome == "success" else "tok_declined",
                                    now)
            created_or_retried += 1
            period_end = new_end
    return created_or_retried

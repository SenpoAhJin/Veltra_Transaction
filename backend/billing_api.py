"""Sandbox billing API routes."""
from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
from datetime import timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import (
    BillingIdempotency, ClockAdvanceIn, Customer, Invoice, InvoiceIn, InvoiceLineItem,
    Price, PriceIn, Product, ProductIn, SandboxClock, Subscription,
    SubscriptionCancelIn, SubscriptionIn, SubscriptionScenarioIn, User, event,
    get_db, set_db_context, current_user,
)
from backend.billing import add_period, attempt_invoice_payment, create_invoice, get_clock, process_due_subscriptions, aware
from backend.subscription_changes import (SubscriptionChange, pending_change, eligible_price,
    change_output, cancel_pending_change)

router = APIRouter(prefix="/v1")


def _hash(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def _cached(db: Session, merchant_id: str, key: str, request_hash: str,
            resource_type: str):
    record = db.scalar(select(BillingIdempotency).where(
        BillingIdempotency.merchant_id == merchant_id,
        BillingIdempotency.key == f"api:{key}",
    ))
    if not record:
        return None
    if not hmac.compare_digest(record.request_hash, request_hash) or record.resource_type != resource_type:
        raise HTTPException(409, "Billing idempotency key was already used with a different request")
    if resource_type in {"invoice", "invoice_payment"}:
        return db.get(Invoice, record.resource_id)
    if resource_type == "subscription":
        return db.get(Subscription, record.resource_id)
    if resource_type == "subscription_change":
        return db.get(SubscriptionChange, record.resource_id)
    return None


def _record(db: Session, merchant_id: str, key: str, request_hash: str,
            resource_type: str, resource_id: str) -> None:
    db.add(BillingIdempotency(
        merchant_id=merchant_id, key=f"api:{key}", request_hash=request_hash,
        resource_type=resource_type, resource_id=resource_id,
    ))


def invoice_output(db: Session, invoice: Invoice) -> dict:
    from backend.credit_notes import balance
    set_db_context(db, merchant_id=invoice.merchant_id)
    lines = db.scalars(select(InvoiceLineItem).where(
        InvoiceLineItem.invoice_id == invoice.id,
        InvoiceLineItem.merchant_id == invoice.merchant_id,
    ).order_by(InvoiceLineItem.id)).all()
    return {
        "id": invoice.id, "invoice_number": invoice.invoice_number,
        "customer_id": invoice.customer_id, "subscription_id": invoice.subscription_id,
        "payment_intent_id": invoice.payment_intent_id, "status": invoice.status,
        "currency": invoice.currency, "subtotal": invoice.subtotal, "total": invoice.total,
        "attempt_count": invoice.attempt_count, "period_start": invoice.period_start,
        "period_end": invoice.period_end, "due_at": invoice.due_at,
        "next_payment_attempt_at": invoice.next_payment_attempt_at, "paid_at": invoice.paid_at,
        "created_at": invoice.created_at,
        **balance(db, invoice),
        "lines": [{"id": line.id, "price_id": line.price_id, "description": line.description,
                   "quantity": line.quantity, "unit_amount": line.unit_amount, "amount": line.amount}
                  for line in lines],
        "livemode": False,
    }


def subscription_output(row: Subscription) -> dict:
    return {
        "id": row.id, "customer_id": row.customer_id, "price_id": row.price_id,
        "status": row.status, "current_period_start": row.current_period_start,
        "current_period_end": row.current_period_end,
        "next_payment_attempt_at": row.next_payment_attempt_at,
        "cancel_at_period_end": row.cancel_at_period_end,
        "canceled_at": row.canceled_at, "livemode": False,
    }


@router.post("/products", status_code=201)
def create_product(body: ProductIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    name = body.name.strip()
    if not name:
        raise HTTPException(422, "Product name cannot be blank")
    row = Product(merchant_id=user.merchant_id, name=name, description=body.description.strip())
    db.add(row)
    db.commit()
    return {"id": row.id, "name": row.name, "description": row.description,
            "active": row.active, "created_at": row.created_at}


@router.get("/products")
def list_products(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Product).where(Product.merchant_id == user.merchant_id)
                      .order_by(Product.created_at.desc()).limit(200)).all()
    return [{"id": row.id, "name": row.name, "description": row.description,
             "active": row.active, "created_at": row.created_at} for row in rows]


@router.post("/prices", status_code=201)
def create_price(body: PriceIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    interval = body.interval.lower()
    if body.currency.upper() != "PHP":
        raise HTTPException(422, "Sandbox billing currently supports PHP only")
    if interval not in {"one_time", "monthly", "yearly"}:
        raise HTTPException(422, "Price interval must be one_time, monthly, or yearly")
    product = db.scalar(select(Product).where(Product.id == body.product_id,
                                              Product.merchant_id == user.merchant_id,
                                              Product.active.is_(True)))
    if not product:
        raise HTTPException(404, "Product not found")
    row = Price(merchant_id=user.merchant_id, product_id=product.id,
                unit_amount=body.unit_amount, currency="PHP", interval=interval)
    db.add(row)
    db.commit()
    return {"id": row.id, "product_id": row.product_id, "unit_amount": row.unit_amount,
            "currency": row.currency, "interval": row.interval, "active": row.active}


@router.get("/prices")
def list_prices(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Price).where(Price.merchant_id == user.merchant_id)
                      .order_by(Price.created_at.desc()).limit(300)).all()
    return [{"id": row.id, "product_id": row.product_id, "unit_amount": row.unit_amount,
             "currency": row.currency, "interval": row.interval, "active": row.active}
            for row in rows]


@router.post("/invoices", status_code=201)
def create_invoice_route(body: InvoiceIn,
                         idempotency_key: str = Header(alias="Idempotency-Key", min_length=1, max_length=255),
                         user: User = Depends(current_user), db: Session = Depends(get_db)):
    request_hash = _hash(body.dict())
    cached = _cached(db, user.merchant_id, idempotency_key, request_hash, "invoice")
    if cached:
        return invoice_output(db, cached)
    customer = db.scalar(select(Customer).where(Customer.id == body.customer_id,
                                                Customer.merchant_id == user.merchant_id))
    if not customer:
        raise HTTPException(404, "Customer not found")
    lines = []
    for requested in body.lines:
        price = db.scalar(select(Price).where(Price.id == requested.price_id,
                                              Price.merchant_id == user.merchant_id,
                                              Price.active.is_(True)))
        if not price or price.interval != "one_time":
            raise HTTPException(404, "An active one-time price was not found")
        lines.append((price, requested.quantity))
    try:
        invoice = create_invoice(db, merchant_id=user.merchant_id, customer=customer,
                                 lines=lines, due_at=get_clock(db, user.merchant_id).current_time)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    _record(db, user.merchant_id, idempotency_key, request_hash, "invoice", invoice.id)
    result = invoice_output(db, invoice)
    db.commit()
    return result


@router.get("/invoices")
def list_invoices(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Invoice).where(Invoice.merchant_id == user.merchant_id)
                      .order_by(Invoice.created_at.desc()).limit(200)).all()
    return [invoice_output(db, row) for row in rows]


@router.get("/invoices/{invoice_id}")
def get_invoice(invoice_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    invoice = db.scalar(select(Invoice).where(Invoice.id == invoice_id,
                                              Invoice.merchant_id == user.merchant_id))
    if not invoice:
        raise HTTPException(404, "Invoice not found")
    return invoice_output(db, invoice)


@router.post("/invoices/{invoice_id}/pay")
def pay_invoice(invoice_id: str, body: SubscriptionScenarioIn,
                idempotency_key: str = Header(alias="Idempotency-Key", min_length=1, max_length=255),
                user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.app import Merchant
    # Serialize clock/subscription/invoice decisions before reading idempotency.
    db.scalar(select(Merchant).where(Merchant.id == user.merchant_id).with_for_update(key_share=True))
    payload = {"invoice_id": invoice_id, "payment_token": body.payment_token}
    request_hash = _hash(payload)
    cached = _cached(db, user.merchant_id, idempotency_key, request_hash, "invoice_payment")
    if cached:
        return invoice_output(db, cached)
    invoice = db.scalar(select(Invoice).where(Invoice.id == invoice_id,
                                             Invoice.merchant_id == user.merchant_id).with_for_update())
    if not invoice:
        raise HTTPException(404, "Invoice not found")
    try:
        attempt_invoice_payment(db, invoice, body.payment_token, get_clock(db, user.merchant_id).current_time)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    _record(db, user.merchant_id, idempotency_key, request_hash, "invoice_payment", invoice.id)
    result = invoice_output(db, invoice)
    db.commit()
    return result


class InvoiceCancelIn(BaseModel):
    reason: str = Field(min_length=5, max_length=500)


@router.post("/invoices/{invoice_id}/cancel")
def cancel_invoice(invoice_id: str, body: InvoiceCancelIn,
                   user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.app import Merchant
    if len(body.reason.strip()) < 5:
        raise HTTPException(422, "Provide a cancellation reason")
    db.scalar(select(Merchant).where(Merchant.id == user.merchant_id).with_for_update(key_share=True))
    invoice = db.scalar(select(Invoice).where(
        Invoice.id == invoice_id, Invoice.merchant_id == user.merchant_id).with_for_update())
    if not invoice:
        raise HTTPException(404, "Invoice not found")
    if invoice.subscription_id:
        raise HTTPException(409, "Use subscription cancellation for recurring invoices")
    if invoice.status == 'void':
        return invoice_output(db, invoice)
    if invoice.status not in {'open', 'past_due'}:
        raise HTTPException(409, "Only unpaid invoices can be canceled; paid invoices use refunds")
    invoice.status = 'void'
    invoice.next_payment_attempt_at = None
    event(db, user.merchant_id, 'invoice.voided', {'invoice_id':invoice.id,'reason':body.reason.strip(),'actor_id':user.id})
    db.commit()
    return invoice_output(db, invoice)


@router.get("/invoices/{invoice_id}/download")
def download_invoice(invoice_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    invoice = db.scalar(select(Invoice).where(Invoice.id == invoice_id,
                                              Invoice.merchant_id == user.merchant_id))
    if not invoice:
        raise HTTPException(404, "Invoice not found")
    lines = db.scalars(select(InvoiceLineItem).where(
        InvoiceLineItem.invoice_id == invoice.id,
        InvoiceLineItem.merchant_id == user.merchant_id,
    )).all()
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    from backend.credit_notes import balance
    amounts = balance(db, invoice)
    writer.writerow(["invoice_number", "status", "currency", "description", "quantity", "unit_amount_minor", "line_total_minor", "invoice_total_minor", "credited_amount_minor", "amount_due_minor", "captured_amount_minor"])
    for line in lines:
        description = "'" + line.description if line.description[:1] in {"=", "+", "-", "@", "\t", "\r"} else line.description
        writer.writerow([invoice.invoice_number, invoice.status, invoice.currency, description,
                         line.quantity, line.unit_amount, line.amount, invoice.total,
                         amounts['credited_amount'], amounts['amount_due'], amounts['captured_amount']])
    return Response(stream.getvalue(), media_type="text/csv", headers={
        "Content-Disposition": f'attachment; filename="{invoice.invoice_number}.csv"',
    })


@router.post("/subscriptions", status_code=201)
def create_subscription(body: SubscriptionIn,
                        idempotency_key: str = Header(alias="Idempotency-Key", min_length=1, max_length=255),
                        user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.app import Merchant
    db.scalar(select(Merchant).where(Merchant.id == user.merchant_id).with_for_update(key_share=True))
    payload = body.dict(exclude_none=True)
    request_hash = _hash(payload)
    cached = _cached(db, user.merchant_id, idempotency_key, request_hash, "subscription")
    if cached:
        return subscription_output(cached)
    customer = db.scalar(select(Customer).where(Customer.id == body.customer_id,
                                                Customer.merchant_id == user.merchant_id))
    price = db.scalar(select(Price).where(Price.id == body.price_id,
                                          Price.merchant_id == user.merchant_id,
                                          Price.active.is_(True)))
    if not customer:
        raise HTTPException(404, "Customer not found")
    if not price or price.interval not in {"monthly", "yearly"}:
        raise HTTPException(422, "An active recurring price is required")
    if body.payment_token not in {"tok_success", "tok_declined"}:
        raise HTTPException(422, "Use tok_success or tok_declined as the billing scenario")
    clock = get_clock(db, user.merchant_id)
    start = aware(clock.current_time)
    end = add_period(start, price.interval)
    subscription = Subscription(
        merchant_id=user.merchant_id, customer_id=customer.id, price_id=price.id,
        payment_outcome="success" if body.payment_token == "tok_success" else "decline",
        current_period_start=start, current_period_end=end,
    )
    db.add(subscription)
    db.flush()
    if body.saved_method_reference:
        from backend.payment_methods import recurring_consent, SubscriptionMethodBinding
        consent = recurring_consent(db,user.merchant_id,customer.id,body.saved_method_reference)
        db.add(SubscriptionMethodBinding(subscription_id=subscription.id,merchant_id=user.merchant_id,consent_id=consent.id))
        db.flush()
    invoice = create_invoice(db, merchant_id=user.merchant_id, customer=customer,
                             lines=[(price, 1)], subscription_id=subscription.id,
                             period_start=start, period_end=end, due_at=start)
    try:
        attempt_invoice_payment(db, invoice, body.payment_token, start)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    event(db, user.merchant_id, "customer.subscription.created", {
        "subscription_id": subscription.id, "status": subscription.status,
    })
    _record(db, user.merchant_id, idempotency_key, request_hash, "subscription", subscription.id)
    db.commit()
    return subscription_output(subscription)


@router.get("/subscriptions")
def list_subscriptions(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Subscription).where(Subscription.merchant_id == user.merchant_id)
                      .order_by(Subscription.created_at.desc()).limit(200)).all()
    return [subscription_output(row) for row in rows]


@router.post("/subscriptions/{subscription_id}/scenario")
def update_subscription_scenario(subscription_id: str, body: SubscriptionScenarioIn,
                                 user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.app import Merchant
    db.scalar(select(Merchant).where(Merchant.id == user.merchant_id).with_for_update(key_share=True))
    if body.payment_token not in {"tok_success", "tok_declined"}:
        raise HTTPException(422, "Use tok_success or tok_declined as the billing scenario")
    row = db.scalar(select(Subscription).where(Subscription.id == subscription_id,
                                               Subscription.merchant_id == user.merchant_id).with_for_update())
    if not row:
        raise HTTPException(404, "Subscription not found")
    if row.status == "canceled":
        raise HTTPException(409, "Canceled subscriptions cannot change their payment scenario")
    row.payment_outcome = "success" if body.payment_token == "tok_success" else "decline"
    db.commit()
    return subscription_output(row)


@router.post("/subscriptions/{subscription_id}/cancel")
def cancel_subscription(subscription_id: str, body: SubscriptionCancelIn,
                        user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.app import Merchant
    db.scalar(select(Merchant).where(Merchant.id == user.merchant_id).with_for_update(key_share=True))
    row = db.scalar(select(Subscription).where(Subscription.id == subscription_id,
                                               Subscription.merchant_id == user.merchant_id).with_for_update())
    if not row:
        raise HTTPException(404, "Subscription not found")
    if row.status != "canceled":
        cancel_pending_change(db, row, get_clock(db, user.merchant_id).current_time, 'subscription_canceled')
        if body.at_period_end:
            row.cancel_at_period_end = True
        else:
            row.status = "canceled"
            row.cancel_at_period_end = False
            row.canceled_at = get_clock(db, user.merchant_id).current_time
            row.next_payment_attempt_at = None
            event(db, user.merchant_id, "customer.subscription.canceled", {"subscription_id": row.id})
        db.commit()
    return subscription_output(row)


class SubscriptionChangeIn(BaseModel):
    price_id: str = Field(min_length=1, max_length=36)


def locked_subscription(db, user, subscription_id):
    from backend.app import Merchant
    db.scalar(select(Merchant).where(Merchant.id == user.merchant_id).with_for_update(key_share=True))
    row = db.scalar(select(Subscription).where(Subscription.id == subscription_id,
        Subscription.merchant_id == user.merchant_id).with_for_update())
    if not row:
        raise HTTPException(404, 'Subscription not found')
    return row


@router.post('/subscriptions/{subscription_id}/changes', status_code=201)
def schedule_subscription_change(subscription_id: str, body: SubscriptionChangeIn,
        idempotency_key: str = Header(alias='Idempotency-Key', min_length=1, max_length=255),
        user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = locked_subscription(db, user, subscription_id)
    request_hash = _hash({'subscription_id': subscription_id, **body.dict()})
    cached = _cached(db, user.merchant_id, idempotency_key, request_hash, 'subscription_change')
    if cached:
        return change_output(cached)
    now = get_clock(db, user.merchant_id).current_time
    if row.status not in {'active', 'past_due'} or row.cancel_at_period_end:
        raise HTTPException(409, 'Subscription is canceled or scheduled to end')
    if aware(now) >= aware(row.current_period_end):
        raise HTTPException(409, 'Process the overdue renewal before scheduling a change')
    if pending_change(db, row):
        raise HTTPException(409, 'Cancel the scheduled change before creating another')
    if row.price_id == body.price_id:
        raise HTTPException(409, 'Subscription already uses this price')
    if not eligible_price(db, user.merchant_id, body.price_id):
        raise HTTPException(422, 'An active PHP recurring price and product are required')
    change = SubscriptionChange(merchant_id=user.merchant_id, subscription_id=row.id,
        from_price_id=row.price_id, to_price_id=body.price_id, actor_id=user.id,
        effective_at=row.current_period_end)
    db.add(change)
    db.flush()
    event(db, user.merchant_id, 'customer.subscription.change_scheduled', {
        **change_output(change), 'actor_id': user.id,
        'effective_at': aware(change.effective_at).isoformat(),
        'created_at': aware(change.created_at).isoformat()})
    _record(db, user.merchant_id, idempotency_key, request_hash, 'subscription_change', change.id)
    result = change_output(change)
    db.commit()
    return result


@router.get('/subscriptions/{subscription_id}/changes')
def subscription_change_history(subscription_id: str, user: User = Depends(current_user),
        db: Session = Depends(get_db)):
    locked_subscription(db, user, subscription_id)
    rows = db.scalars(select(SubscriptionChange).where(
        SubscriptionChange.merchant_id == user.merchant_id,
        SubscriptionChange.subscription_id == subscription_id).order_by(
            SubscriptionChange.created_at.desc(), SubscriptionChange.id.desc()).limit(100)).all()
    return [change_output(row) for row in rows]


@router.post('/subscriptions/{subscription_id}/changes/cancel')
def cancel_subscription_change(subscription_id: str, user: User = Depends(current_user),
        db: Session = Depends(get_db)):
    row = locked_subscription(db, user, subscription_id)
    cancel_pending_change(db, row, get_clock(db, user.merchant_id).current_time, 'merchant_canceled')
    db.commit()
    return {'subscription_id': row.id, 'scheduled_change': None}


@router.get('/subscriptions/{subscription_id}/renewal-preview')
def renewal_preview(subscription_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = locked_subscription(db, user, subscription_id)
    change = pending_change(db, row)
    price = eligible_price(db, user.merchant_id, change.to_price_id if change else row.price_id)
    unavailable_change = bool(change and not price)
    if unavailable_change:
        price = eligible_price(db, user.merchant_id, row.price_id)
    blocked = ('canceled' if row.status == 'canceled' or row.cancel_at_period_end else
               'past_due' if row.status == 'past_due' else 'price_unavailable' if not price else None)
    return {'subscription_id': row.id, 'effective_at': aware(row.current_period_end),
        'price_id': price.id if price else None, 'amount': price.unit_amount if price else None,
        'currency': 'PHP', 'interval': price.interval if price else None,
        'scheduled_change': change_output(change) if change else None,
        'renewal_blocked_by': blocked, 'proration': False, 'livemode': False,
        'scheduled_change_warning': 'target_price_unavailable' if unavailable_change else None,
        'explanation': 'Estimate only. Existing invoices remain payable. No charge or refund is created.'}


@router.get("/billing/clock")
def get_billing_clock(user: User = Depends(current_user), db: Session = Depends(get_db)):
    clock = get_clock(db, user.merchant_id)
    db.commit()
    return {"current_time": clock.current_time, "mode": "simulated"}


@router.post("/billing/clock/advance")
def advance_billing_clock(body: ClockAdvanceIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.app import Merchant
    db.scalar(select(Merchant).where(Merchant.id == user.merchant_id).with_for_update(key_share=True))
    clock = db.scalar(select(SandboxClock).where(
        SandboxClock.merchant_id == user.merchant_id,
    ).with_for_update())
    if clock is None:
        clock = get_clock(db, user.merchant_id)
    clock.current_time = aware(clock.current_time) + timedelta(days=body.days)
    processed = process_due_subscriptions(db, user.merchant_id, clock.current_time)
    db.commit()
    return {"current_time": clock.current_time, "advanced_days": body.days,
            "subscription_invoices_processed": processed, "mode": "simulated"}

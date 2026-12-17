"""Versioned, checkout-only sandbox pricing; no external money movement."""
import os
import json
from pathlib import Path
from datetime import timezone
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.app import (Merchant, PaymentIntent, PaymentLink, OutboxEvent, User,
    current_user, get_db, set_db_context, post_ledger, event, SettlementRow, SettlementBatch, Product, Price,
    Refund, LedgerEntry, LedgerTransaction)
from backend.connect_api import (ConnectedAccount, ConnectAllocation, ConnectCompensation, output)
from backend.governance_api import admin_role

router = APIRouter()


def fee_amount(amount, bps):
    if type(amount) is not int or not 0 < amount <= 10_000_000_000:
        raise ValueError('Invalid captured minor units')
    if type(bps) is not int or not 0 <= bps <= 10000:
        raise ValueError('Invalid basis points')
    return (amount * bps + 5000) // 10000


def snapshot_policy():
    bps = int(os.getenv('VELTRA_PLATFORM_FEE_BPS', '200'))
    fee_amount(1, bps)
    # Rate is embedded in the immutable version to prevent ambiguous configuration changes.
    return f'php-gross-merchant-half-up-v1-bps-{bps}', bps


def separate_cost_policies():
    # Optional schedules describe future costing; they are never booked as actual
    # costs without provider evidence and never imply a tax liability was paid.
    result = {}
    for concept, variable in (('provider_cost', 'VELTRA_PROVIDER_COST_BPS'),
                              ('platform_fee_tax', 'VELTRA_PLATFORM_FEE_TAX_BPS')):
        raw = os.getenv(variable)
        bps = None if raw is None else int(raw)
        if bps is not None:
            fee_amount(1, bps)
        result[concept] = {'bps':bps, 'version':None if bps is None else f'{concept}-v1-bps-{bps}',
            'basis':'gross_capture' if concept=='provider_cost' else 'platform_fee',
            'recorded_cost':None, 'applied':False}
    return result


def apply_fee(db, payment):
    # Capture caller holds the payment/link lock; all writes commit with capture.
    if not payment.fee_policy or payment.status != 'succeeded':
        return
    if payment.livemode or payment.currency != 'PHP':
        raise HTTPException(409, 'Automatic pricing supports sandbox PHP only')
    prior = db.scalar(select(ConnectAllocation).where(ConnectAllocation.payment_intent_id == payment.id,
        ConnectAllocation.merchant_id == payment.merchant_id))
    if prior:
        return
    db.scalar(select(Merchant).where(Merchant.id == payment.merchant_id).with_for_update(key_share=True))
    account = db.scalar(select(ConnectedAccount).where(ConnectedAccount.merchant_id == payment.merchant_id,
        ConnectedAccount.reference == 'syn_seller_checkout'))
    if not account:
        account = ConnectedAccount(merchant_id=payment.merchant_id, reference='syn_seller_checkout', state='verified')
        db.add(account); db.flush()
    if account.state != 'verified':
        raise HTTPException(409, 'Checkout allocation account is restricted')
    fee = fee_amount(payment.amount, payment.fee_bps)
    row = ConnectAllocation(merchant_id=payment.merchant_id, account_id=account.id,
        payment_intent_id=payment.id, amount=payment.amount, seller_amount=payment.amount-fee,
        platform_fee=fee, policy_version=payment.fee_policy, idempotency_key='auto:'+payment.id)
    db.add(row); db.flush()
    for amount, kind, target in ((row.seller_amount, 'connect_seller', 'seller:'+account.id),
                                 (fee, 'connect_fee', 'connect_platform_fee')):
        if amount:
            post_ledger(db, payment.merchant_id, row.id, kind, 'merchant_payable', target, amount, 'PHP')
    event(db, payment.merchant_id, 'connect.allocated', {'payment_intent_id':payment.id,
        'allocation_id':row.id, 'platform_fee':fee, 'policy_version':payment.fee_policy})
    event(db, payment.merchant_id, 'receipt.generated', {'payment_intent_id':payment.id, 'receipt_id':payment.id})


def report(db, merchant_id):
    payments = db.scalars(select(PaymentIntent).where(PaymentIntent.merchant_id == merchant_id)).all()
    allocations = db.scalars(select(ConnectAllocation).where(ConnectAllocation.merchant_id == merchant_id)).all()
    compensations = db.scalars(select(ConnectCompensation).where(ConnectCompensation.merchant_id == merchant_id)).all()
    fees = sum(x.platform_fee for x in allocations)
    returned = sum(x.platform_fee for x in compensations)
    return {'currency':'PHP', 'livemode':False, 'funds_collected':False,
        'gross_payment_volume':sum(x.amount for x in payments if x.status == 'succeeded'),
        'eligible_captured_volume':sum(x.amount for x in payments if x.status == 'succeeded' and x.fee_policy),
        'total_platform_fees':fees, 'refunded_platform_fees':returned,
        'net_retained_platform_fees':fees-returned, 'provider_costs':None, 'taxes':None,
        'platform_net_earnings':None, 'allocations':[output(x) for x in allocations],
        'compensations':[output(x) for x in compensations],
        'pricing':{'current_policy':snapshot_policy()[0], 'default_bps':snapshot_policy()[1],
            'basis':'gross_captured_amount', 'payer':'merchant', 'rounding':'integer_half_up',
            'separate_cost_policies':separate_cost_policies()},
        'revenue_by_period':[{ 'period':period,
            'platform_fees':sum(x.platform_fee for x in allocations if x.created_at.strftime('%Y-%m')==period),
            'refunded_platform_fees':sum(x.platform_fee for x in compensations if x.created_at.strftime('%Y-%m')==period)}
            for period in sorted({x.created_at.strftime('%Y-%m') for x in [*allocations,*compensations]})]}


@router.get('/v1/fees/summary')
def merchant_report(user:User=Depends(current_user), db:Session=Depends(get_db)):
    return report(db, user.merchant_id)


@router.get('/v1/admin/fees/{merchant_id}')
def platform_report(merchant_id:str, user:User=Depends(admin_role), db:Session=Depends(get_db)):
    set_db_context(db, merchant_id=merchant_id)
    if not db.get(Merchant, merchant_id):
        raise HTTPException(404, 'Merchant not found')
    return {'merchant_id':merchant_id, **report(db, merchant_id)}


@router.get('/v1/admin/fees')
def platform_totals(user:User=Depends(admin_role), db:Session=Depends(get_db)):
    merchants = db.scalars(select(Merchant).order_by(Merchant.id)).all()
    rows = []
    for merchant in merchants:
        set_db_context(db, merchant_id=merchant.id)
        rows.append({'merchant_id':merchant.id, 'merchant_name':merchant.name, **report(db, merchant.id)})
    totals = {key:sum(row[key] for row in rows) for key in (
        'gross_payment_volume','eligible_captured_volume','total_platform_fees',
        'refunded_platform_fees','net_retained_platform_fees')}
    return {'livemode':False, 'funds_collected':False, 'currency':'PHP',
        **totals, 'revenue_by_merchant':rows, 'provider_costs':None, 'platform_net_earnings':None}


@router.get('/v1/fees/payments/{payment_id}')
def journey(payment_id:str, user:User=Depends(current_user), db:Session=Depends(get_db)):
    payment = db.scalar(select(PaymentIntent).where(PaymentIntent.id==payment_id, PaymentIntent.merchant_id==user.merchant_id))
    if not payment: raise HTTPException(404, 'Payment not found')
    allocation = db.scalar(select(ConnectAllocation).where(ConnectAllocation.payment_intent_id==payment_id, ConnectAllocation.merchant_id==user.merchant_id))
    events = db.scalars(select(OutboxEvent).where(OutboxEvent.merchant_id==user.merchant_id).order_by(OutboxEvent.created_at)).all()
    settlement = db.scalar(select(SettlementRow).where(SettlementRow.merchant_id==user.merchant_id,
        SettlementRow.payment_intent_id==payment_id, SettlementRow.status=='matched'))
    link = db.scalar(select(PaymentLink).where(PaymentLink.merchant_id==user.merchant_id,
        PaymentLink.payment_intent_id==payment_id))
    timeline = []
    if link:
        price = db.get(Price, link.price_id) if link.price_id else None
        product = db.get(Product, price.product_id) if price else None
        if product: timeline.append({'type':'product_created', 'created_at':product.created_at})
        timeline.append({'type':'checkout_link_generated', 'created_at':link.created_at})
    timeline.append({'type':'payment_submitted', 'created_at':payment.created_at})
    timeline.extend({'type':e.event_type,'created_at':e.created_at} for e in events
        if json.loads(e.payload).get('data',{}).get('payment_intent_id')==payment_id)
    if settlement:
        batch = db.get(SettlementBatch, settlement.batch_id)
        timeline.append({'type':'settlement_simulated', 'created_at':batch.created_at})
    timeline.sort(key=lambda e:e['created_at'].replace(tzinfo=timezone.utc).timestamp())
    refunds = db.scalars(select(Refund).where(Refund.merchant_id==user.merchant_id,
        Refund.payment_intent_id==payment_id)).all()
    compensations = db.scalars(select(ConnectCompensation).where(
        ConnectCompensation.merchant_id==user.merchant_id,
        ConnectCompensation.allocation_id==allocation.id)).all() if allocation else []
    references = [payment_id, *[r.id for r in refunds], *[r.id for r in compensations]]
    if allocation: references.append(allocation.id)
    ledger = db.scalars(select(LedgerEntry).join(LedgerTransaction,
        LedgerEntry.transaction_id==LedgerTransaction.id).where(
        LedgerEntry.merchant_id==user.merchant_id, LedgerTransaction.merchant_id==user.merchant_id,
        LedgerTransaction.reference_id.in_(references)).order_by(LedgerEntry.created_at,LedgerEntry.id)).all()
    return {'payment_id':payment.id, 'amount':payment.amount, 'status':payment.status,
        'fee_bps':payment.fee_bps,
        'refunded_amount':sum(r.amount for r in refunds if r.status=='succeeded'),
        'reversed_platform_fee':sum(c.platform_fee for c in compensations),
        'net_retained_platform_fee':allocation.platform_fee-sum(c.platform_fee for c in compensations) if allocation else None,
        'ledger_entries':[output(e) for e in ledger],
        'refunds':[output(r) for r in refunds],
        'allocation':output(allocation) if allocation else None, 'settlement_status':'simulated' if settlement else 'not_recorded',
        'receipt_id':payment.id if payment.status=='succeeded' else None,
        'events':timeline,
        'unsupported_events':['customer_opened_checkout','settlement_simulated'] if not settlement else ['customer_opened_checkout']}


@router.get('/v1/checkout/{link_id}/receipt')
def receipt(link_id:str, db:Session=Depends(get_db)):
    set_db_context(db, public_checkout=True)
    link=db.get(PaymentLink,link_id)
    if not link or (not link.active and not link.payment_intent_id): raise HTTPException(404,'Checkout unavailable')
    set_db_context(db, public_checkout=False, merchant_id=link.merchant_id)
    payment=db.get(PaymentIntent,link.payment_intent_id) if link.payment_intent_id else None
    if not payment: raise HTTPException(404,'No payment submitted')
    from backend.payment_methods import latest, REGISTRY
    attempt=latest(db,payment)
    return {**({'payment_method':REGISTRY[attempt.method_id]['display_name']} if attempt else {}),
        'receipt_id':payment.id if payment.status=='succeeded' else None,
        'payment_intent_id':payment.id,
        'amount':payment.amount,'currency':payment.currency,'status':payment.status,
        'created_at':payment.created_at,'livemode':False}


@router.get('/payment-demo', response_class=HTMLResponse)
def demo_page():
    return (Path(__file__).parent/'ui'/'payment-demo.html').read_text(encoding='utf-8')

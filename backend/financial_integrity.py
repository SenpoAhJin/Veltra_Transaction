"""Read-only investigation; corrections must use separate authorized financial APIs."""
import json
from collections import defaultdict

from sqlalchemy import select
from backend.app import (LedgerEntry, LedgerTransaction, PaymentIntent, Refund, OutboxEvent,
                         set_db_context, utcnow)
from backend.connect_api import ConnectAllocation, ConnectCompensation, ConnectedAccount, ConnectPayout
from backend.payment_methods import PaymentAttempt, ProviderEventInbox
from backend.platform_fees import fee_amount


def audit(db, merchant):
    set_db_context(db, merchant_id=merchant)
    def rows(model):
        return db.scalars(select(model).where(model.merchant_id == merchant)).all()
    payments = {p.id: p for p in rows(PaymentIntent)}
    transactions = {t.id: t for t in rows(LedgerTransaction)}
    entries = rows(LedgerEntry)
    allocations = rows(ConnectAllocation)
    refunds = rows(Refund)
    compensations = rows(ConnectCompensation)
    attempts = rows(PaymentAttempt)
    accounts = {a.id: a for a in rows(ConnectedAccount)}
    findings = []
    def anomaly(code, reference): findings.append({'code': code, 'reference': reference})
    groups = defaultdict(list)
    for entry in entries:
        groups[entry.transaction_id].append(entry)
        if entry.transaction_id not in transactions: anomaly('cross_tenant_or_missing_transaction', entry.id)
    for tx in transactions.values():
        if tx.kind == 'charge' and tx.reference_id not in payments:
            anomaly('cross_tenant_or_missing_capture_payment', tx.id)
        group = groups[tx.id]
        if not group or sum(e.amount if e.side == 'debit' else -e.amount for e in group):
            anomaly('ledger_unbalanced_or_empty', tx.id)
        if len({e.currency for e in group}) != 1: anomaly('ledger_currency_mismatch', tx.id)
    operations = defaultdict(list)
    for tx in transactions.values(): operations[(tx.reference_id, tx.kind)].append(tx)
    for (ref, kind), group in operations.items():
        if len(group) != 1: anomaly('duplicate_' + kind, ref)
    def posting(reference, kind, amount, currency):
        txs = operations[(reference, kind)]
        if amount == 0:
            if txs: anomaly('unexpected_' + kind + '_posting', reference)
            return
        if len(txs) != 1:
            anomaly('missing_or_duplicate_' + kind + '_posting', reference)
            return
        group = groups[txs[0].id]
        if (sum(e.amount for e in group if e.side == 'debit') != amount or
                sum(e.amount for e in group if e.side == 'credit') != amount or
                any(e.currency != currency for e in group)):
            anomaly(kind + '_posting_amount', reference)
    events = defaultdict(int)
    for row in rows(OutboxEvent):
        data = json.loads(row.payload).get('data', {})
        events[(data.get('payment_intent_id'), row.event_type)] += 1
    for payment in payments.values():
        captured = payment.status == 'succeeded'
        charge = operations[(payment.id, 'charge')]
        if captured:
            posting(payment.id, 'charge', payment.amount, payment.currency)
            if events[(payment.id, 'payment_intent.succeeded')] != 1:
                anomaly('missing_or_duplicate_capture_event', payment.id)
        elif charge: anomaly('charge_without_capture', payment.id)
        successful = [a for a in attempts if a.payment_intent_id == payment.id and a.status == 'succeeded']
        if len(successful) > 1 or (successful and not captured): anomaly('invalid_successful_attempts', payment.id)
        allocated = [a for a in allocations if a.payment_intent_id == payment.id]
        if captured and payment.fee_policy and len(allocated) != 1: anomaly('missing_or_duplicate_fee_allocation', payment.id)
        if captured and payment.fee_policy:
            for expected_event in ('connect.allocated', 'receipt.generated'):
                if events[(payment.id, expected_event)] != 1: anomaly('missing_or_duplicate_' + expected_event, payment.id)
        reserved = sum(r.amount for r in refunds if r.payment_intent_id == payment.id and r.status in {'pending', 'succeeded'})
        if reserved > payment.amount or (reserved and not captured): anomaly('refund_ceiling_or_uncaptured', payment.id)
    by_allocation = {a.id: a for a in allocations}
    for allocation in allocations:
        payment = payments.get(allocation.payment_intent_id)
        if not payment or allocation.account_id not in accounts:
            anomaly('cross_tenant_or_missing_allocation_reference', allocation.id)
            continue
        if payment.status != 'succeeded' or allocation.amount != payment.amount or allocation.seller_amount + allocation.platform_fee != allocation.amount:
            anomaly('allocation_capture_mismatch', allocation.id)
        if payment.fee_policy and (allocation.platform_fee != fee_amount(payment.amount, payment.fee_bps) or allocation.policy_version != payment.fee_policy):
            anomaly('fee_policy_mismatch', allocation.id)
        posting(allocation.id, 'connect_fee', allocation.platform_fee, payment.currency)
        posting(allocation.id, 'connect_seller', allocation.seller_amount, payment.currency)
    for refund in refunds:
        payment = payments.get(refund.payment_intent_id)
        if not payment:
            anomaly('cross_tenant_or_missing_refund_payment', refund.id)
            continue
        if refund.status == 'succeeded': posting(refund.id, 'refund', refund.amount, payment.currency)
        elif operations[(refund.id, 'refund')]: anomaly('refund_posted_before_success', refund.id)
        comps = [c for c in compensations if c.refund_id == refund.id]
        if refund.status == 'succeeded' and any(a.payment_intent_id == payment.id for a in allocations) and len(comps) != 1:
            anomaly('missing_or_duplicate_refund_compensation', refund.id)
        if refund.status != 'succeeded' and comps: anomaly('compensation_before_refund_success', refund.id)
        for comp in comps:
            allocation = by_allocation.get(comp.allocation_id)
            if not allocation or allocation.payment_intent_id != refund.payment_intent_id:
                anomaly('cross_tenant_or_missing_compensation_reference', comp.id)
            if comp.seller_amount + comp.platform_fee != refund.amount: anomaly('compensation_amount', comp.id)
            posting(comp.id, 'connect_refund_seller', comp.seller_amount, payment.currency)
            posting(comp.id, 'connect_refund_fee', comp.platform_fee, payment.currency)
    for allocation in allocations:
        comps = [c for c in compensations if c.allocation_id == allocation.id]
        refunded = sum(r.amount for r in refunds if r.payment_intent_id == allocation.payment_intent_id and r.status == 'succeeded')
        if sum(c.seller_amount for c in comps) != allocation.seller_amount * refunded // allocation.amount:
            anomaly('compensation_policy_mismatch', allocation.id)
        if sum(c.platform_fee for c in comps) > allocation.platform_fee or sum(c.seller_amount for c in comps) > allocation.seller_amount:
            anomaly('compensation_ceiling', allocation.id)
    for attempt in attempts:
        if attempt.payment_intent_id not in payments: anomaly('cross_tenant_or_missing_attempt_payment', attempt.id)
    attempt_map = {a.id: a for a in attempts}
    for inbox in rows(ProviderEventInbox):
        if inbox.attempt_id not in attempt_map: anomaly('cross_tenant_or_missing_inbox_attempt', inbox.id)
    for payout in rows(ConnectPayout):
        if payout.account_id not in accounts: anomaly('cross_tenant_or_missing_payout_account', payout.id)
        posting(payout.id, 'connect_payout', payout.amount, 'PHP')
    return {'read_only': True, 'livemode': False, 'computed_at': utcnow(),
        'payment_count': len(payments), 'transaction_count': len(transactions),
        'anomaly_count': len(findings), 'anomalies': findings}

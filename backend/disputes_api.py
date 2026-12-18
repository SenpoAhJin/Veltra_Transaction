"""Sandbox dispute evidence and settlement import/reconciliation routes."""
from __future__ import annotations

import hashlib
import json
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app import (
    Dispute, DisputeDecisionIn, DisputeEvidence, DisputeEvidenceIn, DisputeIn,
    PaymentIntent, Refund, SettlementBatch, SettlementImportIn, SettlementRow,
    User, current_user, event, get_db, set_db_context, utcnow,
)

router = APIRouter(prefix="/v1")


def dispute_output(db: Session, row: Dispute) -> dict:
    set_db_context(db, merchant_id=row.merchant_id)
    evidence = db.scalars(select(DisputeEvidence).where(
        DisputeEvidence.merchant_id == row.merchant_id,
        DisputeEvidence.dispute_id == row.id,
    ).order_by(DisputeEvidence.created_at, DisputeEvidence.id)).all()
    return {
        "id": row.id, "payment_intent_id": row.payment_intent_id,
        "processor_reference": row.processor_reference, "amount": row.amount,
        "currency": row.currency, "reason": row.reason, "status": row.status,
        "response_due_at": row.response_due_at, "resolved_at": row.resolved_at,
        "created_at": row.created_at,
        "evidence": [{"id": item.id, "evidence_type": item.evidence_type,
                      "description": item.description, "created_by": item.created_by,
                      "created_at": item.created_at} for item in evidence],
        "livemode": False,
    }


def settlement_output(db: Session, batch: SettlementBatch, *, include_rows: bool = True) -> dict:
    set_db_context(db, merchant_id=batch.merchant_id)
    result = {
        "id": batch.id, "source_id": batch.source_id, "row_count": batch.row_count,
        "matched_count": batch.matched_count, "missing_count": batch.missing_count,
        "duplicate_count": batch.duplicate_count, "mismatch_count": batch.mismatch_count,
        "created_at": batch.created_at, "livemode": False,
    }
    if include_rows:
        rows = db.scalars(select(SettlementRow).where(
            SettlementRow.merchant_id == batch.merchant_id,
            SettlementRow.batch_id == batch.id,
        ).order_by(SettlementRow.row_number)).all()
        result["rows"] = [{
            "row_number": row.row_number, "external_id": row.external_id,
            "payment_intent_id": row.payment_intent_id, "amount": row.amount,
            "expected_amount": row.expected_amount, "currency": row.currency,
            "status": row.status, "reason": row.reason,
        } for row in rows]
    return result


@router.post("/disputes", status_code=201)
def open_dispute(body: DisputeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.app import Merchant
    # Match the merchant financial lock order and serialize reference retries.
    db.scalar(select(Merchant).where(
        Merchant.id == user.merchant_id,
    ).with_for_update(key_share=True))
    processor_reference = body.processor_reference.strip()
    reason = body.reason.strip()
    if not processor_reference or not reason:
        raise HTTPException(422, "Processor reference and reason cannot be blank")
    for item in body.evidence:
        if not item.evidence_type.strip() or len(item.description.strip()) < 3:
            raise HTTPException(422, "Evidence type and description cannot be blank")
    prior = db.scalar(select(Dispute).where(
        Dispute.merchant_id == user.merchant_id,
        Dispute.processor_reference == processor_reference,
    ))
    if prior:
        if (prior.payment_intent_id, prior.amount, prior.reason) != (
            body.payment_intent_id, body.amount, reason,
        ):
            raise HTTPException(409, "Processor reference already belongs to a different dispute")
        existing = dispute_output(db, prior)
        if body.evidence and [(e['evidence_type'], e['description']) for e in existing['evidence'][:len(body.evidence)]] != [
            (e.evidence_type.strip(), e.description.strip()) for e in body.evidence
        ]:
            raise HTTPException(409, "Processor reference already has different initial evidence")
        return existing
    payment = db.scalar(select(PaymentIntent).where(
        PaymentIntent.id == body.payment_intent_id,
        PaymentIntent.merchant_id == user.merchant_id,
    ))
    if not payment:
        raise HTTPException(404, "Payment not found")
    if payment.status != "succeeded":
        raise HTTPException(409, "Only succeeded sandbox payments can have a dispute")
    from backend.payment_methods import capabilities
    capabilities(db, payment, 'dispute_support')
    refunded = db.scalar(select(func.coalesce(func.sum(Refund.amount), 0)).where(
        Refund.merchant_id == user.merchant_id,
        Refund.payment_intent_id == payment.id,
        Refund.status == "succeeded",
    )) or 0
    if body.amount > payment.amount - refunded:
        raise HTTPException(422, "Dispute amount exceeds the payment's remaining captured amount")
    dispute = Dispute(
        merchant_id=user.merchant_id, payment_intent_id=payment.id,
        processor_reference=processor_reference, amount=body.amount,
        currency=payment.currency, reason=reason, status="needs_response",
        response_due_at=utcnow() + timedelta(days=7),
    )
    db.add(dispute)
    db.flush()
    event(db, user.merchant_id, "dispute.opened", {
        "dispute_id": dispute.id, "payment_intent_id": payment.id,
        "amount": dispute.amount, "currency": dispute.currency,
    })
    for item in body.evidence:
        evidence = DisputeEvidence(
            merchant_id=user.merchant_id, dispute_id=dispute.id,
            evidence_type=item.evidence_type.strip(), description=item.description.strip(),
            created_by=user.id,
        )
        db.add(evidence)
        db.flush()
        event(db, user.merchant_id, "dispute.evidence_added", {
            "dispute_id": dispute.id, "evidence_id": evidence.id,
            "evidence_type": evidence.evidence_type,
        })
    db.commit()
    return dispute_output(db, dispute)


@router.get("/disputes")
def list_disputes(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Dispute).where(Dispute.merchant_id == user.merchant_id)
                      .order_by(Dispute.created_at.desc()).limit(200)).all()
    return [dispute_output(db, row) for row in rows]


@router.get("/disputes/{dispute_id}")
def get_dispute(dispute_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.scalar(select(Dispute).where(
        Dispute.id == dispute_id, Dispute.merchant_id == user.merchant_id,
    ))
    if not row:
        raise HTTPException(404, "Dispute not found")
    return dispute_output(db, row)


@router.post("/disputes/{dispute_id}/evidence", status_code=201)
def add_dispute_evidence(dispute_id: str, body: DisputeEvidenceIn,
                         user: User = Depends(current_user), db: Session = Depends(get_db)):
    dispute = db.scalar(select(Dispute).where(
        Dispute.id == dispute_id, Dispute.merchant_id == user.merchant_id,
    ).with_for_update())
    if not dispute:
        raise HTTPException(404, "Dispute not found")
    if dispute.status != "needs_response":
        raise HTTPException(409, "Evidence cannot be added after a dispute is resolved")
    evidence_type = body.evidence_type.strip()
    description = body.description.strip()
    if not evidence_type or not description:
        raise HTTPException(422, "Evidence type and description cannot be blank")
    evidence = DisputeEvidence(
        merchant_id=user.merchant_id, dispute_id=dispute.id,
        evidence_type=evidence_type, description=description,
        created_by=user.id,
    )
    db.add(evidence)
    db.flush()
    event(db, user.merchant_id, "dispute.evidence_added", {
        "dispute_id": dispute.id, "evidence_id": evidence.id,
        "evidence_type": evidence.evidence_type,
    })
    db.commit()
    return {"id": evidence.id, "dispute_id": dispute.id,
            "evidence_type": evidence.evidence_type,
            "description": evidence.description, "created_at": evidence.created_at}


@router.post("/disputes/{dispute_id}/resolve")
def resolve_dispute(dispute_id: str, body: DisputeDecisionIn,
                    user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.outcome not in {"won", "lost"}:
        raise HTTPException(422, "Dispute outcome must be won or lost")
    dispute = db.scalar(select(Dispute).where(
        Dispute.id == dispute_id, Dispute.merchant_id == user.merchant_id,
    ).with_for_update())
    if not dispute:
        raise HTTPException(404, "Dispute not found")
    if dispute.status != "needs_response":
        if dispute.status == body.outcome:
            return dispute_output(db, dispute)
        raise HTTPException(409, "Dispute already has a different final outcome")
    evidence_count = db.scalar(select(func.count()).select_from(DisputeEvidence).where(
        DisputeEvidence.merchant_id == user.merchant_id,
        DisputeEvidence.dispute_id == dispute.id,
    )) or 0
    if evidence_count == 0:
        raise HTTPException(409, "Add at least one evidence record before resolving")
    dispute.status = body.outcome
    dispute.resolved_at = utcnow()
    event(db, user.merchant_id, "dispute.resolved", {
        "dispute_id": dispute.id, "outcome": dispute.status,
        "evidence_count": evidence_count,
    })
    db.commit()
    return dispute_output(db, dispute)


@router.post("/settlements/import", status_code=201)
def import_settlement(body: SettlementImportIn,
                      user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.app import Merchant
    # Serialize source-key imports and financial snapshots within this tenant.
    db.scalar(select(Merchant).where(Merchant.id == user.merchant_id).with_for_update(key_share=True))
    source_id = body.source_id.strip()
    if not source_id:
        raise HTTPException(422, "Settlement source ID cannot be blank")
    request_payload = body.dict()
    payload_hash = hashlib.sha256(json.dumps(
        request_payload, sort_keys=True, separators=(",", ":"),
    ).encode()).hexdigest()
    prior = db.scalar(select(SettlementBatch).where(
        SettlementBatch.merchant_id == user.merchant_id,
        SettlementBatch.source_id == source_id,
    ))
    if prior:
        if prior.payload_hash != payload_hash:
            raise HTTPException(409, "Settlement source ID was already imported with different content")
        return settlement_output(db, prior)

    seen_external: set[str] = set()
    seen_payments: set[str] = set()
    classified = []
    counts = {"matched": 0, "missing": 0, "duplicate": 0, "mismatch": 0}
    for row_number, item in enumerate(body.rows, start=1):
        external_id = item.external_id.strip()
        payment_id = item.payment_intent_id.strip()
        if not external_id or not payment_id:
            raise HTTPException(422, "Settlement external IDs and payment references cannot be blank")
        currency = item.currency.upper()
        status, reason, expected = "matched", "Amount and currency match captured activity", None
        if external_id in seen_external or payment_id in seen_payments:
            status, reason = "duplicate", "External row or payment reference appeared earlier in this batch"
        else:
            seen_external.add(external_id)
            seen_payments.add(payment_id)
            payment = db.scalar(select(PaymentIntent).where(
                PaymentIntent.id == payment_id,
                PaymentIntent.merchant_id == user.merchant_id,
            ))
            if not payment or payment.status != "succeeded":
                status, reason = "missing", "No succeeded merchant payment matches this row"
            else:
                refunds = db.scalar(select(func.coalesce(func.sum(Refund.amount), 0)).where(
                    Refund.merchant_id == user.merchant_id,
                    Refund.payment_intent_id == payment.id,
                    Refund.status == "succeeded",
                )) or 0
                expected = payment.amount - refunds
                if expected <= 0:
                    status, reason = "missing", "Payment has no remaining captured amount"
                elif currency != payment.currency or item.amount != expected:
                    status, reason = "mismatch", "Reported amount or currency differs from remaining captured activity"
        counts[status] += 1
        classified.append((row_number, external_id, payment_id, item.amount,
                           expected, currency, status, reason))

    batch = SettlementBatch(
        merchant_id=user.merchant_id, source_id=source_id,
        payload_hash=payload_hash, row_count=len(body.rows),
        matched_count=counts["matched"], missing_count=counts["missing"],
        duplicate_count=counts["duplicate"], mismatch_count=counts["mismatch"],
    )
    db.add(batch)
    db.flush()
    for row_number, external_id, payment_id, amount, expected, currency, status, reason in classified:
        db.add(SettlementRow(
            merchant_id=user.merchant_id, batch_id=batch.id, row_number=row_number,
            external_id=external_id, payment_intent_id=payment_id,
            amount=amount, expected_amount=expected, currency=currency,
            status=status, reason=reason,
        ))
    event(db, user.merchant_id, "settlement.imported", {
        "batch_id": batch.id, "source_id": batch.source_id,
        "row_count": batch.row_count, "matched_count": batch.matched_count,
        "missing_count": batch.missing_count, "duplicate_count": batch.duplicate_count,
        "mismatch_count": batch.mismatch_count,
    })
    db.commit()
    return settlement_output(db, batch)


@router.get("/settlements")
def list_settlements(user: User = Depends(current_user), db: Session = Depends(get_db)):
    batches = db.scalars(select(SettlementBatch).where(
        SettlementBatch.merchant_id == user.merchant_id,
    ).order_by(SettlementBatch.created_at.desc()).limit(100)).all()
    return [settlement_output(db, batch, include_rows=False) for batch in batches]


@router.get("/settlements/{batch_id}")
def get_settlement(batch_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    batch = db.scalar(select(SettlementBatch).where(
        SettlementBatch.id == batch_id, SettlementBatch.merchant_id == user.merchant_id,
    ))
    if not batch:
        raise HTTPException(404, "Settlement batch not found")
    return settlement_output(db, batch)

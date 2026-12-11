"""Evidence-backed relationship exploration and deterministic insight snapshots."""
from __future__ import annotations

import json
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app import (
    Customer, FinancialInsight, GraphBuildIn, GraphRelationship, InsightIn,
    PaymentIntent, Refund, User, current_user, event, get_db,
    set_db_context, utcnow,
)

router = APIRouter(prefix="/v1")


def insight_output(row: FinancialInsight) -> dict:
    return {
        "id": row.id, "horizon_days": row.horizon_days,
        "observed_payment_count": row.observed_payment_count,
        "observed_net_amount": row.observed_net_amount,
        "forecast_amount": row.forecast_amount,
        "range": {"lower": row.lower_bound, "upper": row.upper_bound},
        "uncertainty": row.uncertainty,
        "evidence": json.loads(row.evidence_json),
        "created_at": row.created_at, "livemode": False,
    }


@router.post("/graph/build")
def build_relationships(body: GraphBuildIn,
                        user: User = Depends(current_user), db: Session = Depends(get_db)):
    customer_id = body.customer_id
    if customer_id and not db.scalar(select(Customer).where(
        Customer.id == customer_id, Customer.merchant_id == user.merchant_id,
    )):
        raise HTTPException(404, "Customer not found")
    query = select(PaymentIntent).where(
        PaymentIntent.merchant_id == user.merchant_id,
        PaymentIntent.customer_id.is_not(None),
    )
    if customer_id:
        query = query.where(PaymentIntent.customer_id == customer_id)
    payments = db.scalars(query.order_by(PaymentIntent.created_at)).all()
    added = 0
    for payment in payments:
        existing = db.scalar(select(GraphRelationship.id).where(
            GraphRelationship.merchant_id == user.merchant_id,
            GraphRelationship.source_type == "customer",
            GraphRelationship.source_id == payment.customer_id,
            GraphRelationship.relation == "payment_intent_for",
            GraphRelationship.target_type == "payment_intent",
            GraphRelationship.target_id == payment.id,
        ))
        if existing:
            continue
        db.add(GraphRelationship(
            merchant_id=user.merchant_id,
            source_type="customer", source_id=payment.customer_id,
            relation="payment_intent_for", target_type="payment_intent", target_id=payment.id,
            evidence_reference=f"payment_intent:{payment.id}",
            evidence_summary=(f"Payment intent {payment.id} associates customer {payment.customer_id} "
                              f"with {payment.amount} {payment.currency}; its payment state is {payment.status}."),
        ))
        added += 1
    if added:
        db.flush()
        event(db, user.merchant_id, "graph.relationships_built", {
            "relationship_type": "payment_intent_for", "created_count": added,
            "customer_id": customer_id,
        })
    total = db.scalar(select(func.count()).select_from(GraphRelationship).where(
        GraphRelationship.merchant_id == user.merchant_id,
    )) or 0
    db.commit()
    return {"created_count": added, "relationship_count": total,
            "evidence_basis": "merchant payment_intents.customer_id", "livemode": False}


@router.get("/graph/relationships")
def list_relationships(customer_id: str | None = None,
                       user: User = Depends(current_user), db: Session = Depends(get_db)):
    if customer_id and not db.scalar(select(Customer.id).where(
        Customer.id == customer_id, Customer.merchant_id == user.merchant_id,
    )):
        raise HTTPException(404, "Customer not found")
    query = select(GraphRelationship).where(
        GraphRelationship.merchant_id == user.merchant_id,
    )
    if customer_id:
        query = query.where(GraphRelationship.source_id == customer_id)
    rows = db.scalars(query.order_by(GraphRelationship.created_at.desc()).limit(500)).all()
    return [{
        "id": row.id, "source": {"type": row.source_type, "id": row.source_id},
        "relation": row.relation,
        "target": {"type": row.target_type, "id": row.target_id},
        "evidence": {"reference": row.evidence_reference,
                     "summary": row.evidence_summary},
        "created_at": row.created_at,
    } for row in rows]


@router.post("/insights/forecast", status_code=201)
def create_forecast(body: InsightIn,
                    user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.horizon_days not in {7, 30, 90}:
        raise HTTPException(422, "Forecast horizon must be 7, 30, or 90 days")
    end = utcnow()
    start = end - timedelta(days=body.horizon_days)
    payments = db.scalars(select(PaymentIntent).where(
        PaymentIntent.merchant_id == user.merchant_id,
        PaymentIntent.status == "succeeded",
        PaymentIntent.created_at >= start,
        PaymentIntent.created_at <= end,
    )).all()
    payment_ids = [payment.id for payment in payments]
    refunds = {}
    if payment_ids:
        rows = db.execute(select(Refund.payment_intent_id, func.sum(Refund.amount)).where(
            Refund.merchant_id == user.merchant_id,
            Refund.status == "succeeded",
            Refund.payment_intent_id.in_(payment_ids),
        ).group_by(Refund.payment_intent_id)).all()
        refunds = {payment_id: int(amount or 0) for payment_id, amount in rows}
    observed = sum(max(0, payment.amount - refunds.get(payment.id, 0)) for payment in payments)
    lower = observed // 2
    upper = (observed * 3 + 1) // 2
    uncertainty = (
        "Scenario range is 50%-150% of the trailing net amount; this range is not a calibrated confidence interval."
        if payments else "No qualifying succeeded payments in the lookback; forecast is not meaningful."
    )
    evidence = {
        "source": "payment_intents.status=succeeded and associated successful refunds",
        "merchant_scope": user.merchant_id,
        "lookback_start": start.isoformat(), "lookback_end": end.isoformat(),
        "payment_ids": payment_ids,
        "refund_amounts_by_payment": refunds,
        "formula": "Repeat trailing horizon net captured amount once as a scenario; no growth assumption.",
    }
    row = FinancialInsight(
        merchant_id=user.merchant_id, horizon_days=body.horizon_days,
        observed_payment_count=len(payments), observed_net_amount=observed,
        forecast_amount=observed, lower_bound=lower, upper_bound=upper,
        uncertainty=uncertainty, evidence_json=json.dumps(evidence, separators=(",", ":")),
    )
    db.add(row)
    db.flush()
    event(db, user.merchant_id, "insight.forecast_created", {
        "insight_id": row.id, "horizon_days": row.horizon_days,
        "observed_payment_count": row.observed_payment_count,
        "forecast_amount": row.forecast_amount,
    })
    db.commit()
    return insight_output(row)


@router.get("/insights/forecasts")
def list_forecasts(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(FinancialInsight).where(
        FinancialInsight.merchant_id == user.merchant_id,
    ).order_by(FinancialInsight.created_at.desc()).limit(100)).all()
    return [insight_output(row) for row in rows]

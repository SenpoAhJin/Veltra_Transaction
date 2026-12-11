"""Versioned merchant risk rules and evidence-backed review decisions."""
from __future__ import annotations

import hashlib
import json
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app import (
    PaymentIntent, RiskAssessment, RiskAssessmentIn, RiskReview,
    RiskReviewDecisionIn, RiskRule, RiskRuleIn, User, current_user, event,
    get_db, set_db_context, utcnow,
)

router = APIRouter(prefix="/v1")


def latest_rules(db: Session, merchant_id: str) -> list[RiskRule]:
    rows = db.scalars(select(RiskRule).where(
        RiskRule.merchant_id == merchant_id,
    ).order_by(RiskRule.rule_key, RiskRule.version.desc())).all()
    by_key: dict[str, RiskRule] = {}
    for row in rows:
        by_key.setdefault(row.rule_key, row)
    return list(by_key.values())


def assessment_output(db: Session, row: RiskAssessment) -> dict:
    set_db_context(db, merchant_id=row.merchant_id)
    review = db.scalar(select(RiskReview).where(
        RiskReview.merchant_id == row.merchant_id,
        RiskReview.assessment_id == row.id,
    ))
    return {
        "id": row.id, "payment_intent_id": row.payment_intent_id,
        "amount": row.amount, "score": row.score, "decision": row.decision,
        "reasons": json.loads(row.reasons_json), "ruleset_hash": row.ruleset_hash,
        "created_at": row.created_at,
        "review": review_output(db, review) if review else None,
        "livemode": False,
    }


def review_output(db: Session, row: RiskReview) -> dict:
    assessment = db.get(RiskAssessment, row.assessment_id)
    return {
        "id": row.id, "assessment_id": row.assessment_id,
        "payment_intent_id": assessment.payment_intent_id if assessment else None,
        "status": row.status, "decision_note": row.decision_note,
        "reviewed_by": row.reviewed_by, "created_at": row.created_at,
        "reviewed_at": row.reviewed_at,
    }


@router.post("/risk/rules", status_code=201)
def create_risk_rule(body: RiskRuleIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    rule_key = body.rule_key.strip()
    name = body.name.strip()
    if not rule_key or not name:
        raise HTTPException(422, "Rule key and name cannot be blank")
    if body.rule_type not in {"amount_threshold", "payment_velocity"}:
        raise HTTPException(422, "Rule type must be amount_threshold or payment_velocity")
    if body.rule_type == "payment_velocity" and body.window_minutes < 1:
        raise HTTPException(422, "Payment velocity rules require a lookback window")
    if body.rule_type == "amount_threshold" and body.window_minutes != 0:
        raise HTTPException(422, "Amount threshold rules do not use a lookback window")
    prior_version = db.scalar(select(func.max(RiskRule.version)).where(
        RiskRule.merchant_id == user.merchant_id,
        RiskRule.rule_key == rule_key,
    )) or 0
    row = RiskRule(
        merchant_id=user.merchant_id, rule_key=rule_key, version=prior_version + 1,
        name=name, rule_type=body.rule_type, threshold=body.threshold,
        window_minutes=body.window_minutes, points=body.points,
        enabled=body.enabled, created_by=user.id,
    )
    db.add(row)
    db.flush()
    event(db, user.merchant_id, "risk.rule_version_created", {
        "rule_key": row.rule_key, "version": row.version,
        "rule_type": row.rule_type, "enabled": row.enabled,
    })
    db.commit()
    return {"id": row.id, "rule_key": row.rule_key, "version": row.version,
            "name": row.name, "rule_type": row.rule_type,
            "threshold": row.threshold, "window_minutes": row.window_minutes,
            "points": row.points, "enabled": row.enabled, "created_at": row.created_at}


@router.get("/risk/rules")
def list_risk_rules(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(RiskRule).where(
        RiskRule.merchant_id == user.merchant_id,
    ).order_by(RiskRule.rule_key, RiskRule.version.desc())).all()
    return [{"id": row.id, "rule_key": row.rule_key, "version": row.version,
             "name": row.name, "rule_type": row.rule_type,
             "threshold": row.threshold, "window_minutes": row.window_minutes,
             "points": row.points, "enabled": row.enabled, "created_at": row.created_at}
            for row in rows]


@router.post("/risk/assessments", status_code=201)
def assess_payment(body: RiskAssessmentIn,
                   user: User = Depends(current_user), db: Session = Depends(get_db)):
    payment = db.scalar(select(PaymentIntent).where(
        PaymentIntent.id == body.payment_intent_id,
        PaymentIntent.merchant_id == user.merchant_id,
    ))
    if not payment:
        raise HTTPException(404, "Payment not found")
    rules = latest_rules(db, user.merchant_id)
    ruleset = [{
        "rule_key": rule.rule_key, "version": rule.version, "name": rule.name,
        "rule_type": rule.rule_type, "threshold": rule.threshold,
        "window_minutes": rule.window_minutes, "points": rule.points,
        "enabled": rule.enabled,
    } for rule in rules]
    ruleset_hash = hashlib.sha256(json.dumps(
        ruleset, sort_keys=True, separators=(",", ":"),
    ).encode()).hexdigest()
    existing = db.scalar(select(RiskAssessment).where(
        RiskAssessment.merchant_id == user.merchant_id,
        RiskAssessment.payment_intent_id == payment.id,
        RiskAssessment.ruleset_hash == ruleset_hash,
    ))
    if existing:
        return assessment_output(db, existing)

    score = 0
    reasons = []
    for rule in rules:
        if not rule.enabled:
            continue
        if rule.rule_type == "amount_threshold":
            observed = payment.amount
        else:
            cutoff = payment.created_at - timedelta(minutes=rule.window_minutes)
            observed = db.scalar(select(func.count()).select_from(PaymentIntent).where(
                PaymentIntent.merchant_id == user.merchant_id,
                PaymentIntent.created_at >= cutoff,
                PaymentIntent.created_at <= payment.created_at,
            )) or 0
        triggered = observed >= rule.threshold
        if triggered:
            score += rule.points
            reasons.append({
                "rule_key": rule.rule_key, "version": rule.version,
                "name": rule.name, "observed": int(observed),
                "threshold": rule.threshold, "points": rule.points,
            })
    score = min(100, score)
    decision = "block" if score >= 100 else "review" if score >= 50 else "allow"
    row = RiskAssessment(
        merchant_id=user.merchant_id, payment_intent_id=payment.id,
        ruleset_hash=ruleset_hash, amount=payment.amount, score=score,
        decision=decision, reasons_json=json.dumps(reasons, separators=(",", ":")),
    )
    db.add(row)
    db.flush()
    if decision in {"review", "block"}:
        db.add(RiskReview(merchant_id=user.merchant_id, assessment_id=row.id, status="pending"))
    event(db, user.merchant_id, "risk.payment_assessed", {
        "assessment_id": row.id, "payment_intent_id": payment.id,
        "score": row.score, "decision": decision, "reason_count": len(reasons),
    })
    db.commit()
    return assessment_output(db, row)


@router.get("/risk/assessments")
def list_assessments(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(RiskAssessment).where(
        RiskAssessment.merchant_id == user.merchant_id,
    ).order_by(RiskAssessment.created_at.desc()).limit(200)).all()
    return [assessment_output(db, row) for row in rows]


@router.get("/risk/reviews")
def list_reviews(status: str = "pending", user: User = Depends(current_user), db: Session = Depends(get_db)):
    if status not in {"pending", "approved", "rejected", "all"}:
        raise HTTPException(422, "Status must be pending, approved, rejected or all")
    query = select(RiskReview).where(RiskReview.merchant_id == user.merchant_id)
    if status != "all":
        query = query.where(RiskReview.status == status)
    rows = db.scalars(query.order_by(RiskReview.created_at.desc()).limit(200)).all()
    return [review_output(db, row) for row in rows]


@router.post("/risk/reviews/{review_id}/decision")
def decide_risk_review(review_id: str, body: RiskReviewDecisionIn,
                       user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.outcome not in {"approved", "rejected"}:
        raise HTTPException(422, "Review outcome must be approved or rejected")
    note = body.note.strip()
    if len(note) < 3:
        raise HTTPException(422, "A decision note is required")
    row = db.scalar(select(RiskReview).where(
        RiskReview.id == review_id, RiskReview.merchant_id == user.merchant_id,
    ).with_for_update())
    if not row:
        raise HTTPException(404, "Review not found")
    if row.status != "pending":
        if row.status == body.outcome and row.decision_note == note:
            return review_output(db, row)
        raise HTTPException(409, "Review already has a different decision")
    row.status = body.outcome
    row.decision_note = note
    row.reviewed_by = user.id
    row.reviewed_at = utcnow()
    event(db, user.merchant_id, "risk.review_decided", {
        "review_id": row.id, "assessment_id": row.assessment_id,
        "outcome": row.status, "reviewed_by": user.id,
    })
    db.commit()
    return review_output(db, row)

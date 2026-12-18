"""Synthetic verification only; never accepts identity documents or real identities."""
from datetime import datetime, timedelta, timezone
import json
from typing import Literal, Protocol
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from backend.app import Base, Merchant, User, current_user, event, get_db, set_db_context, utcnow

router = APIRouter(tags=['Synthetic identity'])


class VerificationCase(Base):
    __tablename__ = 'verification_cases'
    merchant_id: Mapped[str] = mapped_column(ForeignKey('merchants.id'), primary_key=True)
    state: Mapped[str] = mapped_column(String(40), default='NOT_STARTED', nullable=False)
    business_label: Mapped[str] = mapped_column(String(100), default='', nullable=False)
    individual_reference: Mapped[str] = mapped_column(String(80), default='', nullable=False)
    ownership_reference: Mapped[str] = mapped_column(String(80), default='', nullable=False)
    reviewer_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    requirements: Mapped[str] = mapped_column(Text, default='["synthetic_business", "synthetic_individual", "synthetic_ownership"]', nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class VerificationHistory(Base):
    __tablename__ = 'verification_history'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey('merchants.id'), index=True, nullable=False)
    actor_id: Mapped[str] = mapped_column(String(36), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(24), nullable=False)
    previous_state: Mapped[str] = mapped_column(String(40), nullable=False)
    resulting_state: Mapped[str] = mapped_column(String(40), nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SyntheticProvider(Protocol):
    def validate(self, individual_reference: str, ownership_reference: str) -> bool: ...


class LocalSyntheticProvider:
    def validate(self, individual_reference: str, ownership_reference: str) -> bool:
        return individual_reference.startswith('syn_person_') and ownership_reference.startswith('syn_owner_')


class Submission(BaseModel):
    # References rather than arbitrary documents, names, IDs or biometrics.
    business_label: str = Field(regex=r'^syn_business_[a-zA-Z0-9_-]{1,64}$')
    individual_reference: str = Field(regex=r'^syn_person_[a-zA-Z0-9_-]{1,64}$')
    ownership_reference: str = Field(regex=r'^syn_owner_[a-zA-Z0-9_-]{1,64}$')

    class Config:
        extra = 'forbid'


class Decision(BaseModel):
    action: Literal['assign', 'request_information', 'approve', 'reject', 'restrict', 'expire', 'reopen']
    reason: str = Field(min_length=5, max_length=500)
    requirements: list[Literal['synthetic_business', 'synthetic_individual', 'synthetic_ownership']] | None = Field(default=None, min_items=1, max_items=3)


def effective_state(row):
    if row and row.state == 'VERIFIED' and row.expires_at:
        expiry = row.expires_at.replace(tzinfo=timezone.utc) if row.expires_at.tzinfo is None else row.expires_at
        if expiry <= utcnow():
            return 'EXPIRED'
    return row.state if row else 'NOT_STARTED'


def require_charge_capability(db, merchant_id):
    # Existing synthetic merchants retain the historical simulator until onboarding starts.
    # Once enrolled, every charge path (including hosted checkout and billing) is governed.
    db.scalar(select(Merchant).where(Merchant.id == merchant_id).with_for_update(key_share=True))
    row = db.execute(select(VerificationCase.state, VerificationCase.expires_at).where(
        VerificationCase.merchant_id == merchant_id)).first()
    if row and effective_state(row) != 'VERIFIED':
        raise HTTPException(403, 'Synthetic identity verification required before capture')


def snapshot(row):
    state = effective_state(row)
    return {'mode': 'synthetic', 'state': state,
            'enrolled': row is not None,
            'charge_capability': 'active' if row is None or state == 'VERIFIED' else 'suspended',
            'requirements': json.loads(row.requirements) if row else ['synthetic_business', 'synthetic_individual', 'synthetic_ownership'],
            'business_label': row.business_label if row else '',
            'reviewer_id': row.reviewer_id if row else None,
            'expires_at': row.expires_at if row else None}


def record(db, row, actor, before, reason):
    row.updated_at = utcnow()
    db.add(VerificationHistory(merchant_id=row.merchant_id, actor_id=actor.id,
        actor_role=actor.role, previous_state=before, resulting_state=row.state, reason=reason))
    event(db, row.merchant_id, 'identity.verification_changed',
          {'previous_state': before, 'state': row.state, 'actor_id': actor.id,
           'requirements': json.loads(row.requirements), 'purpose': 'sandbox_capture'})


@router.get('/v1/identity')
def identity(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return snapshot(db.get(VerificationCase, user.merchant_id))


@router.post('/v1/identity/submit')
def submit(body: Submission, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role != 'owner':
        raise HTTPException(403, 'Merchant owner required')
    # Serialize first submissions as well as resubmissions on a stable existing row.
    db.scalar(select(Merchant).where(Merchant.id == user.merchant_id).with_for_update(key_share=True))
    row = db.get(VerificationCase, user.merchant_id)
    before = effective_state(row)
    if before not in {'NOT_STARTED', 'ADDITIONAL_INFORMATION_REQUIRED', 'REJECTED', 'EXPIRED'}:
        raise HTTPException(409, 'Verification cannot be submitted in this state')
    if not LocalSyntheticProvider().validate(body.individual_reference, body.ownership_reference):
        raise HTTPException(422, 'Synthetic references required')
    if not row:
        row = VerificationCase(merchant_id=user.merchant_id)
        db.add(row)
    row.business_label = body.business_label
    row.individual_reference = body.individual_reference
    row.ownership_reference = body.ownership_reference
    row.state, row.reviewer_id, row.expires_at = 'PENDING', None, None
    row.requirements = '["synthetic_business", "synthetic_individual", "synthetic_ownership"]'
    record(db, row, user, before, 'Synthetic verification submitted')
    db.commit()
    return snapshot(row)


@router.get('/v1/identity/history')
def history(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(VerificationHistory).where(
        VerificationHistory.merchant_id == user.merchant_id).order_by(VerificationHistory.created_at)).all()
    return [{'id': r.id, 'actor_id': r.actor_id, 'role': r.actor_role,
             'previous_state': r.previous_state, 'state': r.resulting_state,
             'reason': r.reason, 'created_at': r.created_at} for r in rows]


def platform_reviewer(user: User = Depends(current_user)):
    if user.role != 'platform_reviewer':
        raise HTTPException(403, 'Platform reviewer required')
    return user


@router.get('/v1/admin/identity')
def review_queue(purpose: Literal['sandbox_capture'], state: str = 'all',
                 actor: User = Depends(platform_reviewer), db: Session = Depends(get_db)):
    # One supported purpose; this role exposes no payments, contacts or documents.
    states = {'PENDING', 'UNDER_REVIEW', 'ADDITIONAL_INFORMATION_REQUIRED',
              'VERIFIED', 'REJECTED', 'EXPIRED', 'RESTRICTED'}
    if state != 'all' and state not in states:
        raise HTTPException(422, 'Unsupported verification state')
    query = select(VerificationCase).where(VerificationCase.merchant_id != actor.merchant_id)
    if state != 'all':
        query = query.where(VerificationCase.state == state)
    rows = db.scalars(query.order_by(VerificationCase.updated_at, VerificationCase.merchant_id).limit(100)).all()
    return [{'merchant_id': row.merchant_id, 'purpose': purpose, **snapshot(row)} for row in rows]


@router.get('/v1/admin/identity/{merchant_id}')
def review_case(merchant_id: str, purpose: Literal['sandbox_capture'],
                actor: User = Depends(platform_reviewer), db: Session = Depends(get_db)):
    if merchant_id == actor.merchant_id:
        raise HTTPException(403, 'Self review is forbidden')
    set_db_context(db, merchant_id=merchant_id)
    row = db.get(VerificationCase, merchant_id)
    if not row:
        raise HTTPException(404, 'Verification case not found')
    rows = db.scalars(select(VerificationHistory).where(
        VerificationHistory.merchant_id == merchant_id).order_by(VerificationHistory.created_at)).all()
    return {'merchant_id': merchant_id, 'purpose': purpose, **snapshot(row),
            'history': [{'actor_id': r.actor_id, 'role': r.actor_role,
                         'previous_state': r.previous_state, 'state': r.resulting_state,
                         'reason': r.reason, 'created_at': r.created_at} for r in rows]}


@router.post('/v1/admin/identity/{merchant_id}/review')
def review(merchant_id: str, body: Decision, actor: User = Depends(platform_reviewer),
           db: Session = Depends(get_db)):
    if merchant_id == actor.merchant_id:
        raise HTTPException(403, 'Self review is forbidden')
    # Purpose-limited cross-tenant access follows platform role authorization.
    set_db_context(db, merchant_id=merchant_id)
    db.scalar(select(Merchant).where(Merchant.id == merchant_id).with_for_update(key_share=True))
    row = db.scalar(select(VerificationCase).where(
        VerificationCase.merchant_id == merchant_id).with_for_update())
    if not row:
        raise HTTPException(404, 'Verification case not found')
    before = effective_state(row)
    if body.action == 'assign':
        if before != 'PENDING':
            raise HTTPException(409, 'Only pending cases can be assigned')
        row.reviewer_id, row.state = actor.id, 'UNDER_REVIEW'
    elif body.action == 'reopen':
        if before != 'RESTRICTED':
            raise HTTPException(409, 'Only restricted cases can be reopened')
        row.state, row.reviewer_id = 'ADDITIONAL_INFORMATION_REQUIRED', None
    elif body.action == 'restrict':
        if before == 'RESTRICTED':
            raise HTTPException(409, 'Case already restricted')
        row.state = 'RESTRICTED'
    elif body.action == 'expire':
        if row.state != 'VERIFIED':
            raise HTTPException(409, 'Only verified cases expire')
        row.state = 'EXPIRED'
    else:
        if before != 'UNDER_REVIEW' or row.reviewer_id != actor.id:
            raise HTTPException(409, 'Decision requires assigned reviewer and active review')
        row.state = {'approve': 'VERIFIED', 'reject': 'REJECTED',
                     'request_information': 'ADDITIONAL_INFORMATION_REQUIRED'}[body.action]
        if body.action == 'approve':
            row.expires_at = utcnow() + timedelta(days=30)
            row.requirements = '[]'
        elif body.action == 'request_information':
            row.requirements = json.dumps(sorted(set(body.requirements or [
                'synthetic_business', 'synthetic_individual', 'synthetic_ownership'])))
    record(db, row, actor, before, body.reason)
    result = snapshot(row)
    db.commit()
    return result


@router.get('/identity', response_class=HTMLResponse, include_in_schema=False)
def identity_console():
    from backend.app import UI_DIR
    return HTMLResponse((UI_DIR / "operations.html").read_text(encoding="utf-8"))

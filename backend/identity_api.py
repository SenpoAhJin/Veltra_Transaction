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


def effective_state(row):
    if row and row.state == 'VERIFIED' and row.expires_at:
        expiry = row.expires_at.replace(tzinfo=timezone.utc) if row.expires_at.tzinfo is None else row.expires_at
        if expiry <= utcnow():
            return 'EXPIRED'
    return row.state if row else 'NOT_STARTED'


def require_charge_capability(db, merchant_id):
    # Existing synthetic merchants retain the historical simulator until onboarding starts.
    # Once enrolled, every charge path (including hosted checkout and billing) is governed.
    db.scalar(select(Merchant).where(Merchant.id == merchant_id).with_for_update())
    row = db.scalar(select(VerificationCase).where(
        VerificationCase.merchant_id == merchant_id).with_for_update())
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
          {'previous_state': before, 'state': row.state, 'actor_id': actor.id})


@router.get('/v1/identity')
def identity(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return snapshot(db.get(VerificationCase, user.merchant_id))


@router.post('/v1/identity/submit')
def submit(body: Submission, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role != 'owner':
        raise HTTPException(403, 'Merchant owner required')
    # Serialize first submissions as well as resubmissions on a stable existing row.
    db.scalar(select(Merchant).where(Merchant.id == user.merchant_id).with_for_update())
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


@router.post('/v1/admin/identity/{merchant_id}/review')
def review(merchant_id: str, body: Decision, actor: User = Depends(platform_reviewer),
           db: Session = Depends(get_db)):
    if merchant_id == actor.merchant_id:
        raise HTTPException(403, 'Self review is forbidden')
    # Purpose-limited cross-tenant access follows platform role authorization.
    set_db_context(db, merchant_id=merchant_id)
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
            row.requirements = '["synthetic_business", "synthetic_individual", "synthetic_ownership"]'
    record(db, row, actor, before, body.reason)
    result = snapshot(row)
    db.commit()
    return result


@router.get('/identity', response_class=HTMLResponse, include_in_schema=False)
def identity_console():
    return '''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Veltra · Synthetic identity</title>
<style>body{font:16px system-ui;background:#eef3fa;color:#14223e;margin:0}main{max-width:850px;margin:auto;padding:24px}section{background:white;border-radius:12px;padding:24px;margin:20px 0}input,select,button{font:inherit;box-sizing:border-box;padding:12px;margin:6px 0;width:100%}button{background:#214fbd;color:white;border:0;border-radius:6px;cursor:pointer}label{display:block}pre{white-space:pre-wrap;overflow-wrap:anywhere}a{color:#214fbd}</style>
<main><a href="/">← Merchant dashboard</a><h1>Synthetic identity verification</h1>
<p>Sandbox only. Use fictional reference labels. Never enter real names, government IDs or documents.</p>
<p id="message" role="status" aria-live="polite"></p>
<section><h2>Verification status</h2><button id="refresh">Refresh status and history</button><pre id="status">Sign in on the merchant dashboard first.</pre><h3>Review history</h3><pre id="history"></pre></section>
<section><h2>Submit or renew verification</h2><form id="submit">
<label>Business reference<input name="business_label" required pattern="syn_business_[a-zA-Z0-9_-]{1,64}" value="syn_business_demo"></label>
<label>Individual reference<input name="individual_reference" required pattern="syn_person_[a-zA-Z0-9_-]{1,64}" value="syn_person_demo"></label>
<label>Ownership reference<input name="ownership_reference" required pattern="syn_owner_[a-zA-Z0-9_-]{1,64}" value="syn_owner_demo"></label>
<button>Submit for review</button></form></section>
<section id="admin" hidden><h2>Platform review</h2><p>Requires an operator-provisioned reviewer role. Self review is forbidden.</p>
<form id="review"><label>Merchant ID<input name="merchant" required></label>
<label>Action<select name="action"><option>assign</option><option>request_information</option><option>approve</option><option>reject</option><option>restrict</option><option>reopen</option><option>expire</option></select></label>
<label>Review reason<input name="reason" required minlength="5" maxlength="500"></label><button>Record review decision</button></form><pre id="reviewresult"></pre></section>
<script>
const el=id=>document.getElementById(id);
async function api(path,body){const r=await fetch(path,{method:body?'POST':'GET',headers:{'Authorization':'Bearer '+localStorage.getItem('veltra_token'),'Content-Type':'application/json'},...(body?{body:JSON.stringify(body)}:{})});const x=await r.json();if(!r.ok)throw Error(typeof x.detail==='string'?x.detail:JSON.stringify(x.detail));return x}
async function refresh(){try{const [me,status,history]=await Promise.all([api('/v1/me'),api('/v1/identity'),api('/v1/identity/history')]);el('admin').hidden=me.role!=='platform_reviewer';el('status').textContent=JSON.stringify(status,null,2);el('history').textContent=history.length?JSON.stringify(history,null,2):'No review records yet.';el('message').textContent='Status loaded.'}catch(e){el('message').textContent=e.message}}
el('refresh').onclick=refresh;
el('submit').onsubmit=async e=>{e.preventDefault();try{await api('/v1/identity/submit',Object.fromEntries(new FormData(e.target)));await refresh();el('message').textContent='Submitted for review. New captures are suspended until approval.'}catch(err){el('message').textContent=err.message}};
el('review').onsubmit=async e=>{e.preventDefault();try{const data=Object.fromEntries(new FormData(e.target));const merchant=data.merchant;delete data.merchant;el('reviewresult').textContent=JSON.stringify(await api('/v1/admin/identity/'+encodeURIComponent(merchant)+'/review',data),null,2);el('message').textContent='Review decision recorded.'}catch(err){el('message').textContent=err.message}};refresh();
</script></main></html>'''

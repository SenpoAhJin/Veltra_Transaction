"""Synthetic request tracking on immutable governance history. No automatic erasure."""
import json
import os
from datetime import timedelta
from uuid import uuid4
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app import Customer, PaymentIntent, User, get_db, utcnow
from backend.governance_api import GovernanceAudit, ReasonIn, privacy_role, record

router = APIRouter(prefix='/v1/privacy', tags=['Synthetic privacy engineering'])


class RequestIn(ReasonIn):
    customer_id: str = Field(min_length=36, max_length=36)
    kind: Literal['customer_export', 'contact_anonymization']


class VerificationIn(ReasonIn):
    password: str = Field(min_length=1, max_length=256)
    code: str | None = Field(default=None, max_length=100)
    evidence_reference: str = Field(regex=r'^syn_[A-Za-z0-9_-]{1,76}$')


def customer_lock(db, merchant, identifier):
    row = db.scalar(select(Customer).where(Customer.id == identifier, Customer.merchant_id == merchant)
                    .with_for_update().execution_options(populate_existing=True))
    if row is None: raise HTTPException(404, 'Customer not found')
    return row


def on_hold(db, merchant, customer_id):
    row = db.scalar(select(GovernanceAudit).where(GovernanceAudit.merchant_id == merchant,
        GovernanceAudit.entity_id == customer_id, GovernanceAudit.action == 'privacy.hold')
        .order_by(GovernanceAudit.created_at.desc(), GovernanceAudit.id.desc()).limit(1))
    return bool(row and json.loads(row.resulting_state)['enabled'])


def request_state(db, merchant, identifier):
    row = db.scalar(select(GovernanceAudit).where(GovernanceAudit.merchant_id == merchant,
        GovernanceAudit.entity_id == identifier, GovernanceAudit.action == 'privacy.request')
        .order_by(GovernanceAudit.created_at.desc(), GovernanceAudit.id.desc()).limit(1))
    if row is None: raise HTTPException(404, 'Privacy request not found')
    return json.loads(row.resulting_state)


@router.post('/requests', status_code=201)
def create_request(body: RequestIn, user: User = Depends(privacy_role), db: Session = Depends(get_db)):
    customer_lock(db, user.merchant_id, body.customer_id)
    identifier = str(uuid4())
    state = {'id': identifier, 'customer_id': body.customer_id, 'kind': body.kind,
             'status': 'pending_verification', 'mode': 'synthetic'}
    record(db, user, user.merchant_id, identifier, 'privacy.request', body.reason, {}, state)
    db.commit()
    return state


@router.get('/requests/{request_id}')
def read_request(request_id: str, user: User = Depends(privacy_role), db: Session = Depends(get_db)):
    return request_state(db, user.merchant_id, request_id)


@router.post('/requests/{request_id}/verify')
def verify_request(request_id: str, body: VerificationIn, user: User = Depends(privacy_role), db: Session = Depends(get_db)):
    from backend.security_api import proof
    proof(db, user, body.password, body.code)
    state = request_state(db, user.merchant_id, request_id)
    customer_lock(db, user.merchant_id, state['customer_id'])
    state = request_state(db, user.merchant_id, request_id)
    if state['status'] != 'pending_verification': raise HTTPException(409, 'Request is not awaiting verification')
    updated = {**state, 'status': 'synthetic_verified', 'verified_by': user.id,
               'evidence_reference': body.evidence_reference}
    record(db, user, user.merchant_id, request_id, 'privacy.request', body.reason, state, updated)
    db.commit()
    return updated


@router.post('/customers/{customer_id}/holds/{action}')
def change_hold(customer_id: str, action: Literal['enable', 'release'], body: VerificationIn,
                user: User = Depends(privacy_role), db: Session = Depends(get_db)):
    from backend.security_api import proof
    proof(db, user, body.password, body.code)
    customer_lock(db, user.merchant_id, customer_id)
    before = on_hold(db, user.merchant_id, customer_id)
    state = {'enabled': action == 'enable', 'evidence_reference': body.evidence_reference}
    record(db, user, user.merchant_id, customer_id, 'privacy.hold', body.reason, {'enabled': before}, state)
    db.commit()
    return {'customer_id': customer_id, **state, 'mode': 'synthetic'}


def customer_export(db, user, customer):
    # A customer request never exports other customers or reusable auth material.
    payments = db.execute(select(PaymentIntent.id, PaymentIntent.amount, PaymentIntent.currency, PaymentIntent.status)
        .where(PaymentIntent.merchant_id == user.merchant_id, PaymentIntent.customer_id == customer.id)
        .order_by(PaymentIntent.id).limit(1001)).all()
    if len(payments) > 1000:
        raise HTTPException(409, 'Export exceeds the bounded synchronous workflow; operator review required')
    return {'customer': {'id': customer.id, 'name': customer.name, 'email': customer.email},
            'payments': [dict(row._mapping) for row in payments],
            'scope': 'Synthetic contact and linked payment summary; statutory completeness requires qualified review.'}


@router.post('/requests/{request_id}/fulfill')
def fulfill_request(request_id: str, body: ReasonIn, user: User = Depends(privacy_role), db: Session = Depends(get_db)):
    state = request_state(db, user.merchant_id, request_id)
    customer = customer_lock(db, user.merchant_id, state['customer_id'])
    state = request_state(db, user.merchant_id, request_id)
    if state['status'] != 'synthetic_verified': raise HTTPException(409, 'Verified request required')
    if state['kind'] == 'contact_anonymization':
        if on_hold(db, user.merchant_id, customer.id): raise HTTPException(409, 'Contact is under an active hold')
        customer.name = 'Anonymized synthetic customer'
        customer.email = 'anonymized-' + customer.id + '@example.invalid'
        result = {'contact_redacted': True, 'financial_history_retained': True}
    else:
        result = customer_export(db, user, customer)
    updated = {**state, 'status': 'fulfilled'}
    # Never include exported contact values in the immutable audit record.
    record(db, user, user.merchant_id, request_id, 'privacy.request', body.reason, state, updated)
    db.commit()
    return {'request': updated, 'result': result}


@router.get('/retention/dry-run')
def retention_dry_run(user: User = Depends(privacy_role), db: Session = Depends(get_db)):
    raw = os.getenv('VELTRA_SYNTHETIC_RETENTION_JSON', '')
    days, candidates, held = None, [], 0
    if raw:
        try:
            if len(raw) > 1024: raise ValueError()
            policy = json.loads(raw)
            if set(policy) != {'contact_days', 'approval_reference'}: raise ValueError()
            days = policy['contact_days']
            if type(days) is not int or not 1 <= days <= 36500: raise ValueError()
            import re
            if not re.fullmatch(r'syn_[A-Za-z0-9_-]{1,76}', policy['approval_reference']): raise ValueError()
        except (ValueError, TypeError, KeyError):
            raise HTTPException(503, 'Synthetic retention policy configuration is invalid') from None
        rows = db.scalars(select(Customer).where(Customer.merchant_id == user.merchant_id,
            Customer.created_at < utcnow() - timedelta(days=days),
            ~Customer.email.like('anonymized-%@example.invalid'))
            .order_by(Customer.created_at, Customer.id).limit(1001)).all()
        if len(rows) > 1000:
            raise HTTPException(409, 'Dry run exceeds the bounded synchronous workflow; operator review required')
        for row in rows:
            if on_hold(db, user.merchant_id, row.id): held += 1
            else: candidates.append({'customer_id': row.id, 'proposed_action': 'verified_request_contact_anonymization'})
    record(db, user, user.merchant_id, user.merchant_id, 'privacy.retention_dry_run',
           'Synthetic retention dry run; no records changed', {}, {'candidate_count': len(candidates), 'held_count': held})
    db.commit()
    return {'mode': 'synthetic', 'policy_status': 'synthetic_dry_run_only' if days else 'inactive_pending_owner_and_qualified_review',
            'retention_days': days, 'automatic_deletion': False, 'candidates': candidates, 'held_count': held,
            'financial_deletion_allowed': False, 'legal_hold_enforced': True}

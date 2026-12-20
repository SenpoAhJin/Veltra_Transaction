"""Purpose-scoped oversight and synthetic customer privacy; no legal approvals implied."""
from datetime import datetime
import json
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, String, Text, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from backend.app import (Base,Customer,Merchant,User,PaymentIntent,Refund,LedgerEntry,OutboxEvent,
    WebhookEndpoint,current_user,event,get_db,set_db_context,utcnow)
from backend.connect_api import output
from backend.identity_api import VerificationCase, VerificationHistory

router=APIRouter(tags=['Sandbox governance'])


class GovernanceAudit(Base):
    __tablename__='governance_audit'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid4()))
    merchant_id: Mapped[str]=mapped_column(ForeignKey('merchants.id'),nullable=False,index=True)
    actor_id: Mapped[str]=mapped_column(String(36),nullable=False)
    role: Mapped[str]=mapped_column(String(24),nullable=False)
    entity_id: Mapped[str]=mapped_column(String(36),nullable=False)
    action: Mapped[str]=mapped_column(String(60),nullable=False)
    reason: Mapped[str]=mapped_column(String(500),nullable=False)
    previous_state: Mapped[str]=mapped_column(Text,nullable=False)
    resulting_state: Mapped[str]=mapped_column(Text,nullable=False)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,default=utcnow)


class ReasonIn(BaseModel):
    reason: str=Field(min_length=5,max_length=500)


def privacy_role(user:User=Depends(current_user)):
    if user.role not in {'owner','privacy_officer'}:raise HTTPException(403,'Privacy role required')
    return user


def admin_role(user:User=Depends(current_user)):
    if user.role!='platform_admin':raise HTTPException(403,'Platform administrator required')
    return user


@router.get('/v1/admin/integrations')
def integrations(user: User = Depends(admin_role)):
    from backend.integrations import integration_status
    return integration_status()


def record(db,user,merchant,entity,action,reason,before,after):
    db.add(GovernanceAudit(merchant_id=merchant,actor_id=user.id,role=user.role,entity_id=entity,
        action=action,reason=reason,previous_state=json.dumps(before),resulting_state=json.dumps(after)))


def data_inventory():
    credentials={'users','sessions','account_challenges','idempotency_records','billing_idempotency','webhook_endpoints',
        'api_credentials','mfa_credentials','payment_method_consents','subscription_method_bindings'}
    financial={'credit_notes','payment_intents','refunds','ledger_entries','ledger_transactions','invoices','invoice_line_items',
        'subscriptions','subscription_changes','disputes','dispute_evidence','settlement_batches','settlement_rows','connect_allocations','connect_compensations','connect_payouts',
        'payment_attempts','provider_event_inbox','payment_links'}
    return [{'table':name,'category':'credentials' if name in credentials else 'financial' if name in financial else 'synthetic_contact' if name=='customers' else 'operational',
             'retention':'Retain until approved retention policy exists' if name!='customers' else 'Owner/privacy officer may anonymize synthetic contact fields; stable IDs remain',
             'automatic_deletion':False} for name in sorted(Base.metadata.tables)]


@router.get('/v1/privacy')
def privacy_inventory(user:User=Depends(privacy_role),db:Session=Depends(get_db)):
    audit=db.scalars(select(GovernanceAudit).where(GovernanceAudit.merchant_id==user.merchant_id,
        GovernanceAudit.action.like('privacy.%')).order_by(GovernanceAudit.created_at.desc()).limit(100)).all()
    return {'inventory':data_inventory(),'audit':[output(a) for a in audit],
            'policy_status':'Commercial retention periods and legal bases require approval; automatic deletion is disabled.',
            'supported_deletion':'Synthetic customer contact anonymization only; immutable financial and audit records are retained.'}


@router.post('/v1/privacy/export')
def export(body:ReasonIn,user:User=Depends(privacy_role),db:Session=Depends(get_db)):
    # Explicit allowlist avoids credential tables, signing secrets and session hashes.
    models=[Customer,PaymentIntent,Refund,LedgerEntry,VerificationCase,VerificationHistory]
    from backend.app import Invoice,Subscription,Dispute,SettlementBatch
    from backend.connect_api import ConnectAllocation,ConnectCompensation,ConnectPayout
    models += [Invoice,Subscription,Dispute,SettlementBatch,ConnectAllocation,ConnectCompensation,ConnectPayout]
    result={model.__tablename__:[output(row) for row in db.scalars(select(model).where(model.merchant_id==user.merchant_id).order_by(*model.__table__.primary_key.columns).limit(1001)).all()] for model in models}
    if any(len(rows)>1000 for rows in result.values()):
        raise HTTPException(409,'Export exceeds synchronous limit; use the paginated export workflow')
    record(db,user,user.merchant_id,user.merchant_id,'privacy.export',body.reason,{}, {'tables':list(result)})
    db.commit();return {'mode':'synthetic','merchant_id':user.merchant_id,'data':result,
        'scope':'Allowlisted merchant records; excludes credentials, sessions and signing secrets. Not a certified statutory access response.'}


@router.post('/v1/privacy/customers/{customer_id}/anonymize')
def anonymize(customer_id:str,body:ReasonIn,user:User=Depends(privacy_role),db:Session=Depends(get_db)):
    row=db.scalar(select(Customer).where(Customer.id==customer_id,Customer.merchant_id==user.merchant_id).with_for_update())
    if not row:raise HTTPException(404,'Customer not found')
    from backend.privacy_engineering import on_hold
    if on_hold(db,user.merchant_id,row.id):raise HTTPException(409,'Contact is under an active hold')
    row.name='Anonymized synthetic customer';row.email='anonymized-'+row.id+'@example.invalid'
    record(db,user,user.merchant_id,row.id,'privacy.customer_anonymized',body.reason,{'contact_redacted':False},{'contact_redacted':True,'financial_ids_retained':True})
    db.commit();return {'id':row.id,'contact_redacted':True,'financial_history_retained':True}


@router.get('/v1/admin/merchants')
def merchants(purpose:Literal['sandbox_operations'],user:User=Depends(admin_role),db:Session=Depends(get_db)):
    return [{'id':m.id,'name':m.name,'created_at':m.created_at} for m in db.scalars(select(Merchant).order_by(Merchant.created_at,Merchant.id).limit(100)).all()]


@router.post('/v1/admin/merchants/{merchant_id}/inspect')
def inspect_merchant(merchant_id:str,body:ReasonIn,user:User=Depends(admin_role),db:Session=Depends(get_db)):
    # Authorization precedes the single-target tenant context change.
    set_db_context(db,merchant_id=merchant_id)
    merchant=db.get(Merchant,merchant_id)
    if not merchant:raise HTTPException(404,'Merchant not found')
    from backend.app import Dispute,SettlementBatch,RiskReview,WebhookDeliveryJob
    from backend.automation_api import AutomationExecution
    def rows(model):return [output(row) for row in db.scalars(select(model).where(model.merchant_id==merchant_id).limit(100)).all()]
    endpoint_ids=list(db.scalars(select(WebhookEndpoint.id).where(WebhookEndpoint.merchant_id==merchant_id)).all())
    jobs=db.scalars(select(WebhookDeliveryJob).where(WebhookDeliveryJob.endpoint_id.in_(endpoint_ids)).limit(100)).all() if endpoint_ids else []
    result={'merchant':{'id':merchant.id,'name':merchant.name},'disputes':rows(Dispute),'settlements':rows(SettlementBatch),
        'risk_reviews':rows(RiskReview),'automation':rows(AutomationExecution),
        'webhook_deliveries':[{'event_id':r.event_id,'status':r.status,'attempt_count':r.attempt_count} for r in jobs],
        'audit':rows(GovernanceAudit)}
    case=db.get(VerificationCase,merchant_id)
    result['identity_state']=case.state if case else 'NOT_STARTED'
    record(db,user,merchant_id,merchant_id,'admin.merchant_inspected',body.reason,{}, {'purpose':'sandbox_operations','sections':list(result)})
    db.commit();return result


class InvestigationIn(ReasonIn):
    entity_type: Literal['merchant','dispute','settlement','risk_review','automation']
    entity_id: str=Field(min_length=1,max_length=36)
    outcome: Literal['open','reviewed','escalated']


@router.post('/v1/admin/merchants/{merchant_id}/investigations')
def investigate(merchant_id:str,body:InvestigationIn,user:User=Depends(admin_role),db:Session=Depends(get_db)):
    set_db_context(db,merchant_id=merchant_id)
    from backend.app import Dispute,SettlementBatch,RiskReview
    from backend.automation_api import AutomationExecution
    models={'merchant':Merchant,'dispute':Dispute,'settlement':SettlementBatch,'risk_review':RiskReview,'automation':AutomationExecution}
    model=models[body.entity_type]
    entity=db.get(model,body.entity_id)
    tenant=entity.id if isinstance(entity,Merchant) else getattr(entity,'merchant_id',None)
    if not entity or tenant!=merchant_id:raise HTTPException(404,'Entity not found')
    previous=db.scalar(select(GovernanceAudit).where(GovernanceAudit.merchant_id==merchant_id,GovernanceAudit.entity_id==body.entity_id,
        GovernanceAudit.action=='admin.investigation').order_by(GovernanceAudit.created_at.desc()))
    record(db,user,merchant_id,body.entity_id,'admin.investigation',body.reason,
           json.loads(previous.resulting_state) if previous else {}, {'outcome':body.outcome,'entity_type':body.entity_type})
    db.commit();return {'entity_id':body.entity_id,'outcome':body.outcome}

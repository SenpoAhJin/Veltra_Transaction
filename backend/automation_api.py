"""Approved, non-financial event automation with immutable versioned policy."""
from datetime import datetime
import json
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, conint
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, exists, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from backend.app import Base, Merchant, OutboxEvent, User, current_user, event, get_db, utcnow
from backend.connect_api import owner, output

router=APIRouter(prefix='/v1/automate',tags=['Sandbox Automate'])


class AutomationControl(Base):
    __tablename__='automation_controls'
    merchant_id: Mapped[str]=mapped_column(ForeignKey('merchants.id'),primary_key=True)
    stopped: Mapped[bool]=mapped_column(Boolean,nullable=False,default=True)


class AutomationRule(Base):
    __tablename__='automation_rules'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid4()))
    merchant_id: Mapped[str]=mapped_column(ForeignKey('merchants.id'),nullable=False,index=True)
    rule_key: Mapped[str]=mapped_column(String(80),nullable=False)
    version: Mapped[int]=mapped_column(Integer,nullable=False)
    trigger: Mapped[str]=mapped_column(String(100),nullable=False)
    minimum_amount: Mapped[int]=mapped_column(Integer,nullable=False)
    action: Mapped[str]=mapped_column(String(40),nullable=False)
    horizon_days: Mapped[int]=mapped_column(Integer,nullable=False)
    enabled: Mapped[bool]=mapped_column(Boolean,nullable=False)
    created_by: Mapped[str]=mapped_column(String(36),nullable=False)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,default=utcnow)
    __table_args__=(UniqueConstraint('merchant_id','rule_key','version'),)


class AutomationExecution(Base):
    __tablename__='automation_executions'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid4()))
    merchant_id: Mapped[str]=mapped_column(ForeignKey('merchants.id'),nullable=False,index=True)
    rule_id: Mapped[str]=mapped_column(ForeignKey('automation_rules.id'),nullable=False)
    event_id: Mapped[str]=mapped_column(ForeignKey('outbox_events.id'),nullable=False)
    status: Mapped[str]=mapped_column(String(24),nullable=False,default='awaiting_approval')
    approved_by: Mapped[str | None]=mapped_column(String(36))
    attempts: Mapped[int]=mapped_column(Integer,nullable=False,default=0)
    lease_token: Mapped[str | None]=mapped_column(String(36))
    lease_until: Mapped[datetime | None]=mapped_column(DateTime(timezone=True))
    next_attempt_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,default=utcnow)
    result_id: Mapped[str | None]=mapped_column(String(36))
    last_error: Mapped[str | None]=mapped_column(String(250))
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,default=utcnow)
    __table_args__=(UniqueConstraint('rule_id','event_id'),)


class AutomationAudit(Base):
    __tablename__='automation_audit'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid4()))
    merchant_id: Mapped[str]=mapped_column(ForeignKey('merchants.id'),nullable=False,index=True)
    entity_id: Mapped[str]=mapped_column(String(36),nullable=False)
    actor_id: Mapped[str]=mapped_column(String(36),nullable=False)
    role: Mapped[str]=mapped_column(String(24),nullable=False)
    reason: Mapped[str]=mapped_column(String(500),nullable=False)
    previous_state: Mapped[str]=mapped_column(Text,nullable=False)
    resulting_state: Mapped[str]=mapped_column(Text,nullable=False)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,default=utcnow)


class RuleIn(BaseModel):
    rule_key: str=Field(regex=r'^[a-zA-Z0-9_-]{1,80}$')
    trigger: Literal['payment_intent.succeeded','refund.succeeded']
    minimum_amount: conint(strict=True,ge=0,le=2_000_000_000)=0
    action: Literal['generate_scenario']='generate_scenario'
    horizon_days: Literal[7,30,90]=30
    enabled: bool=True
    reason: str=Field(min_length=5,max_length=500)


class DecisionIn(BaseModel):
    decision: Literal['approve','reject']
    reason: str=Field(min_length=5,max_length=500)


class ControlIn(BaseModel):
    stopped: bool
    reason: str=Field(min_length=5,max_length=500)


def audit(db,merchant,entity,actor,role,reason,before,after):
    db.add(AutomationAudit(merchant_id=merchant,entity_id=entity,actor_id=actor,role=role,reason=reason,
        previous_state=json.dumps(before),resulting_state=json.dumps(after)))


def lock_control(db,merchant):
    # A stable lock serializes policy, approvals, kill switch and worker effects.
    # One merchant per worker transaction; no cross-tenant worker privilege needed.
    db.scalar(select(Merchant).where(Merchant.id==merchant).with_for_update(key_share=True))
    control=db.get(AutomationControl,merchant)
    if not control:
        control=AutomationControl(merchant_id=merchant,stopped=True);db.add(control);db.flush()
    return control


def latest_rules(db,merchant):
    rows=db.scalars(select(AutomationRule).where(AutomationRule.merchant_id==merchant).order_by(AutomationRule.rule_key,AutomationRule.version.desc())).all()
    latest={}
    for row in rows:latest.setdefault(row.rule_key,row)
    return list(latest.values())


def enqueue(db,merchant):
    control=lock_control(db,merchant)
    if control.stopped:return 0
    count=0
    for rule in latest_rules(db,merchant):
        if not rule.enabled:continue
        events=db.scalars(select(OutboxEvent).where(OutboxEvent.merchant_id==merchant,OutboxEvent.event_type==rule.trigger,
            OutboxEvent.created_at>=rule.created_at,
            ~exists(select(AutomationExecution.id).where(AutomationExecution.rule_id==rule.id,AutomationExecution.event_id==OutboxEvent.id)))
            .order_by(OutboxEvent.created_at).limit(1000)).all()
        for source in events:
            payload=json.loads(source.payload)
            amount=payload.get('data',{}).get('amount',0)
            eligible=type(amount) is int and amount>=rule.minimum_amount
            row=AutomationExecution(merchant_id=merchant,rule_id=rule.id,event_id=source.id,status='awaiting_approval' if eligible else 'skipped');db.add(row);db.flush()
            audit(db,merchant,row.id,'automation-worker','worker','Source event evaluated',{}, {'status':row.status,'event_id':source.id,'rule_id':rule.id});count+=int(eligible)
    return count


@router.post('/rules',status_code=201)
def create_rule(body:RuleIn,user:User=Depends(owner),db:Session=Depends(get_db)):
    lock_control(db,user.merchant_id)
    prior=next((r for r in latest_rules(db,user.merchant_id) if r.rule_key==body.rule_key),None)
    row=AutomationRule(merchant_id=user.merchant_id,created_by=user.id,version=prior.version+1 if prior else 1,
        **body.dict(exclude={'reason'}));db.add(row);db.flush()
    audit(db,user.merchant_id,row.id,user.id,user.role,body.reason,{'version':prior.version if prior else None},{'version':row.version,'enabled':row.enabled})
    db.commit();return output(row)


@router.get('')
def workspace(user:User=Depends(current_user),db:Session=Depends(get_db)):
    control=db.get(AutomationControl,user.merchant_id)
    def rows(model):return [output(r) for r in db.scalars(select(model).where(model.merchant_id==user.merchant_id).order_by(model.created_at.desc()).limit(200)).all()]
    return {'stopped':control.stopped if control else True,'allowed_actions':['generate_scenario'],
            'rules':rows(AutomationRule),'executions':rows(AutomationExecution),'audit':rows(AutomationAudit),
            'limitations':['Non-financial scenario generation only','Each execution requires merchant-owner approval','Queue scans at most 1000 source events per current rule']}


@router.post('/control')
def control(body:ControlIn,user:User=Depends(owner),db:Session=Depends(get_db)):
    row=lock_control(db,user.merchant_id);before=row.stopped;row.stopped=body.stopped
    audit(db,user.merchant_id,user.merchant_id,user.id,user.role,body.reason,{'stopped':before},{'stopped':row.stopped})
    db.commit();return {'stopped':row.stopped}


@router.post('/enqueue')
def queue(user:User=Depends(owner),db:Session=Depends(get_db)):
    count=enqueue(db,user.merchant_id);db.commit();return {'queued':count}


@router.post('/executions/{execution_id}/decision')
def decide(execution_id:str,body:DecisionIn,user:User=Depends(owner),db:Session=Depends(get_db)):
    lock_control(db,user.merchant_id)
    row=db.scalar(select(AutomationExecution).where(AutomationExecution.merchant_id==user.merchant_id,AutomationExecution.id==execution_id).with_for_update())
    if not row:raise HTTPException(404,'Execution not found')
    if row.status!='awaiting_approval':raise HTTPException(409,'Execution already has a decision')
    row.status='ready' if body.decision=='approve' else 'rejected';row.approved_by=user.id if body.decision=='approve' else None
    audit(db,user.merchant_id,row.id,user.id,user.role,body.reason,{'status':'awaiting_approval'},{'status':row.status})
    db.commit();return output(row)

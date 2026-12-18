"""Synthetic sellers, balanced allocations and compensating refunds; no bank rails."""
from datetime import datetime
import json
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field, conint
from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, String, Text, UniqueConstraint, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from backend.app import Base, PaymentIntent, Refund, User, current_user, event, get_db, post_ledger, utcnow

router=APIRouter(prefix='/v1/connect',tags=['Sandbox Connect'])


class ConnectedAccount(Base):
    __tablename__='connected_accounts'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid4()))
    merchant_id: Mapped[str]=mapped_column(ForeignKey('merchants.id'),nullable=False,index=True)
    reference: Mapped[str]=mapped_column(String(80),nullable=False)
    state: Mapped[str]=mapped_column(String(24),nullable=False,default='pending')
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,default=utcnow)
    __table_args__=(UniqueConstraint('merchant_id','reference'),CheckConstraint("state IN ('pending','verified','restricted')"))


class ConnectAllocation(Base):
    __tablename__='connect_allocations'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid4()))
    merchant_id: Mapped[str]=mapped_column(ForeignKey('merchants.id'),nullable=False,index=True)
    account_id: Mapped[str]=mapped_column(ForeignKey('connected_accounts.id'),nullable=False)
    payment_intent_id: Mapped[str]=mapped_column(ForeignKey('payment_intents.id'),nullable=False,unique=True)
    amount: Mapped[int]=mapped_column(BigInteger,nullable=False)
    seller_amount: Mapped[int]=mapped_column(BigInteger,nullable=False)
    platform_fee: Mapped[int]=mapped_column(BigInteger,nullable=False)
    policy_version: Mapped[str | None]=mapped_column(String(80),nullable=True)
    idempotency_key: Mapped[str]=mapped_column(String(255),nullable=False)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,default=utcnow)
    __table_args__=(CheckConstraint('amount > 0 AND seller_amount >= 0 AND platform_fee >= 0 AND seller_amount + platform_fee = amount'),)


class ConnectCompensation(Base):
    __tablename__='connect_compensations'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid4()))
    merchant_id: Mapped[str]=mapped_column(ForeignKey('merchants.id'),nullable=False,index=True)
    allocation_id: Mapped[str]=mapped_column(ForeignKey('connect_allocations.id'),nullable=False)
    refund_id: Mapped[str]=mapped_column(ForeignKey('refunds.id'),nullable=False,unique=True)
    seller_amount: Mapped[int]=mapped_column(BigInteger,nullable=False)
    platform_fee: Mapped[int]=mapped_column(BigInteger,nullable=False)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,default=utcnow)
    __table_args__=(CheckConstraint('seller_amount >= 0 AND platform_fee >= 0'),)


class ConnectPayout(Base):
    __tablename__='connect_payouts'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid4()))
    merchant_id: Mapped[str]=mapped_column(ForeignKey('merchants.id'),nullable=False,index=True)
    account_id: Mapped[str]=mapped_column(ForeignKey('connected_accounts.id'),nullable=False)
    amount: Mapped[int]=mapped_column(BigInteger,nullable=False)
    idempotency_key: Mapped[str]=mapped_column(String(255),nullable=False)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,default=utcnow)
    __table_args__=(UniqueConstraint('account_id','idempotency_key'),CheckConstraint('amount > 0'))


class ConnectAudit(Base):
    __tablename__='connect_audit'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid4()))
    merchant_id: Mapped[str]=mapped_column(ForeignKey('merchants.id'),nullable=False,index=True)
    actor_id: Mapped[str]=mapped_column(String(36),nullable=False)
    role: Mapped[str]=mapped_column(String(24),nullable=False)
    entity_id: Mapped[str]=mapped_column(String(36),nullable=False)
    reason: Mapped[str]=mapped_column(String(500),nullable=False)
    previous_state: Mapped[str]=mapped_column(Text,nullable=False)
    resulting_state: Mapped[str]=mapped_column(Text,nullable=False)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,default=utcnow)


class AccountIn(BaseModel):
    reference: str=Field(regex=r'^syn_seller_[a-zA-Z0-9_-]{1,64}$')


class OnboardingIn(BaseModel):
    state: Literal['verified','restricted']
    reason: str=Field(min_length=5,max_length=500)


class AllocationIn(BaseModel):
    account_id: str=Field(min_length=1,max_length=36)
    payment_intent_id: str=Field(min_length=1,max_length=36)
    platform_fee: conint(strict=True,ge=0,le=100_000_000_00)


class PayoutIn(BaseModel):
    amount: conint(strict=True,gt=0,le=100_000_000_00)


def owner(user: User=Depends(current_user)):
    if user.role!='owner':raise HTTPException(403,'Merchant owner required')
    return user


def audit(db,actor,entity,reason,before,after):
    db.add(ConnectAudit(merchant_id=actor.merchant_id,actor_id=actor.id,role=actor.role,
        entity_id=entity,reason=reason,previous_state=json.dumps(before),resulting_state=json.dumps(after)))
    event(db,actor.merchant_id,'connect.changed',{'entity_id':entity,'actor_id':actor.id,'reason':reason,'previous_state':before,'resulting_state':after})


def account_row(db,merchant,account_id,lock=False):
    query=select(ConnectedAccount).where(ConnectedAccount.merchant_id==merchant,ConnectedAccount.id==account_id)
    row=db.scalar(query.with_for_update() if lock else query)
    if not row:raise HTTPException(404,'Connected account not found')
    return row


def balance(db,row):
    allocated=db.scalar(select(func.coalesce(func.sum(ConnectAllocation.seller_amount),0)).where(ConnectAllocation.merchant_id==row.merchant_id,ConnectAllocation.account_id==row.id))
    returned=db.scalar(select(func.coalesce(func.sum(ConnectCompensation.seller_amount),0)).join(ConnectAllocation,ConnectAllocation.id==ConnectCompensation.allocation_id).where(ConnectCompensation.merchant_id==row.merchant_id,ConnectAllocation.account_id==row.id))
    paid=db.scalar(select(func.coalesce(func.sum(ConnectPayout.amount),0)).where(ConnectPayout.merchant_id==row.merchant_id,ConnectPayout.account_id==row.id))
    return {'allocated':int(allocated),'compensated':int(returned),'paid_out':int(paid),'available':int(allocated-returned-paid)}


def output(row):
    return {c.name:getattr(row,c.name) for c in row.__table__.columns if c.name not in {'merchant_id','idempotency_key','lease_token'}}|{'livemode':False}


@router.post('/accounts',status_code=201)
def create_account(body:AccountIn,user:User=Depends(owner),db:Session=Depends(get_db)):
    from backend.app import Merchant
    db.scalar(select(Merchant).where(Merchant.id==user.merchant_id).with_for_update(key_share=True))
    prior=db.scalar(select(ConnectedAccount).where(ConnectedAccount.merchant_id==user.merchant_id,ConnectedAccount.reference==body.reference))
    if prior:return output(prior)
    row=ConnectedAccount(merchant_id=user.merchant_id,reference=body.reference);db.add(row);db.flush()
    audit(db,user,row.id,'Synthetic seller created',{}, {'state':row.state,'reference':row.reference});db.commit();return output(row)


@router.get('/accounts')
def accounts(user:User=Depends(current_user),db:Session=Depends(get_db)):
    rows=db.scalars(select(ConnectedAccount).where(ConnectedAccount.merchant_id==user.merchant_id).order_by(ConnectedAccount.created_at)).all()
    return [output(row)|{'balance':balance(db,row)} for row in rows]


@router.post('/accounts/{account_id}/onboarding')
def onboarding(account_id:str,body:OnboardingIn,user:User=Depends(owner),db:Session=Depends(get_db)):
    from backend.app import Merchant
    # Serialize restrictions with automatic allocation and identity/fee decisions.
    db.scalar(select(Merchant).where(Merchant.id==user.merchant_id).with_for_update(key_share=True))
    row=account_row(db,user.merchant_id,account_id,True);before=row.state;row.state=body.state
    if before!=row.state:audit(db,user,row.id,body.reason,{'state':before},{'state':row.state})
    db.commit();return output(row)


@router.post('/allocations',status_code=201)
def allocate(body:AllocationIn,key:str=Header(alias='Idempotency-Key',min_length=1,max_length=255),user:User=Depends(owner),db:Session=Depends(get_db)):
    payment=db.scalar(select(PaymentIntent).where(PaymentIntent.id==body.payment_intent_id,PaymentIntent.merchant_id==user.merchant_id).with_for_update())
    if not payment:raise HTTPException(404,'Payment not found')
    prior=db.scalar(select(ConnectAllocation).where(ConnectAllocation.merchant_id==user.merchant_id,ConnectAllocation.payment_intent_id==payment.id))
    if prior:
        if prior.idempotency_key==key and prior.account_id==body.account_id and prior.platform_fee==body.platform_fee:return output(prior)
        raise HTTPException(409,'Payment already allocated; replay its unchanged idempotency key')
    if payment.fee_policy:raise HTTPException(409,'Automatic pricing reserves this payment allocation')
    if payment.status!='succeeded':raise HTTPException(409,'Only captured payments can be allocated')
    refunded=db.scalar(select(func.coalesce(func.sum(Refund.amount),0)).where(Refund.merchant_id==user.merchant_id,Refund.payment_intent_id==payment.id,Refund.status=="succeeded"))
    if refunded:raise HTTPException(409,'Allocate before the first refund')
    if body.platform_fee>payment.amount:raise HTTPException(422,'Platform fee exceeds payment amount')
    account=account_row(db,user.merchant_id,body.account_id,True)
    if account.state!='verified':raise HTTPException(403,'Synthetic seller verification required')
    row=ConnectAllocation(merchant_id=user.merchant_id,account_id=account.id,payment_intent_id=payment.id,
        amount=payment.amount,seller_amount=payment.amount-body.platform_fee,platform_fee=body.platform_fee,policy_version="manual-v1",idempotency_key=key)
    db.add(row);db.flush()
    if row.seller_amount:post_ledger(db,user.merchant_id,row.id,'connect_seller','merchant_payable','seller:'+account.id,row.seller_amount,payment.currency)
    if row.platform_fee:post_ledger(db,user.merchant_id,row.id,'connect_fee','merchant_payable','connect_platform_fee',row.platform_fee,payment.currency)
    audit(db,user,row.id,'Captured sandbox payment allocated',{}, {'amount':row.amount,'seller_amount':row.seller_amount,'platform_fee':row.platform_fee})
    db.commit();return output(row)


def compensate_refund(db,payment,refund,actor):
    # Caller owns the payment lock. All account mutations use the account lock next.
    allocation=db.scalar(select(ConnectAllocation).where(ConnectAllocation.merchant_id==actor.merchant_id,ConnectAllocation.payment_intent_id==payment.id))
    if not allocation:return
    if db.scalar(select(ConnectCompensation).where(ConnectCompensation.refund_id==refund.id)):return
    account_row(db,actor.merchant_id,allocation.account_id,True)
    total=db.scalar(select(func.sum(Refund.amount)).where(Refund.merchant_id==actor.merchant_id,Refund.payment_intent_id==payment.id,Refund.status=="succeeded"))
    prior_seller=db.scalar(select(func.coalesce(func.sum(ConnectCompensation.seller_amount),0)).where(ConnectCompensation.allocation_id==allocation.id,ConnectCompensation.merchant_id==actor.merchant_id))
    seller_delta=allocation.seller_amount*int(total)//allocation.amount-int(prior_seller)
    fee_delta=refund.amount-seller_delta
    row=ConnectCompensation(merchant_id=actor.merchant_id,allocation_id=allocation.id,refund_id=refund.id,seller_amount=seller_delta,platform_fee=fee_delta)
    db.add(row);db.flush()
    if seller_delta:post_ledger(db,actor.merchant_id,row.id,'connect_refund_seller','seller:'+allocation.account_id,'merchant_payable',seller_delta,payment.currency)
    if fee_delta:post_ledger(db,actor.merchant_id,row.id,'connect_refund_fee','connect_platform_fee','merchant_payable',fee_delta,payment.currency)
    audit(db,actor,row.id,'Compensating sandbox refund',{}, {'refund_id':refund.id,'seller_amount':seller_delta,'platform_fee':fee_delta})


@router.post('/accounts/{account_id}/payouts',status_code=201)
def payout(account_id:str,body:PayoutIn,key:str=Header(alias='Idempotency-Key',min_length=1,max_length=255),user:User=Depends(owner),db:Session=Depends(get_db)):
    account=account_row(db,user.merchant_id,account_id,True)
    prior=db.scalar(select(ConnectPayout).where(ConnectPayout.account_id==account.id,ConnectPayout.merchant_id==user.merchant_id,ConnectPayout.idempotency_key==key))
    if prior:
        if prior.amount!=body.amount:raise HTTPException(409,'Payout key already used with another amount')
        return output(prior)
    if account.state!='verified':raise HTTPException(403,'Synthetic seller verification required')
    if body.amount>balance(db,account)['available']:raise HTTPException(422,'Payout exceeds available seller balance')
    row=ConnectPayout(merchant_id=user.merchant_id,account_id=account.id,amount=body.amount,idempotency_key=key);db.add(row);db.flush()
    post_ledger(db,user.merchant_id,row.id,'connect_payout','seller:'+account.id,'connect_payout_clearing',body.amount,'PHP')
    audit(db,user,row.id,'Simulated payout recorded',{}, {'amount':body.amount,'account_id':account.id});db.commit();return output(row)|{'status':'simulated'}


@router.get('/history')
def history(user:User=Depends(current_user),db:Session=Depends(get_db)):
    def rows(model):return [output(row) for row in db.scalars(select(model).where(model.merchant_id==user.merchant_id).order_by(model.created_at)).all()]
    return {'allocations':rows(ConnectAllocation),'compensations':rows(ConnectCompensation),'payouts':rows(ConnectPayout),'audit':rows(ConnectAudit)}

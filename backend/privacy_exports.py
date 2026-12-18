"""Expiring authorized live export pages with explicit record allowlists."""
import json
from datetime import datetime, timedelta
from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from backend.app import Customer, PaymentIntent, Refund, LedgerEntry, Invoice, Subscription, Dispute, SettlementBatch, User, get_db, utcnow
from backend.governance_api import GovernanceAudit, ReasonIn, privacy_role, record
from backend.connect_api import ConnectAllocation, ConnectCompensation, ConnectPayout, output
from backend.privacy_engineering import request_state

router=APIRouter(prefix='/v1/privacy/exports',tags=['Bounded synthetic exports'])
# Identity and security history are excluded from the paginated contact/financial
# export. Existing privileged identity review remains purpose-scoped separately.
MODELS={m.__tablename__:m for m in (Customer,PaymentIntent,Refund,LedgerEntry,Invoice,Subscription,
    Dispute,SettlementBatch,ConnectAllocation,ConnectCompensation,ConnectPayout)}


class ExportIn(ReasonIn):
    request_id: str | None = Field(default=None,min_length=36,max_length=36)


@router.post('',status_code=201)
def create_export(body:ExportIn,user:User=Depends(privacy_role),db:Session=Depends(get_db)):
    customer=None
    if body.request_id:
        state=request_state(db,user.merchant_id,body.request_id)
        if state['kind']!='customer_export' or state['status'] not in {'synthetic_verified','fulfilled'}:
            raise HTTPException(409,'Verified customer export request required')
        customer=state['customer_id']
    identifier=str(uuid4())
    state={'id':identifier,'customer_id':customer,'expires_at':(utcnow()+timedelta(minutes=20)).isoformat(),
           'tables':['customers','payment_intents'] if customer else list(MODELS),
           'consistency':'Live pages; concurrent changes can appear. Not a database snapshot.'}
    record(db,user,user.merchant_id,identifier,'privacy.export_session',body.reason,{},state)
    db.commit();return state


@router.get('/{export_id}/{table}')
def page(export_id:str,table:str,response:Response,after:str=Query(default='',max_length=36),
         limit:int=Query(default=100,ge=1,le=100),user:User=Depends(privacy_role),db:Session=Depends(get_db)):
    response.headers['Cache-Control']='no-store'
    row=db.scalar(select(GovernanceAudit).where(GovernanceAudit.merchant_id==user.merchant_id,
        GovernanceAudit.entity_id==export_id,GovernanceAudit.action=='privacy.export_session'))
    if not row:raise HTTPException(404,'Export not found')
    state=json.loads(row.resulting_state)
    if datetime.fromisoformat(state['expires_at'])<=utcnow():raise HTTPException(410,'Export expired; request a new export')
    if table not in state['tables'] or table not in MODELS:raise HTTPException(404,'Export table not available')
    model=MODELS[table]
    statement=select(model).where(model.merchant_id==user.merchant_id,model.id>after)
    if state['customer_id']:
        statement=statement.where(model.id==state['customer_id']) if model is Customer else statement.where(model.customer_id==state['customer_id'])
    rows=db.scalars(statement.order_by(model.id).limit(limit+1)).all()
    data=[output(r) for r in rows[:limit]]
    record(db,user,user.merchant_id,export_id,'privacy.export_page','Authorized bounded export page',{},
           {'table':table,'count':len(data),'customer_scoped':bool(state['customer_id'])})
    db.commit()
    return {'data':data,'next':rows[limit-1].id if len(rows)>limit else None,'consistency':state['consistency']}

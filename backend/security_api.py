"""Sandbox account security: encrypted TOTP, scoped keys, memberships and sessions."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import struct
import time
from datetime import datetime,timedelta,timezone
from typing import Literal
from uuid import uuid4
from pathlib import Path

from cryptography.fernet import Fernet,InvalidToken
from fastapi import APIRouter,Depends,Header,HTTPException,Request
from pydantic import BaseModel,Field
from sqlalchemy import Boolean,DateTime,ForeignKey,Integer,String,Text,select
from sqlalchemy.orm import Mapped,Session,mapped_column
from backend.app import Base,User,SessionToken,current_user,get_db,password_hash,password_valid,set_db_context,utcnow
from backend.connect_api import owner,output
from backend.governance_api import GovernanceAudit,record

router=APIRouter(prefix='/v1/security',tags=['Sandbox security'])
SCOPES={'read:customers','write:customers','read:payments','write:payments','read:billing','write:billing','read:developers','write:developers'}


class MfaCredential(Base):
    __tablename__='mfa_credentials'
    user_id: Mapped[str]=mapped_column(ForeignKey('users.id'),primary_key=True)
    merchant_id: Mapped[str]=mapped_column(ForeignKey('merchants.id'),nullable=False,index=True)
    encrypted_secret: Mapped[str]=mapped_column(Text,nullable=False)
    enabled: Mapped[bool]=mapped_column(Boolean,nullable=False,default=False)
    last_counter: Mapped[int]=mapped_column(Integer,nullable=False,default=-1)
    recovery_hashes: Mapped[str]=mapped_column(Text,nullable=False,default='[]')


class ApiCredential(Base):
    __tablename__='api_credentials'
    id: Mapped[str]=mapped_column(String(36),primary_key=True,default=lambda:str(uuid4()))
    merchant_id: Mapped[str]=mapped_column(ForeignKey('merchants.id'),nullable=False,index=True)
    user_id: Mapped[str]=mapped_column(ForeignKey('users.id'),nullable=False)
    token_hash: Mapped[str]=mapped_column(String(64),nullable=False,unique=True)
    prefix: Mapped[str]=mapped_column(String(16),nullable=False)
    name: Mapped[str]=mapped_column(String(100),nullable=False)
    scopes: Mapped[str]=mapped_column(Text,nullable=False)
    revoked: Mapped[bool]=mapped_column(Boolean,nullable=False,default=False)
    expires_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False)
    created_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False,default=utcnow)


class RateLimit(Base):
    __tablename__='security_rate_limits'
    key: Mapped[str]=mapped_column(String(64),primary_key=True)
    hits: Mapped[int]=mapped_column(Integer,nullable=False,default=1)
    expires_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),nullable=False)


class ProofIn(BaseModel):
    password: str=Field(min_length=1,max_length=200)
    code: str=Field(default='',max_length=100)


class KeyIn(BaseModel):
    name: str=Field(min_length=1,max_length=100)
    scopes: list[str]=Field(min_items=1,max_items=8)
    days: int=Field(default=30,ge=1,le=90)
    password: str=Field(min_length=1,max_length=200)
    code: str=Field(default='',max_length=100)


class MemberIn(BaseModel):
    email: str=Field(min_length=3,max_length=254)
    password: str=Field(min_length=12,max_length=200)
    role: Literal['viewer','developer','finance','privacy_officer']
    reason: str=Field(min_length=5,max_length=500)


class MemberRoleIn(BaseModel):
    role: Literal['viewer','developer','finance','privacy_officer','disabled']
    reason: str=Field(min_length=5,max_length=500)


class ReviewIn(BaseModel):
    reason: str=Field(min_length=5,max_length=500)


def encryption():
    directory=os.getenv('VELTRA_MFA_KEY_STORE')
    if directory:
        from veltra.key_custody import LocalKeyStore, VersionedCipher
        try:
            store=LocalKeyStore(directory);store.ring()
            return VersionedCipher(store)
        except (OSError,ValueError,KeyError,TypeError):
            raise HTTPException(503,'Versioned MFA key store is unavailable') from None
    key=os.getenv('VELTRA_MFA_ENCRYPTION_KEY')
    if not key:
        path=Path(os.getenv('VELTRA_MFA_KEY_FILE',str(Path(__file__).resolve().parents[1]/'private-data'/'mfa.key')))
        if path.is_file():key=path.read_text(encoding='ascii').strip()
    if not key:raise HTTPException(503,'MFA encryption key is not configured by the operator')
    try:return Fernet(key.encode())
    except (ValueError,TypeError):raise HTTPException(503,'MFA encryption key configuration is invalid')


def totp(secret,counter):
    digest=hmac.new(base64.b32decode(secret),struct.pack('>Q',counter),hashlib.sha1).digest();offset=digest[-1]&15
    return str((struct.unpack('>I',digest[offset:offset+4])[0]&0x7fffffff)%1_000_000).zfill(6)


def verify_mfa(db,user,code,required=False):
    row=db.scalar(select(MfaCredential).where(MfaCredential.user_id==user.id,MfaCredential.merchant_id==user.merchant_id).with_for_update())
    if not row or (not row.enabled and not required):return
    if not code:raise HTTPException(401,'MFA code or recovery code required')
    hashed=hashlib.sha256(code.encode()).hexdigest();recovery=json.loads(row.recovery_hashes)
    if row.enabled and any(hmac.compare_digest(hashed,x) for x in recovery):
        row.recovery_hashes=json.dumps([x for x in recovery if not hmac.compare_digest(x,hashed)]);return
    try:secret=encryption().decrypt(row.encrypted_secret.encode()).decode()
    except InvalidToken:raise HTTPException(503,'MFA encryption key cannot decrypt this credential')
    counter=int(time.time())//30
    for step in (counter-1,counter,counter+1):
        if step>row.last_counter and hmac.compare_digest(totp(secret,step),code):row.last_counter=step;return
    raise HTTPException(401,'MFA code is invalid or has already been used')


def password_proof(db,user,password):
    # Serialize with reset/login, then refresh the password rather than checking
    # a credential loaded before a concurrent password reset committed.
    db.scalar(select(User).where(User.id==user.id).with_for_update().execution_options(populate_existing=True))
    if user.role=='disabled':raise HTTPException(403,'Membership is disabled')
    if not password_valid(password,user.password_hash):raise HTTPException(401,'Password is incorrect')


def proof(db,user,password,code):
    password_proof(db,user,password)
    verify_mfa(db,user,code)


def check_rate(db,label,limit):
    # Commit before authentication establishes session/tenant context. Atomic upsert
    # enforces the same window across processes and survives process restarts.
    now=utcnow();window=int(now.timestamp())//60;key=hashlib.sha256((label+':'+str(window)).encode()).hexdigest()
    set_db_context(db,rate_key=key)
    if db.get_bind().dialect.name=='postgresql':from sqlalchemy.dialects.postgresql import insert
    else:from sqlalchemy.dialects.sqlite import insert
    statement=insert(RateLimit).values(key=key,hits=1,expires_at=now+timedelta(minutes=2))
    hits=db.scalar(statement.on_conflict_do_update(index_elements=['key'],set_={'hits':RateLimit.hits+1}).returning(RateLimit.hits))
    db.commit()
    if hits>limit:raise HTTPException(429,'Rate limit exceeded; retry in the next minute',headers={'Retry-After':'60'})


def enforce_role(user,request):
    path=request.url.path;read=request.method in {'GET','HEAD','OPTIONS'} or (request.method=='POST' and path=='/v1/intelligence/ask')
    if user.role=='disabled':raise HTTPException(403,'Membership is disabled')
    if path.startswith('/v1/security') or path in {'/v1/auth/logout','/v1/auth/email-verification'}:return
    if user.role=='viewer' and not read:raise HTTPException(403,'Read-only membership')
    if user.role=='developer' and not read and not (path.startswith('/v1/webhook_endpoints') or path.startswith('/v1/outbox')):
        raise HTTPException(403,'Developer membership cannot mutate financial records')
    if user.role=='privacy_officer' and not read and not path.startswith('/v1/privacy'):
        raise HTTPException(403,'Privacy membership cannot mutate financial records')
    if user.role in {'viewer','developer','finance','privacy_officer'} and path.startswith('/v1/security'):
        # All members can secure themselves; management endpoints check owner separately.
        return


def authenticate_key(db,token,request):
    hashed=hashlib.sha256(token.encode()).hexdigest();set_db_context(db,api_key_hash=hashed)
    row=db.scalar(select(ApiCredential).where(ApiCredential.token_hash==hashed))
    expiry=row.expires_at if row else None
    if expiry and expiry.tzinfo is None:expiry=expiry.replace(tzinfo=timezone.utc)
    if not row or row.revoked or expiry<=utcnow():raise HTTPException(401,'API key is invalid or expired')
    set_db_context(db,merchant_id=row.merchant_id)
    user=db.get(User,row.user_id)
    if not user or user.role!='owner':raise HTTPException(403,'API key owner is not active')
    path=request.url.path
    if path=='/v1/me' and request.method=='GET':return user
    group=('customers' if path.startswith('/v1/customers') else 'payments' if path.startswith(('/v1/payment_intents','/v1/payment_links','/v1/ledger','/v1/dashboard')) else 'billing' if path.startswith(('/v1/products','/v1/prices','/v1/invoices','/v1/credit-notes','/v1/subscriptions','/v1/billing')) else 'developers' if path.startswith(('/v1/webhook_endpoints','/v1/events','/v1/outbox')) else None)
    scope=('read:' if request.method in {'GET','HEAD'} else 'write:')+str(group)
    if group is None or scope not in json.loads(row.scopes):raise HTTPException(403,'API key scope does not permit this operation')
    return user


@router.get('')
def settings(user:User=Depends(current_user),db:Session=Depends(get_db)):
    mfa=db.get(MfaCredential,user.id)
    keys=db.scalars(select(ApiCredential).where(ApiCredential.user_id==user.id,ApiCredential.merchant_id==user.merchant_id)).all()
    sessions=db.scalars(select(SessionToken).where(SessionToken.user_id==user.id)).all()
    logs=db.scalars(select(GovernanceAudit).where(GovernanceAudit.merchant_id==user.merchant_id,GovernanceAudit.action.like('security.%')).order_by(GovernanceAudit.created_at.desc()).limit(100)).all()
    configured=bool(os.getenv('VELTRA_MFA_KEY_STORE') or os.getenv('VELTRA_MFA_ENCRYPTION_KEY')) or Path(os.getenv('VELTRA_MFA_KEY_FILE',str(Path(__file__).resolve().parents[1]/'private-data'/'mfa.key'))).is_file()
    return {'mfa_enabled':bool(mfa and mfa.enabled),'mfa_configured':configured,
        'keys':[{'id':k.id,'name':k.name,'prefix':k.prefix,'scopes':json.loads(k.scopes),'expires_at':k.expires_at,'revoked':k.revoked} for k in keys],
        'sessions':[{'id':s.token_hash[:16],'expires_at':s.expires_at} for s in sessions],
        'logs':[output(log) for log in logs],'allowed_scopes':sorted(SCOPES),
        'rate_limits':{'login_per_email_per_minute':10,'authenticated_per_credential_per_minute':600}}


@router.post('/mfa/setup')
def mfa_setup(body:ProofIn,user:User=Depends(current_user),db:Session=Depends(get_db)):
    password_proof(db,user,body.password)
    row=db.get(MfaCredential,user.id)
    if row and row.enabled:raise HTTPException(409,'MFA is already enabled')
    secret=base64.b32encode(secrets.token_bytes(20)).decode();codes=[secrets.token_urlsafe(15) for _ in range(8)]
    if not row:row=MfaCredential(user_id=user.id,merchant_id=user.merchant_id);db.add(row)
    row.encrypted_secret=encryption().encrypt(secret.encode()).decode();row.last_counter=-1
    row.recovery_hashes=json.dumps([hashlib.sha256(code.encode()).hexdigest() for code in codes])
    record(db,user,user.merchant_id,user.id,'security.mfa_enrollment_started','Password confirmed',{}, {'pending':True})
    db.commit();return {'new_secret':secret,'new_recovery_codes':codes,'instructions':'Save once, then confirm a current authenticator code. Existing secrets are never returned.'}


@router.post('/mfa/enable')
def mfa_enable(body:ProofIn,user:User=Depends(current_user),authorization:str=Header(),db:Session=Depends(get_db)):
    password_proof(db,user,body.password)
    row=db.get(MfaCredential,user.id)
    if not row:raise HTTPException(409,'Start MFA enrollment first')
    verify_mfa(db,user,body.code,required=True);row.enabled=True
    current=hashlib.sha256(authorization.split(' ',1)[1].encode()).hexdigest()
    for session in db.scalars(select(SessionToken).where(SessionToken.user_id==user.id,SessionToken.token_hash!=current)).all():session.expires_at=utcnow()
    record(db,user,user.merchant_id,user.id,'security.mfa_enabled','Authenticator confirmed',{'enabled':False},{'enabled':True,'other_sessions_revoked':True})
    db.commit();return {'enabled':True}


@router.post('/mfa/disable')
def mfa_disable(body:ProofIn,user:User=Depends(current_user),db:Session=Depends(get_db)):
    proof(db,user,body.password,body.code);row=db.get(MfaCredential,user.id)
    if row:row.enabled=False;row.encrypted_secret='';row.recovery_hashes='[]'
    record(db,user,user.merchant_id,user.id,'security.mfa_disabled','Password and second factor confirmed',{'enabled':True},{'enabled':False})
    db.commit();return {'enabled':False}


def new_key(db,user,body):
    if not set(body.scopes)<=SCOPES:raise HTTPException(422,'Unknown credential scope')
    token='vlk_'+secrets.token_urlsafe(32)
    row=ApiCredential(merchant_id=user.merchant_id,user_id=user.id,token_hash=hashlib.sha256(token.encode()).hexdigest(),
        prefix=token[:12],name=body.name,scopes=json.dumps(sorted(set(body.scopes))),expires_at=utcnow()+timedelta(days=body.days))
    db.add(row);db.flush();return row,token


@router.post('/keys',status_code=201)
def create_key(body:KeyIn,user:User=Depends(owner),db:Session=Depends(get_db)):
    proof(db,user,body.password,body.code);row,token=new_key(db,user,body)
    record(db,user,user.merchant_id,row.id,'security.key_created','Password and configured MFA confirmed',{}, {'prefix':row.prefix,'scopes':body.scopes})
    db.commit();return {'id':row.id,'new_secret':token,'prefix':row.prefix}


@router.post('/keys/{key_id}/rotate',status_code=201)
def rotate_key(key_id:str,body:KeyIn,user:User=Depends(owner),db:Session=Depends(get_db)):
    proof(db,user,body.password,body.code)
    prior=db.scalar(select(ApiCredential).where(ApiCredential.id==key_id,ApiCredential.merchant_id==user.merchant_id,ApiCredential.user_id==user.id).with_for_update())
    if not prior:raise HTTPException(404,'API key not found')
    if prior.revoked:raise HTTPException(409,'API key is already revoked')
    prior.revoked=True;row,token=new_key(db,user,body)
    record(db,user,user.merchant_id,prior.id,'security.key_rotated','Credential replaced',{'revoked':False},{'revoked':True,'replacement_id':row.id})
    db.commit();return {'id':row.id,'new_secret':token,'prefix':row.prefix}


@router.post('/keys/{key_id}/revoke')
def revoke_key(key_id:str,body:ProofIn,user:User=Depends(owner),db:Session=Depends(get_db)):
    proof(db,user,body.password,body.code)
    row=db.scalar(select(ApiCredential).where(ApiCredential.id==key_id,ApiCredential.merchant_id==user.merchant_id,ApiCredential.user_id==user.id).with_for_update())
    if not row:raise HTTPException(404,'API key not found')
    row.revoked=True;record(db,user,user.merchant_id,row.id,'security.key_revoked','Credential revoked',{'revoked':False},{'revoked':True});db.commit();return {'revoked':True}


@router.post('/sessions/{session_id}/revoke')
def revoke_session(session_id:str,body:ReviewIn,user:User=Depends(current_user),db:Session=Depends(get_db)):
    rows=db.scalars(select(SessionToken).where(SessionToken.user_id==user.id)).all()
    row=next((s for s in rows if s.token_hash[:16]==session_id),None)
    if not row:raise HTTPException(404,'Session not found')
    row.expires_at=utcnow();record(db,user,user.merchant_id,user.id,'security.session_revoked',body.reason,{'active':True},{'active':False})
    db.commit();return {'revoked':True}


@router.get('/members')
def members(user:User=Depends(owner),db:Session=Depends(get_db)):
    return [{'id':m.id,'email':m.email,'role':m.role} for m in db.scalars(select(User).where(User.merchant_id==user.merchant_id)).all()]


@router.post('/members',status_code=201)
def create_member(body:MemberIn,user:User=Depends(owner),db:Session=Depends(get_db)):
    from sqlalchemy.exc import IntegrityError
    member=User(merchant_id=user.merchant_id,email=body.email.strip().lower(),password_hash=password_hash(body.password),role=body.role);db.add(member)
    try:db.flush()
    except IntegrityError:db.rollback();raise HTTPException(409,'This membership cannot be created with that email')
    record(db,user,user.merchant_id,member.id,'security.member_created',body.reason,{}, {'role':member.role})
    db.commit();return {'id':member.id,'role':member.role}


@router.post('/members/{member_id}/role')
def member_role(member_id:str,body:MemberRoleIn,user:User=Depends(owner),db:Session=Depends(get_db)):
    member=db.scalar(select(User).where(User.id==member_id,User.merchant_id==user.merchant_id).with_for_update())
    if not member:raise HTTPException(404,'Member not found')
    if member.role in {'owner','platform_admin','platform_reviewer'}:raise HTTPException(403,'Protected role cannot be changed through merchant settings')
    before=member.role;member.role=body.role
    record(db,user,user.merchant_id,member.id,'security.member_role_changed',body.reason,{'role':before},{'role':body.role});db.commit();return {'id':member.id,'role':member.role}


@router.post('/access_reviews')
def access_review(body:ReviewIn,user:User=Depends(owner),db:Session=Depends(get_db)):
    snapshot=members(user,db)
    record(db,user,user.merchant_id,user.merchant_id,'security.access_review',body.reason,{}, {'members':snapshot})
    db.commit();return {'reviewed_members':len(snapshot)}

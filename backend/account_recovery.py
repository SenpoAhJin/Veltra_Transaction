"""Local synthetic delivery and single-use, purpose-bound account challenges."""
import hashlib
import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import DateTime, ForeignKey, String, select, update
from sqlalchemy.orm import Mapped, Session, mapped_column
from backend.app import Base, User, SessionToken, current_user, get_db, password_hash, set_db_context, utcnow
from backend.governance_api import record
from backend.security_api import check_rate, verify_mfa

router = APIRouter(prefix='/v1/auth', tags=['Synthetic account recovery'])
GENERIC = {'status': 'accepted', 'message': 'If eligible, instructions are available in the operator local synthetic mailbox. No email is sent.'}


class AccountChallenge(Base):
    __tablename__ = 'account_challenges'
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    merchant_id: Mapped[str] = mapped_column(ForeignKey('merchants.id'), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    purpose: Mapped[str] = mapped_column(String(24), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RecoveryRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)


class ChallengeIn(BaseModel):
    token: str = Field(min_length=32, max_length=200)


class ResetIn(ChallengeIn):
    password: str = Field(min_length=12, max_length=200)
    code: str = Field(default='', max_length=100)


def mailbox():
    directory = os.getenv('VELTRA_FAKE_MAIL_DIR')
    if not directory: raise HTTPException(503, 'Local synthetic delivery is not configured')
    from veltra.private_storage import private_directory
    path = private_directory(directory)
    if os.name != 'nt' and path.stat().st_mode & 0o077:
        raise HTTPException(503, 'Local synthetic mailbox must be private')
    return path


def issue(db, user, purpose):
    # Local operator mailbox is deliberately outside HTTP/static assets. No SMTP.
    directory = mailbox()
    token = secrets.token_urlsafe(32)
    row = AccountChallenge(token_hash=hashlib.sha256(token.encode()).hexdigest(), merchant_id=user.merchant_id,
        user_id=user.id, email=user.email, purpose=purpose, expires_at=utcnow()+timedelta(minutes=20))
    db.add(row)
    path = directory / (uuid4().hex + '.json')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as stream:
        json.dump({'mode': 'local_synthetic_only', 'email': user.email, 'purpose': purpose,
                   'path': '/access#' + purpose + '=' + token}, stream)
        stream.flush(); os.fsync(stream.fileno())
    record(db, user, user.merchant_id, user.id, 'security.'+purpose+'_requested',
           'Local synthetic delivery requested', {}, {'delivery': 'local_synthetic_only'})
    # Publication precedes commit; an interrupted transaction leaves an unusable
    # message, never a usable token without a committed challenge.


@router.post('/password-recovery', status_code=202)
def request_reset(body: RecoveryRequest, response: Response, db: Session = Depends(get_db)):
    response.headers['Cache-Control'] = 'no-store'
    mailbox()  # Identical availability response for known and unknown accounts.
    email = body.email.strip().lower()
    check_rate(db, 'password-recovery:'+email, 3)
    set_db_context(db, auth_lookup=True)
    user = db.scalar(select(User).where(User.email == email))
    # Match password hashing cost for absent/present accounts before delivery.
    password_hash(secrets.token_urlsafe(32))
    if user and user.role != 'disabled':
        set_db_context(db, auth_lookup=False, merchant_id=user.merchant_id)
        db.scalar(select(User).where(User.id == user.id).with_for_update())
        issue(db, user, 'password_reset'); db.commit()
    return GENERIC


def resolve(db, token, purpose):
    hashed = hashlib.sha256(token.encode()).hexdigest()
    set_db_context(db, challenge_hash=hashed)
    challenge = db.get(AccountChallenge, hashed)
    if not challenge or challenge.purpose != purpose:
        raise HTTPException(400, 'Link is invalid, expired or already used')
    set_db_context(db, merchant_id=challenge.merchant_id, auth_user_id=challenge.user_id)
    # All challenge consumption and issuance serialize on the same user first.
    user = db.scalar(select(User).where(User.id == challenge.user_id).with_for_update())
    db.refresh(challenge)
    expiry = challenge.expires_at
    if expiry.tzinfo is None: expiry = expiry.replace(tzinfo=timezone.utc)
    if challenge.consumed_at or expiry <= utcnow() or not user or user.role == 'disabled' or user.email != challenge.email:
        raise HTTPException(400, 'Link is invalid, expired or already used')
    return challenge, user


def consume(db, challenge):
    claimed=db.execute(update(AccountChallenge).where(AccountChallenge.token_hash==challenge.token_hash,
        AccountChallenge.consumed_at.is_(None),AccountChallenge.expires_at>utcnow())
        .values(consumed_at=utcnow()).returning(AccountChallenge.token_hash).execution_options(synchronize_session=False)).scalar_one_or_none()
    if not claimed:
        db.rollback()
        raise HTTPException(400,'Link is invalid, expired or already used')


@router.post('/password-reset')
def reset(body: ResetIn, response: Response, db: Session = Depends(get_db)):
    response.headers['Cache-Control'] = 'no-store'
    check_rate(db, 'reset:'+hashlib.sha256(body.token.encode()).hexdigest(), 10)
    challenge, user = resolve(db, body.token, 'password_reset')
    try: verify_mfa(db, user, body.code)
    except HTTPException:
        record(db, user, user.merchant_id, user.id, 'security.password_reset_failed',
               'Second factor rejected', {}, {'authenticated': False})
        db.commit(); raise
    consume(db,challenge)
    user.password_hash = password_hash(body.password)
    db.execute(update(AccountChallenge).where(AccountChallenge.user_id == user.id,
        AccountChallenge.purpose == 'password_reset', AccountChallenge.consumed_at.is_(None)).values(consumed_at=utcnow()))
    db.execute(update(SessionToken).where(SessionToken.user_id == user.id).values(expires_at=utcnow()))
    record(db, user, user.merchant_id, user.id, 'security.password_reset',
           'Single-use link and required factors verified', {}, {'sessions_revoked': True})
    db.commit()
    return {'status': 'password_changed', 'message': 'Sign in with your new password and required MFA.'}


@router.post('/email-verification', status_code=202)
def request_verification(user: User = Depends(current_user), db: Session = Depends(get_db)):
    check_rate(db, 'email-verification:'+user.id, 3)
    set_db_context(db, merchant_id=user.merchant_id, auth_user_id=user.id)
    db.scalar(select(User).where(User.id == user.id).with_for_update())
    issue(db, user, 'verify_email'); db.commit()
    return GENERIC


@router.post('/verify-email')
def verify_email(body: ChallengeIn, response: Response, db: Session = Depends(get_db)):
    response.headers['Cache-Control'] = 'no-store'
    check_rate(db, 'verify-email:'+hashlib.sha256(body.token.encode()).hexdigest(), 10)
    challenge, user = resolve(db, body.token, 'verify_email')
    consume(db,challenge)
    record(db, user, user.merchant_id, user.id, 'security.email_verified',
           'Single-use local synthetic link verified', {}, {'email_verified': True, 'kyc': False})
    db.commit()
    return {'status': 'email_verified', 'kyc': False}


@router.get('/email-verification')
def verification_state(user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.scalar(select(AccountChallenge).where(AccountChallenge.user_id == user.id,
        AccountChallenge.email == user.email, AccountChallenge.purpose == 'verify_email',
        AccountChallenge.consumed_at.is_not(None)).limit(1))
    return {'email_verified': bool(row), 'kyc': False, 'delivery': 'local_synthetic_only'}

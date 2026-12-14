"""Optional merchant orientation, persisted independently of payment capabilities."""
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from backend.app import Base, User, current_user, get_db, utcnow
from backend.governance_api import record

router = APIRouter(prefix='/v1/onboarding', tags=['Merchant orientation'])


class MerchantOnboarding(Base):
    __tablename__ = 'merchant_onboarding'
    merchant_id: Mapped[str] = mapped_column(ForeignKey('merchants.id'), primary_key=True)
    step: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    skipped: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class ProgressIn(BaseModel):
    action: Literal['confirm_merchant', 'review_sandbox', 'review_security', 'complete', 'skip']

    class Config:
        extra = 'forbid'


def progress(row, user):
    return {'applicable': user.role == 'owner' and row is not None,
            'step': row.step if row else 0, 'completed': row.completed if row else True,
            'skipped': row.skipped if row else False, 'livemode': False}


@router.get('')
def status(user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.get(MerchantOnboarding, user.merchant_id) if user.role == 'owner' else None
    return progress(row, user)


@router.post('')
def advance(body: ProgressIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role != 'owner':
        raise HTTPException(403, 'Only the workspace owner can update merchant orientation')
    row = db.scalar(select(MerchantOnboarding).where(
        MerchantOnboarding.merchant_id == user.merchant_id).with_for_update())
    if row is None:
        raise HTTPException(404, 'No merchant orientation is pending')
    if row.completed:
        return progress(row, user)
    required = {'confirm_merchant': 0, 'review_sandbox': 1, 'review_security': 2, 'complete': 3}
    if body.action == 'skip':
        row.completed, row.skipped = True, True
    elif row.step < required[body.action]:
        raise HTTPException(409, 'Review the preceding orientation step first')
    elif body.action == 'complete':
        row.completed = True
    else:
        row.step = max(row.step, required[body.action] + 1)
    row.updated_at = utcnow()
    record(db, user, user.merchant_id, user.merchant_id, 'security.orientation_updated',
           'Optional sandbox orientation', {}, {'action': body.action, 'step': row.step, 'completed': row.completed})
    db.commit()
    return progress(row, user)

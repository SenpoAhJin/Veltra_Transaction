"""Authorized operational observations without payloads or credentials."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from backend.app import get_db, User, set_db_context, SettlementRow, WebhookDeliveryJob, OutboxEvent
from backend.connect_api import owner
from backend.governance_api import admin_role

router = APIRouter()


@router.get('/v1/operations/inbox')
def inbox_health(user: User = Depends(owner), db: Session = Depends(get_db),
                 stale_seconds: int = Query(30, ge=5, le=3600),
                 queue_age_seconds: int = Query(300, ge=1, le=86400)):
    from backend.inbox_worker import diagnostics
    return diagnostics(db, user.merchant_id, stale_seconds=stale_seconds, queue_age_seconds=queue_age_seconds)


def integrity_snapshot(db, merchant):
    from backend.financial_integrity import audit
    bind = db.get_bind()
    if bind.dialect.name == 'postgresql': bind = bind.execution_options(isolation_level='REPEATABLE READ')
    with Session(bind=bind) as snapshot:
        return audit(snapshot, merchant)


@router.get('/v1/operations/integrity')
def integrity(user: User = Depends(owner), db: Session = Depends(get_db)):
    return integrity_snapshot(db, user.merchant_id)


@router.get('/v1/admin/operations/{merchant_id}')
def operational_report(merchant_id: str, user: User = Depends(admin_role), db: Session = Depends(get_db)):
    from backend.inbox_worker import diagnostics
    set_db_context(db, merchant_id=merchant_id)
    outbound = dict(db.execute(select(WebhookDeliveryJob.status, func.count())
        .join(OutboxEvent, OutboxEvent.id == WebhookDeliveryJob.event_id)
        .where(OutboxEvent.merchant_id == merchant_id).group_by(WebhookDeliveryJob.status)).all())
    exceptions = db.scalar(select(func.count()).select_from(SettlementRow).where(
        SettlementRow.merchant_id == merchant_id, SettlementRow.status != 'matched'))
    return {'inbox': diagnostics(db, merchant_id), 'outbound_queue': outbound,
            'reconciliation_exceptions': exceptions, 'integrity': integrity_snapshot(db, merchant_id)}

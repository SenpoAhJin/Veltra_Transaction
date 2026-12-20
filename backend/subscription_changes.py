"""Deferred catalog changes. No proration, debt forgiveness or refunds."""
from datetime import datetime
from uuid import uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, select, text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app import Base, Price, Product, Subscription, event, utcnow


class SubscriptionChange(Base):
    __tablename__ = 'subscription_changes'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey('merchants.id'), nullable=False)
    subscription_id: Mapped[str] = mapped_column(ForeignKey('subscriptions.id'), nullable=False)
    from_price_id: Mapped[str] = mapped_column(ForeignKey('prices.id'), nullable=False)
    to_price_id: Mapped[str] = mapped_column(ForeignKey('prices.id'), nullable=False)
    actor_id: Mapped[str] = mapped_column(ForeignKey('users.id'), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default='scheduled', nullable=False)
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str | None] = mapped_column(String(80))
    __table_args__ = (
        CheckConstraint("status IN ('scheduled','applied','canceled')", name='ck_subscription_change_status'),
        Index('ix_subscription_changes_history', 'merchant_id', 'subscription_id', 'created_at', 'id'),
        Index('uq_subscription_change_pending', 'subscription_id', unique=True,
              postgresql_where=text("status = 'scheduled'"), sqlite_where=text("status = 'scheduled'")),
    )


def pending_change(db, subscription):
    return db.scalar(select(SubscriptionChange).where(
        SubscriptionChange.merchant_id == subscription.merchant_id,
        SubscriptionChange.subscription_id == subscription.id,
        SubscriptionChange.status == 'scheduled'))


def eligible_price(db, merchant_id, price_id):
    return db.scalar(select(Price).join(Product, Product.id == Price.product_id).where(
        Price.id == price_id, Price.merchant_id == merchant_id,
        Product.merchant_id == merchant_id, Product.active.is_(True),
        Price.active.is_(True), Price.currency == 'PHP', Price.interval.in_(['monthly', 'yearly'])))


def resolve_change(db, change, status, now, reason=None):
    change.status, change.resolved_at, change.reason = status, now, reason
    event(db, change.merchant_id, 'customer.subscription.change_' + status, {
        'subscription_id': change.subscription_id, 'change_id': change.id,
        'from_price_id': change.from_price_id, 'to_price_id': change.to_price_id,
        'effective_at': change.effective_at.isoformat(), 'reason': reason,
    })
    db.flush()


def cancel_pending_change(db, subscription, now, reason):
    change = pending_change(db, subscription)
    if change:
        resolve_change(db, change, 'canceled', now, reason)


def apply_pending_change(db, subscription, boundary, now):
    from backend.billing import aware
    change = pending_change(db, subscription)
    if change and aware(change.effective_at) <= aware(boundary):
        if eligible_price(db, subscription.merchant_id, change.to_price_id):
            subscription.price_id = change.to_price_id
            resolve_change(db, change, 'applied', now)
        else:
            resolve_change(db, change, 'canceled', now, 'target_price_unavailable')


def change_output(row):
    from backend.billing import aware
    result = {name: getattr(row, name) for name in (
        'id', 'subscription_id', 'from_price_id', 'to_price_id', 'status',
        'effective_at', 'created_at', 'resolved_at', 'reason')}
    for name in ('effective_at', 'created_at', 'resolved_at'):
        if result[name] is not None:
            result[name] = aware(result[name])
    return result

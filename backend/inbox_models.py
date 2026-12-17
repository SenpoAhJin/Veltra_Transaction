"""Tenant-scoped inbox operational evidence."""
from uuid import uuid4
from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column
from backend.app import Base, utcnow

class InboxProcessingHistory(Base):
    __tablename__ = 'inbox_processing_history'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey('merchants.id'), index=True)
    inbox_id: Mapped[str] = mapped_column(ForeignKey('provider_event_inbox.id'), index=True)
    lease_token: Mapped[str | None] = mapped_column(String(36), nullable=True)
    outcome: Mapped[str] = mapped_column(String(32))
    error_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=utcnow)


class InboxWorkerHeartbeat(Base):
    __tablename__ = 'inbox_worker_heartbeats'
    merchant_id: Mapped[str] = mapped_column(ForeignKey('merchants.id'), primary_key=True)
    worker_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    revision: Mapped[str] = mapped_column(String(64))
    seen_at: Mapped[object] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_success_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)

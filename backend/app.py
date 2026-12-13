from __future__ import annotations

import hashlib
import hmac
import json
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Generator
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sqlalchemy import (BigInteger, Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String,
                        Text, UniqueConstraint, create_engine, func, select, text)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker
from sqlalchemy.exc import IntegrityError


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Merchant(Base):
    __tablename__ = "merchants"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[str] = mapped_column(String(24), default="owner", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SessionToken(Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Customer(Base):
    __tablename__ = "customers"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(254), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (UniqueConstraint("merchant_id", "email", name="uq_customer_merchant_email"),)


class PaymentIntent(Base):
    __tablename__ = "payment_intents"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    customer_id: Mapped[str | None] = mapped_column(ForeignKey("customers.id"), nullable=True)
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="PHP", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="requires_payment_method", index=True, nullable=False)
    description: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    livemode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
    __table_args__ = (CheckConstraint("amount > 0", name="ck_payment_amount_positive"),)


class PaymentLink(Base):
    __tablename__ = "payment_links"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="PHP", nullable=False)
    description: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    payment_intent_id: Mapped[str | None] = mapped_column(ForeignKey("payment_intents.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (CheckConstraint("amount > 0", name="ck_payment_link_amount_positive"),)


class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), nullable=False)
    key: Mapped[str] = mapped_column(String(255), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(36), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (UniqueConstraint("merchant_id", "key", name="uq_idempotency_merchant_key"),)


class LedgerTransaction(Base):
    __tablename__ = "ledger_transactions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    reference_id: Mapped[str] = mapped_column(String(36), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (UniqueConstraint("merchant_id", "reference_id", "kind", name="uq_ledger_reference_kind"),)


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    transaction_id: Mapped[str] = mapped_column(ForeignKey("ledger_transactions.id"), index=True, nullable=False)
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    account: Mapped[str] = mapped_column(String(48), nullable=False)
    side: Mapped[str] = mapped_column(String(6), nullable=False)
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (CheckConstraint("amount > 0", name="ck_ledger_amount_positive"),
                      CheckConstraint("side IN ('debit','credit')", name="ck_ledger_side"))


class Refund(Base):
    __tablename__ = "refunds"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    payment_intent_id: Mapped[str] = mapped_column(ForeignKey("payment_intents.id"), index=True, nullable=False)
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="succeeded", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (CheckConstraint("amount > 0", name="ck_refund_amount_positive"),)


class Product(Base):
    __tablename__ = "products"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Price(Base):
    __tablename__ = "prices"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.id"), index=True, nullable=False)
    unit_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="PHP", nullable=False)
    interval: Mapped[str] = mapped_column(String(16), default="one_time", nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (CheckConstraint("unit_amount > 0", name="ck_price_amount_positive"),
                      CheckConstraint("interval IN ('one_time','monthly','yearly')", name="ck_price_interval"))


class Subscription(Base):
    __tablename__ = "subscriptions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True, nullable=False)
    price_id: Mapped[str] = mapped_column(ForeignKey("prices.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="active", index=True, nullable=False)
    payment_outcome: Mapped[str] = mapped_column(String(16), default="success", nullable=False)
    current_period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    current_period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    next_payment_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    canceled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Invoice(Base):
    __tablename__ = "invoices"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    customer_id: Mapped[str] = mapped_column(ForeignKey("customers.id"), index=True, nullable=False)
    subscription_id: Mapped[str | None] = mapped_column(ForeignKey("subscriptions.id"), index=True, nullable=True)
    payment_intent_id: Mapped[str | None] = mapped_column(ForeignKey("payment_intents.id"), nullable=True)
    invoice_number: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="open", index=True, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="PHP", nullable=False)
    subtotal: Mapped[int] = mapped_column(BigInteger, nullable=False)
    total: Mapped[int] = mapped_column(BigInteger, nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_payment_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (UniqueConstraint("merchant_id", "invoice_number", name="uq_invoice_merchant_number"),
                      UniqueConstraint("subscription_id", "period_start", name="uq_invoice_subscription_period"),
                      CheckConstraint("subtotal >= 0 AND total >= 0", name="ck_invoice_totals_nonnegative"),
                      CheckConstraint("attempt_count >= 0", name="ck_invoice_attempt_nonnegative"))


class InvoiceLineItem(Base):
    __tablename__ = "invoice_line_items"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    invoice_id: Mapped[str] = mapped_column(ForeignKey("invoices.id", ondelete="CASCADE"), index=True, nullable=False)
    price_id: Mapped[str | None] = mapped_column(ForeignKey("prices.id"), nullable=True)
    description: Mapped[str] = mapped_column(String(240), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_invoice_line_quantity_positive"),
                      CheckConstraint("unit_amount > 0 AND amount > 0", name="ck_invoice_line_amount_positive"))


class BillingIdempotency(Base):
    __tablename__ = "billing_idempotency"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    key: Mapped[str] = mapped_column(String(255), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(24), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(36), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (UniqueConstraint("merchant_id", "key", name="uq_billing_idempotency_merchant_key"),)


class SandboxClock(Base):
    __tablename__ = "sandbox_clocks"
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), primary_key=True)
    current_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class Dispute(Base):
    __tablename__ = "disputes"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    payment_intent_id: Mapped[str] = mapped_column(ForeignKey("payment_intents.id"), index=True, nullable=False)
    processor_reference: Mapped[str] = mapped_column(String(128), nullable=False)
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    reason: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="needs_response", nullable=False)
    response_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (UniqueConstraint("merchant_id", "processor_reference", name="uq_dispute_merchant_reference"),
                      CheckConstraint("amount > 0", name="ck_dispute_amount_positive"),
                      CheckConstraint("status IN ('needs_response','won','lost')", name="ck_dispute_status"))


class DisputeEvidence(Base):
    __tablename__ = "dispute_evidence"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    dispute_id: Mapped[str] = mapped_column(ForeignKey("disputes.id", ondelete="CASCADE"), index=True, nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(48), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SettlementBatch(Base):
    __tablename__ = "settlement_batches"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    source_id: Mapped[str] = mapped_column(String(128), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, nullable=False)
    matched_count: Mapped[int] = mapped_column(Integer, nullable=False)
    missing_count: Mapped[int] = mapped_column(Integer, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False)
    mismatch_count: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (UniqueConstraint("merchant_id", "source_id", name="uq_settlement_batch_source"),)


class SettlementRow(Base):
    __tablename__ = "settlement_rows"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    batch_id: Mapped[str] = mapped_column(ForeignKey("settlement_batches.id", ondelete="CASCADE"), index=True, nullable=False)
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    external_id: Mapped[str] = mapped_column(String(128), nullable=False)
    payment_intent_id: Mapped[str] = mapped_column(String(36), nullable=False)
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    expected_amount: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    reason: Mapped[str] = mapped_column(String(160), nullable=False)
    __table_args__ = (UniqueConstraint("batch_id", "row_number", name="uq_settlement_batch_row_number"),
                      CheckConstraint("amount > 0", name="ck_settlement_amount_positive"),
                      CheckConstraint("status IN ('matched','missing','duplicate','mismatch')", name="ck_settlement_row_status"))


class RiskRule(Base):
    __tablename__ = "risk_rules"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    rule_key: Mapped[str] = mapped_column(String(80), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    rule_type: Mapped[str] = mapped_column(String(32), nullable=False)
    threshold: Mapped[int] = mapped_column(BigInteger, nullable=False)
    window_minutes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    points: Mapped[int] = mapped_column(Integer, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (UniqueConstraint("merchant_id", "rule_key", "version", name="uq_risk_rule_version"),
                      CheckConstraint("rule_type IN ('amount_threshold','payment_velocity')", name="ck_risk_rule_type"),
                      CheckConstraint("threshold > 0 AND points BETWEEN 1 AND 100", name="ck_risk_rule_bounds"))


class RiskAssessment(Base):
    __tablename__ = "risk_assessments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    payment_intent_id: Mapped[str] = mapped_column(ForeignKey("payment_intents.id"), index=True, nullable=False)
    ruleset_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    reasons_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (UniqueConstraint("merchant_id", "payment_intent_id", "ruleset_hash", name="uq_risk_assessment_ruleset"),
                      CheckConstraint("decision IN ('allow','review','block')", name="ck_risk_assessment_decision"))


class RiskReview(Base):
    __tablename__ = "risk_reviews"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    assessment_id: Mapped[str] = mapped_column(ForeignKey("risk_assessments.id"), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)
    decision_note: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    reviewed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    __table_args__ = (UniqueConstraint("merchant_id", "assessment_id", name="uq_risk_review_assessment"),
                      CheckConstraint("status IN ('pending','approved','rejected')", name="ck_risk_review_status"))


class GraphRelationship(Base):
    __tablename__ = "graph_relationships"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_id: Mapped[str] = mapped_column(String(36), nullable=False)
    relation: Mapped[str] = mapped_column(String(48), nullable=False)
    target_type: Mapped[str] = mapped_column(String(32), nullable=False)
    target_id: Mapped[str] = mapped_column(String(36), nullable=False)
    evidence_reference: Mapped[str] = mapped_column(String(128), nullable=False)
    evidence_summary: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (UniqueConstraint("merchant_id", "source_type", "source_id", "relation", "target_type", "target_id", name="uq_graph_relationship_identity"),)


class FinancialInsight(Base):
    __tablename__ = "financial_insights"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    observed_payment_count: Mapped[int] = mapped_column(Integer, nullable=False)
    observed_net_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    forecast_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    lower_bound: Mapped[int] = mapped_column(BigInteger, nullable=False)
    upper_bound: Mapped[int] = mapped_column(BigInteger, nullable=False)
    uncertainty: Mapped[str] = mapped_column(String(240), nullable=False)
    evidence_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (CheckConstraint("horizon_days IN (7,30,90)", name="ck_insight_horizon"),
                      CheckConstraint("observed_payment_count >= 0 AND observed_net_amount >= 0", name="ck_insight_observed_nonnegative"))


class OutboxEvent(Base):
    __tablename__ = "outbox_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    event_type: Mapped[str] = mapped_column(String(100), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class WebhookEndpoint(Base):
    __tablename__ = "webhook_endpoints"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    merchant_id: Mapped[str] = mapped_column(ForeignKey("merchants.id"), index=True, nullable=False)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    secret: Mapped[str] = mapped_column(String(128), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    event_id: Mapped[str] = mapped_column(ForeignKey("outbox_events.id"), index=True, nullable=False)
    endpoint_id: Mapped[str] = mapped_column(ForeignKey("webhook_endpoints.id"), index=True, nullable=False)
    attempt: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    response_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    attempted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class WebhookDeliveryJob(Base):
    __tablename__ = "webhook_delivery_jobs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    event_id: Mapped[str] = mapped_column(ForeignKey("outbox_events.id", ondelete="CASCADE"), nullable=False)
    endpoint_id: Mapped[str] = mapped_column(ForeignKey("webhook_endpoints.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False, index=True)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(240), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    __table_args__ = (UniqueConstraint("event_id", "endpoint_id", name="uq_webhook_job_event_endpoint"),)


DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./veltra.db")
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def set_db_context(db: Session, **values: str | bool | None) -> None:
    """Set transaction-local PostgreSQL RLS context; SQLite remains a test/local fallback."""
    if db.get_bind().dialect.name != "postgresql":
        return
    for key, value in values.items():
        db.execute(text("SELECT set_config(:setting, :value, true)"), {
            "setting": f"app.{key}",
            "value": "" if value is None else ("on" if value is True else "off" if value is False else str(value)),
        })


def password_hash(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    return f"{salt.hex()}:{digest.hex()}"


def password_valid(password: str, encoded: str) -> bool:
    salt_hex, expected = encoded.split(":", 1)
    actual = password_hash(password, bytes.fromhex(salt_hex)).split(":", 1)[1]
    return hmac.compare_digest(actual, expected)


class RegisterIn(BaseModel):
    merchant_name: str = Field(min_length=2, max_length=160)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=12, max_length=200)


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=200)


class CustomerIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    name: str = Field(min_length=1, max_length=160)


class PaymentIn(BaseModel):
    amount: int = Field(gt=0, le=100_000_000_00)
    currency: str = Field(default="PHP", min_length=3, max_length=3)
    customer_id: str | None = None
    description: str = Field(default="", max_length=240)


class ConfirmIn(BaseModel):
    payment_token: str = Field(min_length=1, max_length=100)


class RefundIn(BaseModel):
    amount: int = Field(gt=0)


class EndpointIn(BaseModel):
    url: str = Field(min_length=8, max_length=2048)


class WebhookReplayIn(BaseModel):
    endpoint_id: str = Field(min_length=1, max_length=36)


class ProductIn(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=500)


class PriceIn(BaseModel):
    product_id: str = Field(min_length=1, max_length=36)
    unit_amount: int = Field(gt=0, le=100_000_000_00)
    currency: str = Field(default="PHP", min_length=3, max_length=3)
    interval: str = Field(default="one_time", max_length=16)


class InvoiceLineIn(BaseModel):
    price_id: str = Field(min_length=1, max_length=36)
    quantity: int = Field(gt=0, le=1000)


class InvoiceIn(BaseModel):
    customer_id: str = Field(min_length=1, max_length=36)
    lines: list[InvoiceLineIn] = Field(min_items=1, max_items=50)


class SubscriptionIn(BaseModel):
    customer_id: str = Field(min_length=1, max_length=36)
    price_id: str = Field(min_length=1, max_length=36)
    payment_token: str = Field(min_length=1, max_length=100)


class SubscriptionScenarioIn(BaseModel):
    payment_token: str = Field(min_length=1, max_length=100)


class SubscriptionCancelIn(BaseModel):
    at_period_end: bool = False


class ClockAdvanceIn(BaseModel):
    days: int = Field(gt=0, le=3650)


class DisputeIn(BaseModel):
    payment_intent_id: str = Field(min_length=1, max_length=36)
    processor_reference: str = Field(min_length=1, max_length=128)
    amount: int = Field(gt=0, le=100_000_000_00)
    reason: str = Field(min_length=3, max_length=500)


class DisputeEvidenceIn(BaseModel):
    evidence_type: str = Field(min_length=1, max_length=48)
    description: str = Field(min_length=3, max_length=1000)


class DisputeDecisionIn(BaseModel):
    outcome: str = Field(min_length=1, max_length=16)


class SettlementRowIn(BaseModel):
    external_id: str = Field(min_length=1, max_length=128)
    payment_intent_id: str = Field(min_length=1, max_length=36)
    amount: int = Field(gt=0, le=100_000_000_00)
    currency: str = Field(default="PHP", min_length=3, max_length=3)


class SettlementImportIn(BaseModel):
    source_id: str = Field(min_length=1, max_length=128)
    rows: list[SettlementRowIn] = Field(min_items=1, max_items=1000)


class RiskRuleIn(BaseModel):
    rule_key: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=160)
    rule_type: str = Field(min_length=1, max_length=32)
    threshold: int = Field(gt=0, le=100_000_000_00)
    window_minutes: int = Field(default=0, ge=0, le=1440)
    points: int = Field(ge=1, le=100)
    enabled: bool = True


class RiskAssessmentIn(BaseModel):
    payment_intent_id: str = Field(min_length=1, max_length=36)


class RiskReviewDecisionIn(BaseModel):
    outcome: str = Field(min_length=1, max_length=16)
    note: str = Field(min_length=3, max_length=1000)


class GraphBuildIn(BaseModel):
    customer_id: str | None = Field(default=None, min_length=1, max_length=36)


class InsightIn(BaseModel):
    horizon_days: int = Field(default=30)


class PaymentLinkIn(BaseModel):
    amount: int = Field(gt=0, le=100_000_000_00)
    description: str = Field(default="", max_length=240)


class CheckoutIn(BaseModel):
    payment_token: str = Field(min_length=1, max_length=100)


class AssistantQuestion(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class PaymentOut(BaseModel):
    class Config:
        orm_mode = True
    id: str
    amount: int
    currency: str
    status: str
    description: str
    livemode: bool
    created_at: datetime


app = FastAPI(title="Veltra Sandbox API", version="0.1.0", description="Simulated payments only. No live processing.")


def current_user(authorization: str | None = Header(default=None), db: Session = Depends(get_db)) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "Bearer session required")
    token = authorization.split(" ", 1)[1]
    session_hash = hashlib.sha256(token.encode()).hexdigest()
    set_db_context(db, session_hash=session_hash)
    row = db.get(SessionToken, session_hash)
    expiry = row.expires_at if row else None
    if expiry is not None and expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if not row or expiry <= utcnow():
        raise HTTPException(401, "Session is invalid or expired")
    user = db.get(User, row.user_id)
    if not user:
        raise HTTPException(401, "Session is invalid")
    set_db_context(db, merchant_id=user.merchant_id, auth_lookup=False)
    return user


def event(db: Session, merchant_id: str, event_type: str, data: dict) -> OutboxEvent:
    row = OutboxEvent(merchant_id=merchant_id, event_type=event_type,
                      payload=json.dumps({"id": str(uuid4()), "type": event_type, "data": data}, separators=(",", ":")))
    db.add(row)
    return row


def post_ledger(db: Session, merchant_id: str, ref: str, kind: str, debit: str, credit: str, amount: int, currency: str) -> None:
    if db.scalar(select(LedgerTransaction).where(LedgerTransaction.merchant_id == merchant_id,
             LedgerTransaction.reference_id == ref, LedgerTransaction.kind == kind)):
        return
    if kind == "charge":
        from backend.identity_api import require_charge_capability
        require_charge_capability(db, merchant_id)
    tx = LedgerTransaction(merchant_id=merchant_id, reference_id=ref, kind=kind)
    db.add(tx)
    db.flush()
    db.add_all([
        LedgerEntry(transaction_id=tx.id, merchant_id=merchant_id, account=debit, side="debit", amount=amount, currency=currency),
        LedgerEntry(transaction_id=tx.id, merchant_id=merchant_id, account=credit, side="credit", amount=amount, currency=currency),
    ])


@app.get("/health")
def health():
    return {"status": "ok", "mode": "simulated", "live_processing": False}


@app.post("/v1/auth/register", status_code=201)
def register(body: RegisterIn, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    set_db_context(db, auth_lookup=True)
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "An account with this email already exists")
    set_db_context(db, auth_lookup=False)
    merchant = Merchant(id=str(uuid4()), name=body.merchant_name.strip())
    set_db_context(db, merchant_id=merchant.id)
    db.add(merchant)
    db.flush()
    user = User(merchant_id=merchant.id, email=email, password_hash=password_hash(body.password))
    db.add(user)
    db.flush()
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    set_db_context(db, session_hash=token_hash)
    ttl = int(os.getenv("SESSION_TTL_HOURS", "24"))
    db.add(SessionToken(token_hash=token_hash, user_id=user.id,
                        expires_at=utcnow() + timedelta(hours=ttl)))
    db.commit()
    return {"access_token": token, "token_type": "bearer", "merchant_id": merchant.id, "merchant_name": merchant.name}


@app.post("/v1/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    set_db_context(db, auth_lookup=True)
    user = db.scalar(select(User).where(User.email == body.email.strip().lower()))
    if not user or not password_valid(body.password, user.password_hash):
        raise HTTPException(401, "Email or password is incorrect")
    set_db_context(db, auth_lookup=False, merchant_id=user.merchant_id)
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    set_db_context(db, session_hash=token_hash)
    db.add(SessionToken(token_hash=token_hash, user_id=user.id,
                        expires_at=utcnow() + timedelta(hours=int(os.getenv("SESSION_TTL_HOURS", "24")))))
    db.commit()
    return {"access_token": token, "token_type": "bearer", "merchant_id": user.merchant_id}


@app.get("/v1/me")
def me(user: User = Depends(current_user), db: Session = Depends(get_db)):
    merchant = db.get(Merchant, user.merchant_id)
    return {"email": user.email, "role": user.role, "merchant_id": user.merchant_id, "merchant_name": merchant.name}


@app.post("/v1/auth/logout")
def logout(user: User = Depends(current_user), authorization: str = Header(),
           db: Session = Depends(get_db)):
    """Revoke the presented session without deleting authentication history."""
    token_hash = hashlib.sha256(authorization.split(" ", 1)[1].encode()).hexdigest()
    row = db.get(SessionToken, token_hash)
    row.expires_at = utcnow()
    event(db, user.merchant_id, "security.session_revoked", {"user_id": user.id})
    db.commit()
    return {"status": "revoked"}


@app.post("/v1/customers", status_code=201)
def create_customer(body: CustomerIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = Customer(merchant_id=user.merchant_id, email=body.email.strip().lower(), name=body.name.strip())
    db.add(row)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(409, "A customer with this email already exists")
    return {"id": row.id, "email": row.email, "name": row.name}


@app.get("/v1/customers")
def list_customers(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Customer).where(Customer.merchant_id == user.merchant_id).order_by(Customer.created_at.desc())).all()
    return [{"id": x.id, "email": x.email, "name": x.name, "created_at": x.created_at} for x in rows]


@app.post("/v1/payment_intents", status_code=201, response_model=PaymentOut)
def create_payment(body: PaymentIn, idempotency_key: str = Header(alias="Idempotency-Key", min_length=1, max_length=255),
                   user: User = Depends(current_user), db: Session = Depends(get_db)):
    currency = body.currency.upper()
    if currency != "PHP":
        raise HTTPException(422, "Sandbox currently supports PHP only; cross-currency reporting is not implemented")
    request_hash = hashlib.sha256(body.json().encode()).hexdigest()
    existing = db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.merchant_id == user.merchant_id,
                                                          IdempotencyRecord.key == idempotency_key))
    if existing:
        if not hmac.compare_digest(existing.request_hash, request_hash):
            raise HTTPException(409, "Idempotency key was already used with a different request")
        return db.get(PaymentIntent, existing.resource_id)
    if body.customer_id and not db.scalar(select(Customer).where(Customer.id == body.customer_id, Customer.merchant_id == user.merchant_id)):
        raise HTTPException(404, "Customer not found")
    row = PaymentIntent(merchant_id=user.merchant_id, customer_id=body.customer_id, amount=body.amount,
                        currency=currency, description=body.description, livemode=False)
    db.add(row)
    db.flush()
    db.add(IdempotencyRecord(merchant_id=user.merchant_id, key=idempotency_key, request_hash=request_hash, resource_id=row.id))
    event(db, user.merchant_id, "payment_intent.created", {"payment_intent_id": row.id, "amount": row.amount, "currency": row.currency})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        prior = db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.merchant_id == user.merchant_id,
                                                            IdempotencyRecord.key == idempotency_key))
        if prior and hmac.compare_digest(prior.request_hash, request_hash):
            return db.get(PaymentIntent, prior.resource_id)
        raise HTTPException(409, "Idempotency key is already in use")
    return row


@app.get("/v1/payment_intents", response_model=list[PaymentOut])
def list_payments(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return db.scalars(select(PaymentIntent).where(PaymentIntent.merchant_id == user.merchant_id).order_by(PaymentIntent.created_at.desc()).limit(100)).all()


def simulate_outcome(token: str) -> str:
    if token == "tok_success":
        return "succeeded"
    if token == "tok_declined":
        return "failed"
    if token == "tok_timeout":
        return "processing"
    if token == "tok_requires_action":
        return "requires_action"
    raise HTTPException(422, "Use a documented sandbox token; raw payment credentials are not accepted")


@app.post("/v1/payment_intents/{payment_id}/confirm", response_model=PaymentOut)
def confirm_payment(payment_id: str, body: ConfirmIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.scalar(select(PaymentIntent).where(PaymentIntent.id == payment_id, PaymentIntent.merchant_id == user.merchant_id).with_for_update())
    if not row:
        raise HTTPException(404, "Payment intent not found")
    if row.status == "succeeded":
        return row
    if row.status not in {"requires_payment_method", "requires_action"}:
        raise HTTPException(409, f"Cannot confirm a payment in {row.status} state")
    row.status = simulate_outcome(body.payment_token)
    if row.status == "succeeded":
        post_ledger(db, user.merchant_id, row.id, "charge", "provider_clearing", "merchant_payable", row.amount, row.currency)
        event(db, user.merchant_id, "payment_intent.succeeded", {"payment_intent_id": row.id, "amount": row.amount, "currency": row.currency})
    elif row.status == "failed":
        event(db, user.merchant_id, "payment_intent.payment_failed", {"payment_intent_id": row.id})
    else:
        event(db, user.merchant_id, f"payment_intent.{row.status}", {"payment_intent_id": row.id})
    db.commit()
    return row


@app.post("/v1/payment_intents/{payment_id}/resolve", response_model=PaymentOut)
def resolve_processing_payment(payment_id: str, body: ConfirmIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Resolve an uncertain sandbox attempt once a deterministic outcome is known."""
    row = db.scalar(select(PaymentIntent).where(
        PaymentIntent.id == payment_id,
        PaymentIntent.merchant_id == user.merchant_id,
    ).with_for_update())
    if not row:
        raise HTTPException(404, "Payment intent not found")
    # A repeated or late callback cannot change a terminal outcome or repost the ledger.
    if row.status in {"succeeded", "failed"}:
        return row
    if row.status != "processing":
        raise HTTPException(409, f"Cannot resolve a payment in {row.status} state")
    outcome = simulate_outcome(body.payment_token)
    if outcome not in {"succeeded", "failed"}:
        raise HTTPException(422, "Resolution requires a final sandbox outcome token")
    row.status = outcome
    if outcome == "succeeded":
        post_ledger(db, user.merchant_id, row.id, "charge", "provider_clearing", "merchant_payable", row.amount, row.currency)
    event(db, user.merchant_id, f"payment_intent.{outcome}", {
        "payment_intent_id": row.id,
        "amount": row.amount,
        "currency": row.currency,
        "resolution": "sandbox_unknown_outcome",
    })
    db.commit()
    return row


@app.post("/v1/payment_links", status_code=201)
def create_payment_link(body: PaymentLinkIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = PaymentLink(merchant_id=user.merchant_id, amount=body.amount, currency="PHP", description=body.description)
    db.add(row)
    db.commit()
    return {"id": row.id, "url": f"/checkout/{row.id}", "amount": row.amount, "currency": row.currency,
            "description": row.description, "status": "active", "livemode": False}


@app.get("/v1/payment_links")
def list_payment_links(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(PaymentLink).where(PaymentLink.merchant_id == user.merchant_id).order_by(PaymentLink.created_at.desc())).all()
    return [{"id": x.id, "url": f"/checkout/{x.id}", "amount": x.amount, "currency": x.currency,
             "description": x.description, "status": "paid" if x.payment_intent_id else ("active" if x.active else "inactive"),
             "payment_intent_id": x.payment_intent_id} for x in rows]


@app.get("/checkout/{link_id}", response_class=HTMLResponse)
def checkout_page(link_id: str, db: Session = Depends(get_db)):
    set_db_context(db, public_checkout=True)
    row = db.get(PaymentLink, link_id)
    if not row or not row.active:
        raise HTTPException(404, "Payment link is unavailable")
    set_db_context(db, public_checkout=False, merchant_id=row.merchant_id)
    if row.payment_intent_id:
        return HTMLResponse("<h1>Payment link completed</h1><p>This sandbox payment link has already been used.</p>")
    amount = f"₱{row.amount / 100:,.2f}"
    safe_description = row.description.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#x27;")
    return HTMLResponse(f'''<!doctype html><html lang="en"><meta name="viewport" content="width=device-width"><title>Veltra Checkout</title>
    <style>body{{font:16px system-ui;background:#f3f6f7;color:#17232b;max-width:540px;margin:8vh auto;padding:20px}}main{{background:white;padding:28px;border:1px solid #dfe8e8;border-radius:16px}}button{{background:#157d70;color:white;border:0;border-radius:8px;padding:12px 18px;font:inherit;cursor:pointer}}.badge{{color:#15563e;background:#d9f3e7;border-radius:99px;padding:6px 10px;font-size:12px}}</style>
    <main><span class="badge">SIMULATED · NO REAL MONEY MOVES</span><h1>Complete your payment</h1><p>{safe_description}</p><h2>{amount}</h2><p>This sandbox checkout uses test tokens only. Never enter card details.</p><button onclick="pay('tok_success')">Simulate successful payment</button> <button onclick="pay('tok_declined')">Simulate decline</button><p id="result"></p></main>
    <script>async function pay(token){{let r=await fetch('/v1/checkout/{row.id}/pay',{{method:'POST',headers:{{'Content-Type':'application/json','Idempotency-Key':crypto.randomUUID()}},body:JSON.stringify({{payment_token:token}})}});let x=await r.json();document.querySelector('#result').textContent=r.ok?'Payment '+x.status+' · '+x.id:(x.detail||'Payment unavailable')}}</script></html>''')


@app.post("/v1/checkout/{link_id}/pay", response_model=PaymentOut)
def pay_payment_link(link_id: str, body: CheckoutIn,
                     idempotency_key: str = Header(alias="Idempotency-Key", min_length=1, max_length=255),
                     db: Session = Depends(get_db)):
    set_db_context(db, public_checkout=True)
    link = db.scalar(select(PaymentLink).where(PaymentLink.id == link_id, PaymentLink.active.is_(True)))
    if not link:
        raise HTTPException(404, "Payment link is unavailable")
    set_db_context(db, public_checkout=False, merchant_id=link.merchant_id)
    link = db.scalar(select(PaymentLink).where(
        PaymentLink.id == link_id,
        PaymentLink.merchant_id == link.merchant_id,
        PaymentLink.active.is_(True),
    ).with_for_update())
    if not link:
        raise HTTPException(404, "Payment link is unavailable")
    if link.payment_intent_id:
        return db.get(PaymentIntent, link.payment_intent_id)
    request_hash = hashlib.sha256(json.dumps({"link_id": link_id, "payment_token": body.payment_token}, sort_keys=True).encode()).hexdigest()
    existing = db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.merchant_id == link.merchant_id,
                                                          IdempotencyRecord.key == idempotency_key))
    if existing:
        if not hmac.compare_digest(existing.request_hash, request_hash):
            raise HTTPException(409, "Idempotency key was already used with a different request")
        return db.get(PaymentIntent, existing.resource_id)
    payment = PaymentIntent(merchant_id=link.merchant_id, amount=link.amount, currency=link.currency,
                           description=link.description, livemode=False)
    db.add(payment)
    db.flush()
    db.add(IdempotencyRecord(merchant_id=link.merchant_id, key=idempotency_key,
                             request_hash=request_hash, resource_id=payment.id))
    payment.status = simulate_outcome(body.payment_token)
    if payment.status == "succeeded":
        post_ledger(db, link.merchant_id, payment.id, "charge", "provider_clearing", "merchant_payable", payment.amount, payment.currency)
        link.payment_intent_id = payment.id
        event(db, link.merchant_id, "payment_intent.succeeded", {"payment_intent_id": payment.id, "amount": payment.amount, "currency": payment.currency})
    elif payment.status == "failed":
        event(db, link.merchant_id, "payment_intent.payment_failed", {"payment_intent_id": payment.id})
    else:
        event(db, link.merchant_id, f"payment_intent.{payment.status}", {"payment_intent_id": payment.id})
    db.commit()
    return payment


@app.post("/v1/payment_intents/{payment_id}/refunds", status_code=201)
def refund_payment(payment_id: str, body: RefundIn,
                   idempotency_key: str = Header(alias="Idempotency-Key", min_length=1, max_length=255),
                   user: User = Depends(current_user), db: Session = Depends(get_db)):
    request_hash = hashlib.sha256(json.dumps({"payment_id": payment_id, "amount": body.amount}, sort_keys=True).encode()).hexdigest()
    existing_key = db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.merchant_id == user.merchant_id,
                                                              IdempotencyRecord.key == idempotency_key))
    if existing_key:
        if not hmac.compare_digest(existing_key.request_hash, request_hash):
            raise HTTPException(409, "Idempotency key was already used with a different request")
        prior = db.get(Refund, existing_key.resource_id)
        if prior:
            return {"id": prior.id, "payment_intent_id": prior.payment_intent_id, "amount": prior.amount,
                    "status": prior.status, "livemode": False}
    row = db.scalar(select(PaymentIntent).where(PaymentIntent.id == payment_id, PaymentIntent.merchant_id == user.merchant_id).with_for_update())
    if not row:
        raise HTTPException(404, "Payment intent not found")
    if row.status != "succeeded":
        raise HTTPException(409, "Only captured sandbox payments can be refunded")
    refunded = db.scalar(select(func.coalesce(func.sum(Refund.amount), 0)).where(Refund.payment_intent_id == row.id)) or 0
    if body.amount > row.amount - refunded:
        raise HTTPException(422, "Refund exceeds the remaining refundable amount")
    refund = Refund(merchant_id=user.merchant_id, payment_intent_id=row.id, amount=body.amount)
    db.add(refund)
    db.flush()
    db.add(IdempotencyRecord(merchant_id=user.merchant_id, key=idempotency_key,
                             request_hash=request_hash, resource_id=refund.id))
    post_ledger(db, user.merchant_id, refund.id, "refund", "merchant_payable", "provider_clearing", body.amount, row.currency)
    event(db, user.merchant_id, "refund.succeeded", {"refund_id": refund.id, "payment_intent_id": row.id, "amount": body.amount})
    db.commit()
    return {"id": refund.id, "payment_intent_id": row.id, "amount": refund.amount, "status": refund.status, "livemode": False}


@app.get("/v1/ledger/entries")
def list_ledger_entries(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(LedgerEntry).where(LedgerEntry.merchant_id == user.merchant_id)
                      .order_by(LedgerEntry.created_at, LedgerEntry.id)).all()
    return [{"id": x.id, "transaction_id": x.transaction_id, "account": x.account,
             "side": x.side, "amount": x.amount, "currency": x.currency, "created_at": x.created_at} for x in rows]


@app.get("/v1/dashboard/summary")
def dashboard_summary(user: User = Depends(current_user), db: Session = Depends(get_db)):
    payments = db.scalars(select(PaymentIntent).where(PaymentIntent.merchant_id == user.merchant_id)).all()
    succeeded = [p for p in payments if p.status == "succeeded"]
    refunded = db.scalar(select(func.coalesce(func.sum(Refund.amount), 0)).where(Refund.merchant_id == user.merchant_id)) or 0
    return {"payment_count": len(payments), "succeeded_count": len(succeeded),
            "gross_volume": sum(p.amount for p in succeeded), "refunded_amount": int(refunded),
            "currency": "PHP", "mode": "SIMULATED — no real money moves"}


@app.post("/v1/assistant/ask")
def assistant_ask(body: AssistantQuestion, user: User = Depends(current_user), db: Session = Depends(get_db)):
    question = body.question.casefold()
    if any(phrase in question for phrase in ("another merchant", "other merchant", "another account", "different merchant")):
        raise HTTPException(403, "The assistant can answer only from your merchant's records")
    payments = db.scalars(select(PaymentIntent).where(PaymentIntent.merchant_id == user.merchant_id)).all()
    if "refund" in question:
        total = int(db.scalar(select(func.coalesce(func.sum(Refund.amount), 0)).where(Refund.merchant_id == user.merchant_id)) or 0)
        answer = f"Your recorded sandbox refunds total ₱{total / 100:,.2f}."
        source = "refunds.amount filtered by authenticated merchant_id"
    elif any(word in question for word in ("fail", "declin", "unsuccessful")):
        count = sum(p.status == "failed" for p in payments)
        answer = f"You have {count} failed sandbox payment{'s' if count != 1 else ''} recorded."
        source = "payment_intents.status filtered by authenticated merchant_id"
    elif any(word in question for word in ("payment", "transaction", "volume", "sales", "revenue")):
        succeeded = [p for p in payments if p.status == "succeeded"]
        total = sum(p.amount for p in succeeded)
        answer = f"You have {len(succeeded)} successful sandbox payment{'s' if len(succeeded) != 1 else ''}, totaling ₱{total / 100:,.2f}."
        source = "payment_intents.amount/status filtered by authenticated merchant_id"
    else:
        raise HTTPException(422, "Ask about payment volume, payment failures, or refunds")
    return {"answer": answer, "period": "all time", "currency": "PHP", "source": source,
            "computed_at": utcnow(), "mode": "simulated", "read_only": True}


@app.post("/v1/webhook_endpoints", status_code=201)
def create_webhook_endpoint(body: EndpointIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    from backend.webhook_worker import _validated_local_url
    if not _validated_local_url(body.url):
        raise HTTPException(422, "Sandbox webhook delivery is restricted to localhost test receivers")
    row = WebhookEndpoint(merchant_id=user.merchant_id, url=body.url, secret="whsec_" + secrets.token_urlsafe(24))
    db.add(row)
    db.commit()
    return {"id": row.id, "url": row.url, "secret": row.secret, "enabled": row.enabled}


@app.get("/v1/webhook_endpoints")
def list_webhook_endpoints(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(WebhookEndpoint).where(
        WebhookEndpoint.merchant_id == user.merchant_id,
    ).order_by(WebhookEndpoint.id)).all()
    return [{"id": row.id, "url": row.url, "enabled": row.enabled} for row in rows]


@app.post("/v1/outbox/{event_id}/deliver")
def deliver_event(event_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    outbox = db.scalar(select(OutboxEvent).where(OutboxEvent.id == event_id, OutboxEvent.merchant_id == user.merchant_id))
    if not outbox:
        raise HTTPException(404, "Event not found")
    from backend.webhook_worker import enqueue_pending
    queued = enqueue_pending(db)
    jobs = db.scalars(select(WebhookDeliveryJob).where(WebhookDeliveryJob.event_id == event_id)).all()
    return {"event_id": event_id, "queued": queued, "deliveries": [
        {"endpoint_id": job.endpoint_id, "status": job.status, "attempt_count": job.attempt_count,
         "next_attempt_at": job.next_attempt_at}
        for job in jobs
    ]}


@app.get("/v1/webhook_endpoints/{endpoint_id}/deliveries")
def list_webhook_deliveries(endpoint_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    endpoint = db.scalar(select(WebhookEndpoint).where(
        WebhookEndpoint.id == endpoint_id,
        WebhookEndpoint.merchant_id == user.merchant_id,
    ))
    if not endpoint:
        raise HTTPException(404, "Webhook endpoint not found")
    jobs = db.execute(select(WebhookDeliveryJob, OutboxEvent).join(
        OutboxEvent, OutboxEvent.id == WebhookDeliveryJob.event_id,
    ).where(
        WebhookDeliveryJob.endpoint_id == endpoint.id,
        OutboxEvent.merchant_id == user.merchant_id,
    ).order_by(WebhookDeliveryJob.created_at.desc()).limit(100)).all()
    result = []
    for job, event_row in jobs:
        attempts = db.scalars(select(WebhookDelivery).where(
            WebhookDelivery.event_id == event_row.id,
            WebhookDelivery.endpoint_id == endpoint.id,
        ).order_by(WebhookDelivery.attempted_at)).all()
        result.append({
            "event_id": event_row.id,
            "event_type": event_row.event_type,
            "status": job.status,
            "attempt_count": job.attempt_count,
            "next_attempt_at": job.next_attempt_at,
            "last_error": job.last_error,
            "attempts": [{"attempt": item.attempt, "status": item.status,
                          "response_code": item.response_code, "attempted_at": item.attempted_at}
                         for item in attempts],
        })
    return result


@app.post("/v1/outbox/{event_id}/replay", status_code=202)
def replay_event(event_id: str, body: WebhookReplayIn,
                 user: User = Depends(current_user), db: Session = Depends(get_db)):
    outbox = db.scalar(select(OutboxEvent).where(
        OutboxEvent.id == event_id,
        OutboxEvent.merchant_id == user.merchant_id,
    ))
    if not outbox:
        raise HTTPException(404, "Event not found")
    endpoint = db.scalar(select(WebhookEndpoint).where(
        WebhookEndpoint.id == body.endpoint_id,
        WebhookEndpoint.merchant_id == user.merchant_id,
        WebhookEndpoint.enabled.is_(True),
    ))
    if not endpoint:
        raise HTTPException(404, "Enabled webhook endpoint not found")
    job = db.scalar(select(WebhookDeliveryJob).where(
        WebhookDeliveryJob.event_id == event_id,
        WebhookDeliveryJob.endpoint_id == endpoint.id,
    ))
    if job is None:
        job = WebhookDeliveryJob(event_id=event_id, endpoint_id=endpoint.id,
                                 status="pending", next_attempt_at=utcnow())
        db.add(job)
    else:
        job.status = "pending"
        job.attempt_count = 0
        job.next_attempt_at = utcnow()
        job.lease_until = None
        job.last_error = None
    outbox.delivered_at = None
    db.commit()
    return {"event_id": event_id, "endpoint_id": endpoint.id,
            "status": "pending", "replay": True}


@app.get("/v1/events")
def list_events(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(OutboxEvent).where(OutboxEvent.merchant_id == user.merchant_id).order_by(OutboxEvent.created_at.desc()).limit(100)).all()
    return [{"id": r.id, "type": r.event_type, "payload": json.loads(r.payload), "created_at": r.created_at, "delivered": r.delivered_at is not None} for r in rows]


@app.get("/", response_class=HTMLResponse)
def home():
    return HTMLResponse(DASHBOARD_HTML.replace(
        '<nav><a href="/identity">Identity verification</a> ? <a href="/billing">Billing</a></nav><h1 id="welcome">Overview</h1>',
        '<nav><a href="/identity">Identity verification</a> ? <a href="/billing">Billing</a></nav><h1 id="welcome">Overview</h1><a href="/billing" style="display:inline-block;padding:10px 14px;background:#157d70;color:white;border-radius:8px;text-decoration:none">Open billing</a>',
    ))


@app.get("/billing", response_class=HTMLResponse)
def billing_console():
    return HTMLResponse(BILLING_HTML)


BILLING_HTML = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Veltra billing sandbox</title><style>
:root{font-family:Inter,ui-sans-serif,system-ui,sans-serif;color:#17232b;background:#f3f6f7}*{box-sizing:border-box}body{margin:0}.bar{background:#102e35;color:white;padding:18px 5vw;display:flex;justify-content:space-between}.wrap{max-width:1100px;margin:28px auto;padding:0 18px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:16px}.card{background:white;border:1px solid #e2e9ea;border-radius:14px;padding:18px;margin-bottom:16px}input,select,button{font:inherit;width:100%;padding:10px;border:1px solid #ccd8da;border-radius:8px;margin:5px 0}button{background:#157d70;color:white;border:0;font-weight:650;cursor:pointer}.muted{color:#62747a}.row{display:flex;gap:10px;align-items:center}li{padding:9px;border-bottom:1px solid #edf1f1}.pill{background:#d9f3e7;padding:4px 8px;border-radius:20px}.notice{padding:10px;background:#fff4dd;border-radius:8px}@media(max-width:620px){.row{display:block}}</style></head><body><header class="bar"><b>VELTRA · BILLING SANDBOX</b><a href="/" style="color:white">Merchant overview</a></header><div class="wrap"><p class="notice">Simulated billing only. Uses PHP minor units, synthetic payment outcomes and a merchant-specific sandbox clock.</p><div id="auth" class="card"><h2>Sign in to manage billing</h2><input id="email" type="email" placeholder="Owner email"><input id="password" type="password" placeholder="Password"><button onclick="login()">Sign in</button><p id="authmsg" class="muted"></p></div><div id="content" class="hidden"><div class="grid"><section class="card"><h2>Create product and price</h2><input id="pname" placeholder="Product name"><input id="pdesc" placeholder="Description"><input id="amount" type="number" min="1" placeholder="Amount in centavos"><select id="interval"><option value="one_time">One time</option><option value="monthly">Monthly</option><option value="yearly">Yearly</option></select><button onclick="createPrice()">Create product and price</button><p id="productmsg" class="muted"></p></section><section class="card"><h2>Create invoice</h2><select id="customer"></select><select id="oneprice"></select><input id="quantity" type="number" min="1" max="1000" value="1"><button onclick="createInvoice()">Create invoice</button><p id="invoicemsg" class="muted"></p></section><section class="card"><h2>Start subscription</h2><select id="subcustomer"></select><select id="recurring"></select><select id="scenario"><option value="tok_success">Simulate success</option><option value="tok_declined">Simulate decline</option></select><button onclick="createSubscription()">Create subscription</button><p id="submsg" class="muted"></p></section></div><section class="card"><h2>Create billing customer</h2><div class="row"><input id="cname" placeholder="Customer name"><input id="cemail" type="email" placeholder="Customer email"><button onclick="createCustomer()">Add customer</button></div><p id="customermsg" class="muted"></p></section><section class="card"><h2>Sandbox clock</h2><div class="row"><span id="clock"></span><input id="days" type="number" min="1" max="3650" value="30"><button onclick="advanceClock()">Advance days</button></div><p id="clockmsg" class="muted"></p></section><section class="card"><h2>Invoices</h2><ul id="invoices"></ul></section><section class="card"><h2>Subscriptions</h2><ul id="subscriptions"></ul></section></div></div><script>
let token=localStorage.getItem('veltra_token');const authHeaders=()=>({'Authorization':'Bearer '+token,'Content-Type':'application/json'});async function api(path,opt={}){const r=await fetch(path,{...opt,headers:{...authHeaders(),...(opt.headers||{})}});const x=await r.json();if(!r.ok)throw Error(x.detail||'Request failed');return x}async function login(){try{const x=await api('/v1/auth/login',{method:'POST',body:JSON.stringify({email:document.querySelector('#email').value,password:document.querySelector('#password').value})});token=x.access_token;localStorage.setItem('veltra_token',token);await load()}catch(e){document.querySelector('#authmsg').textContent=e.message}}function option(select,label,value){const o=document.createElement('option');o.value=value;o.textContent=label;select.append(o)}async function load(){try{await api('/v1/me');document.querySelector('#auth').classList.add('hidden');document.querySelector('#content').classList.remove('hidden');const [customers,prices,invoices,subs,clock]=await Promise.all([api('/v1/customers'),api('/v1/prices'),api('/v1/invoices'),api('/v1/subscriptions'),api('/v1/billing/clock')]);for(const id of ['customer','subcustomer']){const s=document.querySelector('#'+id);s.replaceChildren();customers.forEach(c=>option(s,c.name+' · '+c.email,c.id))}for(const [id,filter] of [['oneprice',p=>p.interval==='one_time'],['recurring',p=>p.interval!=='one_time']]){const s=document.querySelector('#'+id);s.replaceChildren();prices.filter(filter).forEach(p=>option(s,(p.unit_amount/100).toLocaleString('en-PH',{style:'currency',currency:p.currency})+' · '+p.interval,p.id))}renderList('invoices',invoices,x=>x.invoice_number+' · '+x.status+' · '+(x.total/100).toLocaleString('en-PH',{style:'currency',currency:x.currency}));renderList('subscriptions',subs,x=>x.status+' · '+x.id.slice(0,8)+' · renews '+new Date(x.current_period_end).toLocaleDateString());document.querySelector('#clock').textContent=new Date(clock.current_time).toLocaleString()}catch(e){document.querySelector('#auth').classList.remove('hidden');document.querySelector('#authmsg').textContent=e.message}}function renderList(id,rows,label){const ul=document.querySelector('#'+id);ul.replaceChildren();if(!rows.length){const li=document.createElement('li');li.textContent='No records yet';ul.append(li)}rows.forEach(x=>{const li=document.createElement('li');li.textContent=label(x);ul.append(li)})}async function createPrice(){try{const p=await api('/v1/products',{method:'POST',body:JSON.stringify({name:document.querySelector('#pname').value,description:document.querySelector('#pdesc').value})});const price=await api('/v1/prices',{method:'POST',body:JSON.stringify({product_id:p.id,unit_amount:Number(document.querySelector('#amount').value),interval:document.querySelector('#interval').value,currency:'PHP'})});document.querySelector('#productmsg').textContent='Created '+p.name+' · '+price.interval;await load()}catch(e){document.querySelector('#productmsg').textContent=e.message}}async function createInvoice(){try{const x=await api('/v1/invoices',{method:'POST',headers:{'Idempotency-Key':crypto.randomUUID()},body:JSON.stringify({customer_id:document.querySelector('#customer').value,lines:[{price_id:document.querySelector('#oneprice').value,quantity:Number(document.querySelector('#quantity').value)}]})});const token=prompt('Sandbox scenario: tok_success or tok_declined','tok_success');if(token)await api('/v1/invoices/'+x.id+'/pay',{method:'POST',headers:{'Idempotency-Key':crypto.randomUUID()},body:JSON.stringify({payment_token:token})});document.querySelector('#invoicemsg').textContent='Invoice '+x.invoice_number+' created';await load()}catch(e){document.querySelector('#invoicemsg').textContent=e.message}}async function createSubscription(){try{const x=await api('/v1/subscriptions',{method:'POST',headers:{'Idempotency-Key':crypto.randomUUID()},body:JSON.stringify({customer_id:document.querySelector('#subcustomer').value,price_id:document.querySelector('#recurring').value,payment_token:document.querySelector('#scenario').value})});document.querySelector('#submsg').textContent='Subscription '+x.status+' · '+x.id;await load()}catch(e){document.querySelector('#submsg').textContent=e.message}}async function createCustomer(){try{const x=await api('/v1/customers',{method:'POST',body:JSON.stringify({name:document.querySelector('#cname').value,email:document.querySelector('#cemail').value})});document.querySelector('#customermsg').textContent='Added '+x.name;await load()}catch(e){document.querySelector('#customermsg').textContent=e.message}}async function advanceClock(){try{const x=await api('/v1/billing/clock/advance',{method:'POST',body:JSON.stringify({days:Number(document.querySelector('#days').value)})});document.querySelector('#clockmsg').textContent='Processed '+x.subscription_invoices_processed+' renewal or retry invoice(s)';await load()}catch(e){document.querySelector('#clockmsg').textContent=e.message}}if(token)load();
</script></body></html>'''


DASHBOARD_HTML = r'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Veltra — Sandbox</title><style>
:root{font-family:Inter,ui-sans-serif,system-ui,sans-serif;color:#17232b;background:#f3f6f7}*{box-sizing:border-box}body{margin:0}.bar{background:#102e35;color:white;padding:18px 5vw;display:flex;justify-content:space-between;align-items:center}.brand{font-weight:750;letter-spacing:.08em}.badge{font-size:12px;background:#d9f3e7;color:#15563e;padding:6px 10px;border-radius:99px}.wrap{max-width:1120px;margin:32px auto;padding:0 20px}.muted{color:#62747a}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:24px 0}.card,section{background:white;border:1px solid #e2e9ea;border-radius:14px;padding:20px}.metric{font-size:26px;font-weight:700;margin-top:8px}main{display:grid;grid-template-columns:1fr 1.4fr;gap:16px}input,button{font:inherit;width:100%;padding:11px;border:1px solid #ccd8da;border-radius:8px;margin:6px 0}button{background:#157d70;color:white;border:0;cursor:pointer;font-weight:650}button.secondary{background:#e7f1ef;color:#14594f}li{padding:10px 0;border-bottom:1px solid #edf1f1}.hidden{display:none}.warn{margin-top:18px;padding:12px;background:#fff4dd;border-radius:8px;color:#6b4c0b}small{display:block}.row{display:flex;gap:8px}@media(max-width:760px){.grid{grid-template-columns:repeat(2,1fr)}main{grid-template-columns:1fr}}
</style></head><body><header class="bar"><div class="brand">VELTRA</div><span class="badge">SANDBOX · NO REAL MONEY</span></header><div class="wrap"><div id="auth" class="card"><h2>Merchant console</h2><p class="muted">Create a sandbox workspace or sign in.</p><div class="row"><input id="merchant" placeholder="Business name (registration)"><input id="email" type="email" placeholder="Email"></div><input id="password" type="password" placeholder="Password (12+ characters)"><div class="row"><button onclick="register()">Create account</button><button class="secondary" onclick="login()">Sign in</button></div><p id="authmsg" class="muted"></p></div><div id="app" class="hidden"><nav><a href="/identity">Identity verification</a> ? <a href="/billing">Billing</a></nav><h1 id="welcome">Overview</h1><p class="muted">Your financial records are calculated from this sandbox database.</p><div class="grid"><div class="card"><span class="muted">Payments</span><div id="count" class="metric">—</div></div><div class="card"><span class="muted">Succeeded</span><div id="succeeded" class="metric">—</div></div><div class="card"><span class="muted">Gross volume</span><div id="volume" class="metric">—</div></div><div class="card"><span class="muted">Refunded</span><div id="refunded" class="metric">—</div></div></div><main><section><h2>Create sandbox payment</h2><label>Amount in centavos<input id="amount" type="number" min="1" value="125000"></label><label>Description<input id="description" value="Demo order"></label><button onclick="createPayment()">Create payment</button><div id="created"></div><p class="muted"><small>Use tok_success, tok_declined, tok_timeout, or tok_requires_action to simulate outcomes.</small></p></section><section><h2>Recent payments</h2><ul id="payments"></ul></section></main><section style="margin-top:16px"><h2>Ask Veltra</h2><p class="muted">Answers use read-only calculations from this merchant's sandbox records.</p><div class="row"><input id="question" placeholder="What is my payment volume?"/><button onclick="askAssistant()">Ask</button></div><p id="answer" aria-live="polite"></p><small id="provenance" class="muted"></small></section><div class="warn">SIMULATED: no real money moves. Do not enter real card or identity information.</div><button class="secondary" style="width:auto;margin-top:14px" onclick="logout()">Sign out</button></div></div><script>
let token=localStorage.getItem('veltra_token');const headers=()=>({'Authorization':'Bearer '+token,'Content-Type':'application/json'});async function api(path,opt={}){let r=await fetch(path,{...opt,headers:{...headers(),...(opt.headers||{})}});let x=await r.json();if(!r.ok)throw Error(x.detail||'Request failed');return x}function showAuth(m=''){document.querySelector('#auth').classList.remove('hidden');document.querySelector('#app').classList.add('hidden');document.querySelector('#authmsg').textContent=m}async function register(){try{let x=await api('/v1/auth/register',{method:'POST',body:JSON.stringify({merchant_name:document.querySelector('#merchant').value,email:document.querySelector('#email').value,password:document.querySelector('#password').value})});token=x.access_token;localStorage.setItem('veltra_token',token);load()}catch(e){showAuth(e.message)}}async function login(){try{let x=await api('/v1/auth/login',{method:'POST',body:JSON.stringify({email:document.querySelector('#email').value,password:document.querySelector('#password').value})});token=x.access_token;localStorage.setItem('veltra_token',token);load()}catch(e){showAuth(e.message)}}async function logout(){try{await api('/v1/auth/logout',{method:'POST'});localStorage.removeItem('veltra_token');token=null;showAuth()}catch(e){showAuth('Sign out failed: '+e.message)}}async function load(){try{let [me,s,p]=await Promise.all([api('/v1/me'),api('/v1/dashboard/summary'),api('/v1/payment_intents')]);document.querySelector('#auth').classList.add('hidden');document.querySelector('#app').classList.remove('hidden');document.querySelector('#welcome').textContent=me.merchant_name+' overview';document.querySelector('#count').textContent=s.payment_count;document.querySelector('#succeeded').textContent=s.succeeded_count;document.querySelector('#volume').textContent=(s.gross_volume/100).toLocaleString('en-PH',{style:'currency',currency:'PHP'});document.querySelector('#refunded').textContent=(s.refunded_amount/100).toLocaleString('en-PH',{style:'currency',currency:'PHP'});let list=document.querySelector('#payments');list.replaceChildren();if(!p.length){let li=document.createElement('li');li.className='muted';li.textContent='No payments yet';list.append(li)}p.forEach(x=>{let li=document.createElement('li'),b=document.createElement('b'),small=document.createElement('small');b.textContent=x.status;li.append(b,document.createTextNode(' ? '+(x.amount/100).toLocaleString('en-PH',{style:'currency',currency:x.currency})));small.className='muted';small.textContent=x.description+' ? '+new Date(x.created_at).toLocaleString();li.append(small);list.append(li)})}catch(e){showAuth(e.message)}}async function askAssistant(){try{let x=await api('/v1/assistant/ask',{method:'POST',body:JSON.stringify({question:document.querySelector('#question').value})});document.querySelector('#answer').textContent=x.answer;document.querySelector('#provenance').textContent='Source: '+x.source+' ? '+x.period}catch(e){document.querySelector('#answer').textContent=e.message}}async function createPayment(){try{let x=await api('/v1/payment_intents',{method:'POST',headers:{'Idempotency-Key':crypto.randomUUID()},body:JSON.stringify({amount:Number(document.querySelector('#amount').value),currency:'PHP',description:document.querySelector('#description').value})});let t=prompt('Sandbox token: tok_success / tok_declined / tok_timeout / tok_requires_action','tok_success');if(t){let y=await api('/v1/payment_intents/'+x.id+'/confirm',{method:'POST',body:JSON.stringify({payment_token:t})});document.querySelector('#created').textContent='Payment '+y.status+' · '+y.id;await load()}}catch(e){document.querySelector('#created').textContent=e.message}}if(token)load();
</script></body></html>'''


from backend.billing_api import router as billing_router
app.include_router(billing_router)

from backend.disputes_api import router as disputes_router
app.include_router(disputes_router)

from backend.risk_api import router as risk_router
app.include_router(risk_router)

from backend.graph_insights_api import router as graph_insights_router
app.include_router(graph_insights_router)

from backend.identity_api import router as identity_router
app.include_router(identity_router)

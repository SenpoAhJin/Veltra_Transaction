"""Durable sandbox webhook delivery scheduling and history indexes."""
from alembic import op
import sqlalchemy as sa

revision = "0003_webhook_delivery_jobs"
down_revision = "0002_payment_links"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "webhook_delivery_jobs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("event_id", sa.String(length=36), sa.ForeignKey("outbox_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("endpoint_id", sa.String(length=36), sa.ForeignKey("webhook_endpoints.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="pending"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(length=240), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("event_id", "endpoint_id", name="uq_webhook_job_event_endpoint"),
    )
    op.create_index("ix_webhook_delivery_jobs_status", "webhook_delivery_jobs", ["status"])
    op.create_index("ix_webhook_delivery_jobs_next_attempt_at", "webhook_delivery_jobs", ["next_attempt_at"])


def downgrade():
    raise RuntimeError("Financial history migrations are forward-only; create a disposable database to reset sandbox data.")

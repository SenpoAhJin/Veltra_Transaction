"""Hosted sandbox payment links."""
from alembic import op
import sqlalchemy as sa

revision = "0002_payment_links"
down_revision = "0001_sandbox_core"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "payment_links",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("merchant_id", sa.String(length=36), sa.ForeignKey("merchants.id"), nullable=False),
        sa.Column("amount", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("description", sa.String(length=240), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("payment_intent_id", sa.String(length=36), sa.ForeignKey("payment_intents.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount > 0", name="ck_payment_link_amount_positive"),
    )
    op.create_index("ix_payment_links_merchant_id", "payment_links", ["merchant_id"])

def downgrade():
    raise RuntimeError("Financial history migrations are forward-only; create a disposable database to reset sandbox data.")

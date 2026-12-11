"""Merchant products, prices, invoices, subscriptions and sandbox clocks."""
from alembic import op
from backend.app import Base

revision = "0005_billing_core"
down_revision = "0004_postgresql_tenant_rls"
branch_labels = None
depends_on = None

BILLING_TABLES = (
    "products", "prices", "subscriptions", "invoices", "invoice_line_items",
    "billing_idempotency", "sandbox_clocks",
)


def upgrade():
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, tables=[Base.metadata.tables[name] for name in BILLING_TABLES])
    if bind.dialect.name == "postgresql":
        for table in BILLING_TABLES:
            op.execute(f"CREATE POLICY {table}_tenant ON {table} FOR ALL USING (merchant_id = NULLIF(current_setting('app.merchant_id', true), '')) WITH CHECK (merchant_id = NULLIF(current_setting('app.merchant_id', true), ''))")
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")


def downgrade():
    raise RuntimeError("Billing history migrations are forward-only; create a disposable database to reset sandbox data.")

"""Merchant dispute records and settlement reconciliation batches."""
from alembic import op
from backend.app import Base

revision = "0006_disputes_settlements"
down_revision = "0005_billing_core"
branch_labels = None
depends_on = None

TABLES = ("disputes", "dispute_evidence", "settlement_batches", "settlement_rows")


def upgrade():
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, tables=[Base.metadata.tables[name] for name in TABLES])
    if bind.dialect.name == "postgresql":
        for table in TABLES:
            op.execute(
                f"CREATE POLICY {table}_tenant ON {table} FOR ALL "
                "USING (merchant_id = NULLIF(current_setting('app.merchant_id', true), '')) "
                "WITH CHECK (merchant_id = NULLIF(current_setting('app.merchant_id', true), ''))"
            )
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
        op.execute("""
            CREATE FUNCTION veltra_reject_history_mutation() RETURNS trigger
            LANGUAGE plpgsql AS $$
            BEGIN
                RAISE EXCEPTION 'dispute evidence and settlement import history are append-only';
            END;
            $$
        """)
        for table in ("dispute_evidence", "settlement_batches", "settlement_rows"):
            op.execute(
                f"CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table} "
                "FOR EACH ROW EXECUTE FUNCTION veltra_reject_history_mutation()"
            )


def downgrade():
    raise RuntimeError("Financial history migrations are forward-only; create a disposable database to reset sandbox data.")

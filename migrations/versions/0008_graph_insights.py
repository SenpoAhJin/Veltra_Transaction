"""Evidence-backed merchant graph and deterministic financial insight snapshots."""
from alembic import op
from backend.app import Base

revision = "0008_graph_insights"
down_revision = "0007_deterministic_risk"
branch_labels = None
depends_on = None

TABLES = ("graph_relationships", "financial_insights")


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
            op.execute(
                f"CREATE TRIGGER {table}_immutable BEFORE UPDATE OR DELETE ON {table} "
                "FOR EACH ROW EXECUTE FUNCTION veltra_reject_history_mutation()"
            )


def downgrade():
    raise RuntimeError("Financial history migrations are forward-only; create a disposable database to reset sandbox data.")

"""Initial sandbox payment, merchant, ledger and outbox schema."""
from alembic import op
from backend.app import Base

revision = "0001_sandbox_core"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    tables = [table for table in Base.metadata.sorted_tables if table.name != "payment_links"]
    Base.metadata.create_all(bind=op.get_bind(), tables=tables)

def downgrade():
    raise RuntimeError("Financial history migrations are forward-only; create a disposable database to reset sandbox data.")

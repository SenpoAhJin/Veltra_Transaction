"""Initial sandbox payment, merchant, ledger and outbox schema."""
from alembic import op
from backend.app import Base

revision = "0001_sandbox_core"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    # The model metadata grows over time; keep this revision's historical table set stable.
    later_tables = {
        "inbox_processing_history", "inbox_worker_heartbeats",
        "merchant_method_configurations", "payment_attempts", "provider_event_inbox", "payment_method_consents",
        "subscription_method_bindings",
        "payment_links", "webhook_delivery_jobs", "products", "prices", "subscriptions",
        "invoices", "invoice_line_items", "billing_idempotency", "sandbox_clocks",
        "disputes", "dispute_evidence", "settlement_batches", "settlement_rows",
        "risk_rules", "risk_assessments", "risk_reviews",
        "graph_relationships", "financial_insights",
        "verification_cases", "verification_history",
        "connected_accounts", "connect_allocations", "connect_compensations", "connect_payouts", "connect_audit",
        "automation_controls", "automation_rules", "automation_executions", "automation_audit",
        "governance_audit",
        "mfa_credentials", "api_credentials", "security_rate_limits",
    }
    tables = [table for table in Base.metadata.sorted_tables if table.name not in later_tables]
    Base.metadata.create_all(bind=op.get_bind(), tables=tables)

def downgrade():
    raise RuntimeError("Financial history migrations are forward-only; create a disposable database to reset sandbox data.")

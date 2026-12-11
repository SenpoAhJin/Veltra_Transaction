"""Enable forced PostgreSQL row-level tenant policies."""
from alembic import op

revision = "0004_postgresql_tenant_rls"
down_revision = "0003_webhook_delivery_jobs"
branch_labels = None
depends_on = None

TENANT = "merchant_id = NULLIF(current_setting('app.merchant_id', true), '')"
TABLES = (
    "merchants", "users", "sessions", "customers", "payment_intents",
    "payment_links", "idempotency_records", "ledger_transactions",
    "ledger_entries", "refunds", "outbox_events", "webhook_endpoints",
    "webhook_deliveries", "webhook_delivery_jobs",
)


def upgrade():
    if op.get_bind().dialect.name != "postgresql":
        return

    op.execute(f"CREATE POLICY merchants_tenant ON merchants FOR ALL USING (id = NULLIF(current_setting('app.merchant_id', true), '')) WITH CHECK (id = NULLIF(current_setting('app.merchant_id', true), ''))")
    op.execute(f"CREATE POLICY users_select_context ON users FOR SELECT USING ({TENANT} OR id IN (SELECT user_id FROM sessions WHERE token_hash = NULLIF(current_setting('app.session_hash', true), '')) OR current_setting('app.auth_lookup', true) = 'on')")
    op.execute(f"CREATE POLICY users_tenant_write ON users FOR ALL USING ({TENANT}) WITH CHECK ({TENANT})")
    op.execute("CREATE POLICY sessions_token_context ON sessions FOR ALL USING (token_hash = NULLIF(current_setting('app.session_hash', true), '')) WITH CHECK (token_hash = NULLIF(current_setting('app.session_hash', true), ''))")

    for table in (
        "customers", "payment_intents", "idempotency_records", "ledger_transactions",
        "ledger_entries", "refunds", "outbox_events", "webhook_endpoints",
    ):
        op.execute(f"CREATE POLICY {table}_tenant ON {table} FOR ALL USING ({TENANT}) WITH CHECK ({TENANT})")

    op.execute(f"CREATE POLICY payment_links_tenant_write ON payment_links FOR ALL USING ({TENANT}) WITH CHECK ({TENANT})")
    op.execute("CREATE POLICY payment_links_public_read ON payment_links FOR SELECT USING (current_setting('app.public_checkout', true) = 'on')")
    op.execute("""
        CREATE POLICY webhook_deliveries_tenant ON webhook_deliveries FOR ALL
        USING (EXISTS (
            SELECT 1 FROM outbox_events e
            WHERE e.id = webhook_deliveries.event_id
              AND e.merchant_id = NULLIF(current_setting('app.merchant_id', true), '')
        ))
        WITH CHECK (EXISTS (
            SELECT 1 FROM outbox_events e
            WHERE e.id = webhook_deliveries.event_id
              AND e.merchant_id = NULLIF(current_setting('app.merchant_id', true), '')
        ))
    """)
    op.execute("""
        CREATE POLICY webhook_jobs_tenant ON webhook_delivery_jobs FOR ALL
        USING (EXISTS (
            SELECT 1 FROM outbox_events e
            JOIN webhook_endpoints w ON w.id = webhook_delivery_jobs.endpoint_id
            WHERE e.id = webhook_delivery_jobs.event_id
              AND e.merchant_id = NULLIF(current_setting('app.merchant_id', true), '')
              AND w.merchant_id = NULLIF(current_setting('app.merchant_id', true), '')
        ))
        WITH CHECK (EXISTS (
            SELECT 1 FROM outbox_events e
            JOIN webhook_endpoints w ON w.id = webhook_delivery_jobs.endpoint_id
            WHERE e.id = webhook_delivery_jobs.event_id
              AND e.merchant_id = NULLIF(current_setting('app.merchant_id', true), '')
              AND w.merchant_id = NULLIF(current_setting('app.merchant_id', true), '')
        ))
    """)

    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")


def downgrade():
    raise RuntimeError("Tenant isolation policies are forward-only; create a disposable database to reset sandbox data.")

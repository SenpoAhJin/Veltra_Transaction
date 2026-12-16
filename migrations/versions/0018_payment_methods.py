"""Add synthetic payment attempts, method configuration, consent and inbound inbox."""
from alembic import op
from backend.app import Base

revision = '0018_payment_methods'
down_revision = '0017_payment_link_management'
branch_labels = None
depends_on = None

TABLES = ('merchant_method_configurations', 'payment_attempts', 'provider_event_inbox', 'payment_method_consents')


def upgrade():
    bind = op.get_bind()
    Base.metadata.create_all(bind, tables=[Base.metadata.tables[name] for name in TABLES])
    if bind.dialect.name == 'postgresql':
        tenant = "merchant_id = NULLIF(current_setting('app.merchant_id', true), '')"
        for name in TABLES:
            op.execute(f'ALTER TABLE {name} ENABLE ROW LEVEL SECURITY')
            op.execute(f'ALTER TABLE {name} FORCE ROW LEVEL SECURITY')
            op.execute(f'CREATE POLICY {name}_tenant ON {name} FOR ALL USING ({tenant}) WITH CHECK ({tenant})')


def downgrade():
    raise RuntimeError('Payment and event history is forward-only')

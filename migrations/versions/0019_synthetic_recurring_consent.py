"""Bind synthetic recurring subscriptions to explicit scoped consent."""
from alembic import op
from backend.app import Base

revision='0019_synthetic_recurring_consent'
down_revision='0018_payment_methods'
branch_labels=None
depends_on=None


def upgrade():
    bind=op.get_bind()
    Base.metadata.tables['subscription_method_bindings'].create(bind,checkfirst=True)
    if bind.dialect.name=='postgresql':
        tenant="merchant_id = NULLIF(current_setting('app.merchant_id', true), '')"
        op.execute('ALTER TABLE subscription_method_bindings ENABLE ROW LEVEL SECURITY')
        op.execute('ALTER TABLE subscription_method_bindings FORCE ROW LEVEL SECURITY')
        op.execute(f'CREATE POLICY subscription_method_bindings_tenant ON subscription_method_bindings FOR ALL USING ({tenant}) WITH CHECK ({tenant})')


def downgrade():
    raise RuntimeError('Consent evidence is forward-only')

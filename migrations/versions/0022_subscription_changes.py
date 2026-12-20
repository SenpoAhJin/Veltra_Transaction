"""Persist next-cycle subscription change history under forced tenant RLS."""
from alembic import op
from backend.subscription_changes import SubscriptionChange

revision = '0022_subscription_changes'
down_revision = '0021_account_challenges'
branch_labels = depends_on = None


def upgrade():
    bind = op.get_bind()
    SubscriptionChange.__table__.create(bind, checkfirst=True)
    if bind.dialect.name == 'postgresql':
        op.execute('ALTER TABLE subscription_changes ENABLE ROW LEVEL SECURITY')
        op.execute('ALTER TABLE subscription_changes FORCE ROW LEVEL SECURITY')
        tenant = "merchant_id = NULLIF(current_setting('app.merchant_id',true),'')"
        op.execute(f'CREATE POLICY subscription_changes_tenant ON subscription_changes FOR ALL USING ({tenant}) WITH CHECK ({tenant})')
        op.execute('REVOKE ALL ON subscription_changes FROM PUBLIC')


def downgrade():
    raise RuntimeError('Preserve financial change history; forward migrations only')

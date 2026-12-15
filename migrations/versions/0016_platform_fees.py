"""Snapshot automatic checkout pricing without altering historical allocations."""
from alembic import op
import sqlalchemy as sa
revision='0016_platform_fees'
down_revision='0015_merchant_onboarding'
branch_labels=None
depends_on=None

def upgrade():
    bind=op.get_bind()
    for table, columns in (('payment_intents', [('fee_policy',sa.String(80)),('fee_bps',sa.Integer())]),
                           ('connect_allocations',[('policy_version',sa.String(80))]),
                           ('payment_links',[('price_id',sa.String(36))])):
        existing={c['name'] for c in sa.inspect(bind).get_columns(table)}
        for name, kind in columns:
            if name not in existing: op.add_column(table,sa.Column(name,kind,nullable=True))

def downgrade():
    raise RuntimeError('Financial history is forward-only')

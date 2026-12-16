"""Add nullable lifecycle and merchant-scoped creation retry fields."""
from alembic import op
import sqlalchemy as sa

revision = '0017_payment_link_management'
down_revision = '0016_platform_fees'
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    columns = {c['name'] for c in inspector.get_columns('payment_links')}
    constraints = {c['name'] for c in inspector.get_unique_constraints('payment_links')}
    with op.batch_alter_table('payment_links') as batch:
        for name, kind in [('expires_at', sa.DateTime(timezone=True)),
                           ('creation_key', sa.String(255)), ('creation_hash', sa.String(64))]:
            if name not in columns:
                batch.add_column(sa.Column(name, kind, nullable=True))
        if 'uq_link_creation_key' not in constraints:
            batch.create_unique_constraint('uq_link_creation_key', ['merchant_id', 'creation_key'])


def downgrade():
    raise RuntimeError('Payment history is forward-only')

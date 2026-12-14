"""Persist optional sandbox orientation with forced merchant isolation."""
from alembic import op
import sqlalchemy as sa

revision = '0015_merchant_onboarding'
down_revision = '0014_security_controls'
branch_labels = None
depends_on = None


def upgrade():
    # The historical initial migration creates current Base metadata on a fresh DB.
    # Existing installations still need the new table at this revision.
    if not sa.inspect(op.get_bind()).has_table('merchant_onboarding'):
        op.create_table('merchant_onboarding',
            sa.Column('merchant_id', sa.String(36), sa.ForeignKey('merchants.id'), primary_key=True),
            sa.Column('step', sa.Integer(), nullable=False),
            sa.Column('completed', sa.Boolean(), nullable=False),
            sa.Column('skipped', sa.Boolean(), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False))
    if op.get_bind().dialect.name == 'postgresql':
        scope = "merchant_id = NULLIF(current_setting('app.merchant_id', true), '')"
        op.execute(f'CREATE POLICY merchant_onboarding_tenant ON merchant_onboarding FOR ALL USING ({scope}) WITH CHECK ({scope})')
        op.execute('ALTER TABLE merchant_onboarding ENABLE ROW LEVEL SECURITY')
        op.execute('ALTER TABLE merchant_onboarding FORCE ROW LEVEL SECURITY')


def downgrade():
    op.drop_table('merchant_onboarding')

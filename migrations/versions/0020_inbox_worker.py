"""Durable inbox leases, retry schedule, history and tenant worker heartbeats."""
from alembic import op
import sqlalchemy as sa

revision = '0020_inbox_worker'
down_revision = '0019_synthetic_recurring_consent'
branch_labels = depends_on = None


def upgrade():
    bind = op.get_bind()
    existing = {c['name'] for c in sa.inspect(bind).get_columns('provider_event_inbox')}
    # Earlier migrations create tables from current metadata on fresh databases.
    columns = [sa.Column('attempt_count', sa.Integer(), nullable=False, server_default='0'),
               sa.Column('replay_count', sa.Integer(), nullable=False, server_default='0'),
               sa.Column('next_attempt_at', sa.DateTime(timezone=True)),
               sa.Column('lease_token', sa.String(36)), sa.Column('lease_until', sa.DateTime(timezone=True)),
               sa.Column('processed_at', sa.DateTime(timezone=True))]
    for column in columns:
        if column.name not in existing: op.add_column('provider_event_inbox', column)
    indexes = {i['name'] for i in sa.inspect(bind).get_indexes('provider_event_inbox')}
    if 'ix_inbox_due' not in indexes:
        op.create_index('ix_inbox_due', 'provider_event_inbox', ['merchant_id', 'status', 'next_attempt_at', 'lease_until'])
    constraints = {c['name'] for c in sa.inspect(bind).get_check_constraints('provider_event_inbox')}
    checks = {'ck_inbox_state': "status IN ('pending','leased','retry_scheduled','processed','unmatched','ignored','rejected','dead_lettered')",
              'ck_inbox_lease': "status != 'leased' OR (lease_token IS NOT NULL AND lease_until IS NOT NULL)"}
    if any(name not in constraints for name in checks):
        with op.batch_alter_table('provider_event_inbox') as batch:
            for name, expression in checks.items():
                if name not in constraints: batch.create_check_constraint(name, expression)
    from backend.inbox_models import InboxProcessingHistory, InboxWorkerHeartbeat
    for model in (InboxProcessingHistory, InboxWorkerHeartbeat):
        model.__table__.create(bind, checkfirst=True)
        if bind.dialect.name == 'postgresql':
            name = model.__tablename__
            op.execute(f'ALTER TABLE {name} ENABLE ROW LEVEL SECURITY')
            op.execute(f'ALTER TABLE {name} FORCE ROW LEVEL SECURITY')
            tenant = "merchant_id = NULLIF(current_setting('app.merchant_id', true), '')"
            op.execute(f'CREATE POLICY {name}_tenant ON {name} FOR ALL USING ({tenant}) WITH CHECK ({tenant})')


def downgrade():
    raise RuntimeError('Inbox history is forward-only')

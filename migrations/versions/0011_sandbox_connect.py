"""Forced tenant isolation and immutable sandbox Connect financial history."""
from alembic import op
from backend.app import Base

revision='0011_sandbox_connect'
down_revision='0010_identity_review_queue'
branch_labels=None
depends_on=None
TABLES=('connected_accounts','connect_allocations','connect_compensations','connect_payouts','connect_audit')


def upgrade():
    bind=op.get_bind()
    for name in TABLES:
        Base.metadata.tables[name].create(bind,checkfirst=True)
        if bind.dialect.name=='postgresql':
            scope="merchant_id = NULLIF(current_setting('app.merchant_id', true), '')"
            op.execute(f'CREATE POLICY {name}_tenant ON {name} FOR ALL USING ({scope}) WITH CHECK ({scope})')
            op.execute(f'ALTER TABLE {name} ENABLE ROW LEVEL SECURITY')
            op.execute(f'ALTER TABLE {name} FORCE ROW LEVEL SECURITY')
            if name!='connected_accounts':op.execute(f'CREATE TRIGGER {name}_immutable BEFORE UPDATE OR DELETE ON {name} FOR EACH ROW EXECUTE FUNCTION veltra_reject_history_mutation()')
        elif name!='connected_accounts':
            for action in ('UPDATE','DELETE'):
                op.execute(f"CREATE TRIGGER {name}_no_{action.lower()} BEFORE {action} ON {name} BEGIN SELECT RAISE(ABORT, 'Immutable Connect history'); END")


def downgrade():
    raise RuntimeError('Financial history is forward-only.')

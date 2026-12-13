"""Tenant-scoped automation with immutable rule versions and audit."""
from alembic import op
from backend.app import Base

revision='0012_governed_automation'
down_revision='0011_sandbox_connect'
branch_labels=None
depends_on=None


def upgrade():
    bind=op.get_bind()
    for name in ('automation_controls','automation_rules','automation_executions','automation_audit'):
        Base.metadata.tables[name].create(bind,checkfirst=True)
        if bind.dialect.name=='postgresql':
            scope="merchant_id = NULLIF(current_setting('app.merchant_id', true), '')"
            op.execute(f'CREATE POLICY {name}_tenant ON {name} FOR ALL USING ({scope}) WITH CHECK ({scope})')
            op.execute(f'ALTER TABLE {name} ENABLE ROW LEVEL SECURITY')
            op.execute(f'ALTER TABLE {name} FORCE ROW LEVEL SECURITY')
            if name in ('automation_rules','automation_audit'):op.execute(f'CREATE TRIGGER {name}_immutable BEFORE UPDATE OR DELETE ON {name} FOR EACH ROW EXECUTE FUNCTION veltra_reject_history_mutation()')
        elif name in ('automation_rules','automation_audit'):
            for action in ('UPDATE','DELETE'):op.execute(f"CREATE TRIGGER {name}_no_{action.lower()} BEFORE {action} ON {name} BEGIN SELECT RAISE(ABORT, 'Immutable automation history'); END")


def downgrade():raise RuntimeError('Automation history is forward-only.')

"""Synthetic verification and immutable review history."""
from alembic import op
from backend.app import Base

revision = '0009_synthetic_identity'
down_revision = '0008_graph_insights'
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    for name in ('verification_cases', 'verification_history'):
        Base.metadata.tables[name].create(bind, checkfirst=True)
        if bind.dialect.name == 'postgresql':
            op.execute(f"CREATE POLICY {name}_tenant ON {name} FOR ALL "
                       "USING (merchant_id = NULLIF(current_setting('app.merchant_id', true), '')) "
                       "WITH CHECK (merchant_id = NULLIF(current_setting('app.merchant_id', true), ''))")
            op.execute(f'ALTER TABLE {name} ENABLE ROW LEVEL SECURITY')
            op.execute(f'ALTER TABLE {name} FORCE ROW LEVEL SECURITY')
    if bind.dialect.name == 'postgresql':
        op.execute('CREATE TRIGGER verification_history_immutable BEFORE UPDATE OR DELETE ON verification_history '
                   'FOR EACH ROW EXECUTE FUNCTION veltra_reject_history_mutation()')
    else:
        for action in ('UPDATE', 'DELETE'):
            op.execute(f"CREATE TRIGGER verification_history_no_{action.lower()} BEFORE {action} "
                       "ON verification_history BEGIN SELECT RAISE(ABORT, 'Immutable verification history'); END")


def downgrade():
    raise RuntimeError('Audit history is forward-only; use a disposable database for testing.')

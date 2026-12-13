"""Purpose-separated administration and immutable privacy audit."""
from alembic import op
from backend.app import Base

revision='0013_governance'
down_revision='0012_governed_automation'
branch_labels=None
depends_on=None


def upgrade():
    bind=op.get_bind();Base.metadata.tables['governance_audit'].create(bind,checkfirst=True)
    if bind.dialect.name=='postgresql':
        scope="merchant_id = NULLIF(current_setting('app.merchant_id', true), '')"
        op.execute(f'CREATE POLICY governance_audit_tenant ON governance_audit FOR ALL USING ({scope}) WITH CHECK ({scope})')
        op.execute('ALTER TABLE governance_audit ENABLE ROW LEVEL SECURITY')
        op.execute('ALTER TABLE governance_audit FORCE ROW LEVEL SECURITY')
        op.execute('CREATE TRIGGER governance_audit_immutable BEFORE UPDATE OR DELETE ON governance_audit FOR EACH ROW EXECUTE FUNCTION veltra_reject_history_mutation()')
        op.execute("""CREATE POLICY merchants_admin_read ON merchants FOR SELECT USING (EXISTS (
            SELECT 1 FROM users u JOIN sessions s ON s.user_id=u.id
            WHERE s.token_hash=NULLIF(current_setting('app.session_hash',true),'')
            AND s.expires_at>CURRENT_TIMESTAMP AND u.role='platform_admin'))""")
    else:
        for action in ('UPDATE','DELETE'):op.execute(f"CREATE TRIGGER governance_audit_no_{action.lower()} BEFORE {action} ON governance_audit BEGIN SELECT RAISE(ABORT, 'Immutable governance history'); END")


def downgrade():raise RuntimeError('Governance audit is forward-only.')

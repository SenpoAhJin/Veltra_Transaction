"""Session-authorized, read-only synthetic identity queue for platform reviewers."""
from alembic import op

revision = '0010_identity_review_queue'
down_revision = '0009_synthetic_identity'
branch_labels = None
depends_on = None


def upgrade():
    if op.get_bind().dialect.name != 'postgresql':
        return
    # Derive the role from the authenticated session, never an app-supplied role flag.
    # Tenant writes retain the original policy and all other tables remain unchanged.
    op.execute("""CREATE POLICY verification_cases_reviewer_read ON verification_cases
        FOR SELECT USING (EXISTS (
            SELECT 1 FROM users u JOIN sessions s ON s.user_id = u.id
            WHERE s.token_hash = NULLIF(current_setting('app.session_hash', true), '')
              AND s.expires_at > CURRENT_TIMESTAMP
              AND u.role = 'platform_reviewer'
              AND u.merchant_id <> verification_cases.merchant_id
        ))""")


def downgrade():
    if op.get_bind().dialect.name == 'postgresql':
        op.execute('DROP POLICY verification_cases_reviewer_read ON verification_cases')

"""Scoped credentials, encrypted MFA, durable rate windows and session ownership."""
from alembic import op
from backend.app import Base

revision='0014_security_controls'
down_revision='0013_governance'
branch_labels=None
depends_on=None


def upgrade():
    bind=op.get_bind()
    for name in ('mfa_credentials','api_credentials','security_rate_limits'):
        Base.metadata.tables[name].create(bind,checkfirst=True)
        if bind.dialect.name=='postgresql':
            scope="key = NULLIF(current_setting('app.rate_key', true), '')" if name=='security_rate_limits' else "merchant_id = NULLIF(current_setting('app.merchant_id', true), '')"
            op.execute(f'CREATE POLICY {name}_context ON {name} FOR ALL USING ({scope}) WITH CHECK ({scope})')
            op.execute(f'ALTER TABLE {name} ENABLE ROW LEVEL SECURITY')
            op.execute(f'ALTER TABLE {name} FORCE ROW LEVEL SECURITY')
    if bind.dialect.name=='postgresql':
        op.execute("CREATE POLICY api_credentials_key_lookup ON api_credentials FOR SELECT USING (token_hash = NULLIF(current_setting('app.api_key_hash',true),''))")
        op.execute("CREATE POLICY sessions_user_context ON sessions FOR ALL USING (user_id = NULLIF(current_setting('app.auth_user_id',true),'')) WITH CHECK (user_id = NULLIF(current_setting('app.auth_user_id',true),''))")


def downgrade():raise RuntimeError('Security audit is forward-only.')

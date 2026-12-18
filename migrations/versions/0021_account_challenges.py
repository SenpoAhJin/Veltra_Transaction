"""Purpose-bound hashed recovery challenges; no plaintext tokens in PostgreSQL."""
from alembic import op
from backend.app import Base

revision = '0021_account_challenges'
down_revision = '0020_inbox_worker'
branch_labels = depends_on = None


def upgrade():
    bind = op.get_bind()
    Base.metadata.tables['account_challenges'].create(bind, checkfirst=True)
    if bind.dialect.name == 'postgresql':
        op.execute('ALTER TABLE account_challenges ENABLE ROW LEVEL SECURITY')
        op.execute('ALTER TABLE account_challenges FORCE ROW LEVEL SECURITY')
        tenant = "merchant_id = NULLIF(current_setting('app.merchant_id',true),'')"
        op.execute(f'CREATE POLICY account_challenges_tenant ON account_challenges FOR ALL USING ({tenant}) WITH CHECK ({tenant})')
        op.execute("CREATE POLICY account_challenges_lookup ON account_challenges FOR SELECT USING (token_hash = NULLIF(current_setting('app.challenge_hash',true),''))")
        op.execute('REVOKE ALL ON account_challenges FROM PUBLIC')


def downgrade():
    raise RuntimeError('Account recovery audit is forward-only')

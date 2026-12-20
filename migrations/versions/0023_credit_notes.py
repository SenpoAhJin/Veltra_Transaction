"""Append-only unpaid invoice adjustments; no historical value rewrites."""
from alembic import op
from backend.credit_notes import CreditNote

revision = '0023_credit_notes'
down_revision = '0022_subscription_changes'
branch_labels = depends_on = None


def upgrade():
    bind = op.get_bind()
    op.execute('CREATE UNIQUE INDEX IF NOT EXISTS uq_credit_invoice_owner ON invoices (merchant_id,id,customer_id)')
    op.execute('CREATE UNIQUE INDEX IF NOT EXISTS uq_credit_actor_owner ON users (merchant_id,id)')
    CreditNote.__table__.create(bind, checkfirst=True)
    if bind.dialect.name == 'postgresql':
        op.execute('ALTER TABLE credit_notes ENABLE ROW LEVEL SECURITY')
        op.execute('ALTER TABLE credit_notes FORCE ROW LEVEL SECURITY')
        tenant = "merchant_id = NULLIF(current_setting('app.merchant_id',true),'')"
        op.execute(f'CREATE POLICY credit_notes_tenant ON credit_notes FOR ALL USING ({tenant}) WITH CHECK ({tenant})')
        op.execute('REVOKE ALL ON credit_notes FROM PUBLIC')
        op.execute("""CREATE FUNCTION credit_note_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'Issued credit notes are immutable'; END $$""")
        op.execute('CREATE TRIGGER credit_note_immutable BEFORE UPDATE OR DELETE ON credit_notes FOR EACH ROW EXECUTE FUNCTION credit_note_immutable()')
        op.execute("""CREATE FUNCTION credit_note_limit() RETURNS trigger LANGUAGE plpgsql AS $$
            DECLARE original bigint; credited bigint; invoice_state text; invoice_currency text;
            BEGIN
              SELECT total,status,currency INTO original,invoice_state,invoice_currency FROM invoices
                WHERE id=NEW.invoice_id AND merchant_id=NEW.merchant_id FOR UPDATE;
              IF original IS NULL OR invoice_state NOT IN ('open','past_due') OR invoice_currency <> NEW.currency THEN
                RAISE EXCEPTION 'Invoice is not eligible for credit'; END IF;
              SELECT COALESCE(sum(amount),0) INTO credited FROM credit_notes
                WHERE invoice_id=NEW.invoice_id AND merchant_id=NEW.merchant_id;
              IF NEW.amount > original-credited THEN RAISE EXCEPTION 'Credit exceeds remaining invoice amount'; END IF;
              RETURN NEW;
            END $$""")
        op.execute('CREATE TRIGGER credit_note_limit BEFORE INSERT ON credit_notes FOR EACH ROW EXECUTE FUNCTION credit_note_limit()')
    else:
        for action in ('UPDATE', 'DELETE'):
            op.execute(f"CREATE TRIGGER credit_note_immutable_{action.lower()} BEFORE {action} ON credit_notes BEGIN SELECT RAISE(ABORT,'Issued credit notes are immutable'); END")
        op.execute("""CREATE TRIGGER credit_note_limit BEFORE INSERT ON credit_notes BEGIN
            SELECT CASE WHEN NOT EXISTS (SELECT 1 FROM invoices WHERE id=NEW.invoice_id
              AND merchant_id=NEW.merchant_id AND currency=NEW.currency AND status IN ('open','past_due')
              AND NEW.amount <= total-COALESCE((SELECT sum(amount) FROM credit_notes
                WHERE invoice_id=NEW.invoice_id AND merchant_id=NEW.merchant_id),0))
              THEN RAISE(ABORT,'Invoice is not eligible or credit exceeds remaining amount') END;
            END""")


def downgrade():
    raise RuntimeError('Credit history is immutable; use reviewed forward migrations')

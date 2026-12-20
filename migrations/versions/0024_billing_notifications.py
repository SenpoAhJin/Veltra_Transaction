"""Synthetic billing delivery projections of existing business events."""
from alembic import op
from backend.billing_notifications import BillingNotification, NotificationAttempt, NotificationPreference

revision = '0024_billing_notifications'
down_revision = '0023_credit_notes'
branch_labels = depends_on = None


def upgrade():
    bind = op.get_bind()
    op.execute('CREATE UNIQUE INDEX IF NOT EXISTS uq_notification_event_owner ON outbox_events (merchant_id,id)')
    op.execute('CREATE UNIQUE INDEX IF NOT EXISTS uq_notification_customer_owner ON customers (merchant_id,id)')
    op.execute('CREATE UNIQUE INDEX IF NOT EXISTS uq_notification_credit_owner ON credit_notes (merchant_id,id,invoice_id,customer_id)')
    for model in (NotificationPreference, BillingNotification, NotificationAttempt):
        model.__table__.create(bind, checkfirst=True)
        name = model.__tablename__
        if bind.dialect.name == 'postgresql':
            op.execute(f'ALTER TABLE {name} ENABLE ROW LEVEL SECURITY')
            op.execute(f'ALTER TABLE {name} FORCE ROW LEVEL SECURITY')
            tenant = "merchant_id = NULLIF(current_setting('app.merchant_id',true),'')"
            op.execute(f'CREATE POLICY {name}_tenant ON {name} FOR ALL USING ({tenant}) WITH CHECK ({tenant})')
            op.execute(f'REVOKE ALL ON {name} FROM PUBLIC')
    if bind.dialect.name == 'postgresql':
        op.execute("""CREATE FUNCTION billing_notification_snapshot_guard() RETURNS trigger LANGUAGE plpgsql AS $$
          BEGIN
            IF ROW(NEW.merchant_id,NEW.customer_id,NEW.source_event_id,NEW.notification_type,
              NEW.object_reference,NEW.invoice_id,NEW.credit_note_id,NEW.template_version,
              NEW.transport,NEW.recipient,NEW.subject,NEW.body,NEW.created_at)
              IS DISTINCT FROM ROW(OLD.merchant_id,OLD.customer_id,OLD.source_event_id,OLD.notification_type,
              OLD.object_reference,OLD.invoice_id,OLD.credit_note_id,OLD.template_version,
              OLD.transport,OLD.recipient,OLD.subject,OLD.body,OLD.created_at)
            THEN RAISE EXCEPTION 'Notification snapshots are immutable'; END IF;
            IF OLD.status='delivered' THEN RAISE EXCEPTION 'Delivered notification is final'; END IF;
            RETURN NEW;
          END $$""")
        op.execute('CREATE TRIGGER billing_notification_snapshot_guard BEFORE UPDATE ON billing_notifications FOR EACH ROW EXECUTE FUNCTION billing_notification_snapshot_guard()')
        op.execute("""CREATE FUNCTION billing_notification_attempt_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
          BEGIN RAISE EXCEPTION 'Notification attempts are immutable'; END $$""")
        op.execute('CREATE TRIGGER billing_notification_attempt_immutable BEFORE UPDATE OR DELETE ON billing_notification_attempts FOR EACH ROW EXECUTE FUNCTION billing_notification_attempt_immutable()')
    else:
        fields = ('merchant_id','customer_id','source_event_id','notification_type','object_reference',
                  'invoice_id','credit_note_id','template_version','transport','recipient','subject','body','created_at')
        changed = ' OR '.join(f'NEW.{field} IS NOT OLD.{field}' for field in fields)
        op.execute(f"CREATE TRIGGER notification_snapshot_guard BEFORE UPDATE ON billing_notifications WHEN OLD.status='delivered' OR {changed} BEGIN SELECT RAISE(ABORT,'Notification snapshots are immutable'); END")
        for action in ('UPDATE', 'DELETE'):
            op.execute(f"CREATE TRIGGER notification_attempt_{action.lower()} BEFORE {action} ON billing_notification_attempts BEGIN SELECT RAISE(ABORT,'Notification attempts are immutable'); END")


def downgrade():
    raise RuntimeError('Delivery history must be preserved; use a reviewed forward migration')

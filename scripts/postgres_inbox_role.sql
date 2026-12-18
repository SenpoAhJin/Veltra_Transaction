-- Run as database owner AFTER migrations and postgres_roles.sql.
-- This group must never inherit veltra_runtime or veltra_worker.
\set ON_ERROR_STOP on
BEGIN;
DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='veltra_inbox') THEN
    CREATE ROLE veltra_inbox NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
  END IF;
END $$;
CREATE TABLE IF NOT EXISTS inbox_worker_assignments (
  login_name name NOT NULL,
  merchant_id varchar(36) NOT NULL REFERENCES merchants(id),
  PRIMARY KEY(login_name, merchant_id)
);
ALTER TABLE inbox_worker_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE inbox_worker_assignments FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS inbox_assignment_self ON inbox_worker_assignments;
CREATE POLICY inbox_assignment_self ON inbox_worker_assignments FOR SELECT TO veltra_inbox
  USING (login_name = current_user);
REVOKE ALL ON inbox_worker_assignments FROM PUBLIC, veltra_runtime, veltra_worker;
-- The administrator policy consults session secrets. Only the API runtime
-- uses it; the inbox retains the original tenant policy plus assignment pinning.
ALTER POLICY merchants_admin_read ON merchants TO veltra_runtime;
ALTER POLICY verification_cases_reviewer_read ON verification_cases TO veltra_runtime;
GRANT USAGE ON SCHEMA public TO veltra_inbox;
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM veltra_inbox;
GRANT SELECT ON inbox_worker_assignments, alembic_version TO veltra_inbox;
GRANT SELECT ON merchants TO veltra_inbox;
GRANT UPDATE (id) ON merchants TO veltra_inbox;
GRANT SELECT, UPDATE ON payment_intents, payment_attempts, provider_event_inbox,
  inbox_worker_heartbeats TO veltra_inbox;
GRANT INSERT ON inbox_worker_heartbeats, inbox_processing_history, ledger_transactions,
  ledger_entries, outbox_events, connected_accounts, connect_allocations TO veltra_inbox;
GRANT SELECT ON inbox_processing_history, ledger_transactions, ledger_entries,
  outbox_events, connected_accounts, connect_allocations TO veltra_inbox;
GRANT SELECT (merchant_id, state, expires_at) ON verification_cases TO veltra_inbox;
-- Existing tenant GUC policies still apply. Restrictive policies additionally pin
-- this login to operator-assigned merchants even if a client changes the GUC.
DO $$ DECLARE t text; tenant_column text; BEGIN
  FOREACH t IN ARRAY ARRAY['merchants','payment_intents','payment_attempts','provider_event_inbox',
    'inbox_worker_heartbeats','inbox_processing_history','ledger_transactions','ledger_entries',
    'outbox_events','connected_accounts','connect_allocations','verification_cases'] LOOP
    tenant_column := CASE WHEN t='merchants' THEN 'id' ELSE 'merchant_id' END;
    EXECUTE format('DROP POLICY IF EXISTS inbox_assigned_scope ON %I', t);
    EXECUTE format('CREATE POLICY inbox_assigned_scope ON %I AS RESTRICTIVE FOR ALL TO veltra_inbox USING
      (EXISTS (SELECT 1 FROM inbox_worker_assignments a WHERE a.login_name=current_user AND a.merchant_id=%I.%I))
      WITH CHECK (EXISTS (SELECT 1 FROM inbox_worker_assignments a WHERE a.login_name=current_user AND a.merchant_id=%I.%I))',
      t,t,tenant_column,t,tenant_column);
  END LOOP;
END $$;
-- Provision a separate LOGIN without any other memberships. Grant veltra_inbox.
-- INSERT INTO inbox_worker_assignments(login_name,merchant_id) VALUES (...,...);
-- Configure INBOX_DATABASE_URL privately. No automatic cross-tenant discovery.

COMMIT;

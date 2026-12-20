-- Run as the database owner/admin after applying Alembic migrations.
-- Bind a separately managed LOGIN role to these NOLOGIN privilege groups.
\set ON_ERROR_STOP on

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'veltra_runtime') THEN
        CREATE ROLE veltra_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'veltra_worker') THEN
        CREATE ROLE veltra_worker NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION BYPASSRLS;
    END IF;
END $$;

GRANT USAGE ON SCHEMA public TO veltra_runtime, veltra_worker;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO veltra_runtime;
-- The worker bypasses RLS, so keep its table grants limited to the delivery queue.
REVOKE SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public FROM veltra_worker;
GRANT SELECT, INSERT, UPDATE ON outbox_events, webhook_endpoints, webhook_deliveries, webhook_delivery_jobs TO veltra_worker;
-- Customer delivery consumes existing events but has no contact-table access.
GRANT SELECT, UPDATE ON billing_notifications TO veltra_worker;
GRANT SELECT, INSERT ON billing_notification_attempts TO veltra_worker;
GRANT SELECT ON billing_notification_preferences TO veltra_worker;
-- Read-only schema compatibility check; no migration authority is granted.
GRANT SELECT ON alembic_version TO veltra_worker;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE ON TABLES TO veltra_runtime;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE SELECT, INSERT, UPDATE ON TABLES FROM veltra_worker;

-- Provision LOGIN identities and passwords outside this script, then grant:
-- GRANT veltra_runtime TO veltra_api_login;
-- GRANT veltra_worker TO veltra_worker_login;
-- Set DATABASE_URL to the application login and WORKER_DATABASE_URL to the worker login.

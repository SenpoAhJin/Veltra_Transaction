# Test results

Latest standard run: 26 passed, 2 PostgreSQL-specific tests skipped when no PG test URLs are set (2026-12-11, local workspace time). The opt-in PostgreSQL 18 run passed both tests using separately restricted API and worker logins. One upstream Starlette/AnyIO deprecation warning was emitted.

Webhook acceptance exercises a controlled HTTP receiver returning 503 then 204, request HMAC/timestamp validation, stable event ID across retries, exponential backoff scheduling, attempt history, dead-lettering after five attempts, expired-lease recovery, tampered localhost URL rejection, and merchant-scoped replay/history APIs.

PostgreSQL-specific tests apply migrations through 0004, exercise a non-superuser/non-BYPASSRLS API login, verify cross-tenant reads and writes, hosted checkout, transaction-local context reset on a reused pooled connection, and the separate restricted worker role. The tests do not establish production backup/restore, horizontal worker concurrency, real processor behavior or production readiness.

# Test results

Latest standard run: 31 passed, 2 PostgreSQL-specific tests skipped when no PG test URLs are set (2026-12-11, local workspace time). The opt-in PostgreSQL 18 run passed both tests using separately restricted API and worker logins. One upstream Starlette/AnyIO deprecation warning was emitted.

Webhook acceptance exercises a controlled HTTP receiver returning 503 then 204, request HMAC/timestamp validation, stable event ID across retries, exponential backoff scheduling, attempt history, dead-lettering after five attempts, expired-lease recovery, tampered localhost URL rejection, and merchant-scoped replay/history APIs.

All five migrations were applied to a fresh PostgreSQL 18 database; PostgreSQL-specific tests then apply migrations through 0005 and exercise a non-superuser/non-BYPASSRLS API login, verify cross-tenant reads and writes for payment and billing records, hosted checkout, transaction-local context reset on a reused pooled connection, and the separate restricted worker role. Billing API coverage verifies merchant-owned catalog data, invoice snapshot/idempotency, decline and success attempts, balanced ledger rows, CSV safety, subscription retry/renewal/cancellation and month-end dates. The tests do not establish production backup/restore, horizontal worker concurrency, real processor behavior or production readiness.

# Test results

Latest verified run: 25 passed, 0 failed on the in-memory SQLite fixture (2026-12-11, local workspace time). One upstream Starlette/AnyIO deprecation warning was emitted.

Webhook acceptance exercises a controlled HTTP receiver returning 503 then 204, request HMAC/timestamp validation, stable event ID across retries, exponential backoff scheduling, attempt history, dead-lettering after five attempts, expired-lease recovery, tampered localhost URL rejection, and merchant-scoped replay/history APIs.

The suite does not establish PostgreSQL RLS, restricted-role behavior, production backup/restore, horizontal worker concurrency, real processor behavior or production readiness. PostgreSQL-specific checks are tracked separately and are not counted as part of this SQLite test run.

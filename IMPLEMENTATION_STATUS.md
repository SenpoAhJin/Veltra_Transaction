# Implementation status

## Current milestone: sandbox payment slice

- Repository started empty; no user files were overwritten.
- Source blueprint has 175 pages. Extracted text from all pages; consolidated commercial chapters and technical requirements are summarized in `SOURCE_TRACEABILITY.md`.
- Implemented: owner registration/login, merchant-scoped customers/payments, deterministic simulator, idempotency records, simulated capture ledger, partial refund ledger, single-use hosted sandbox checkout links, transactional outbox, localhost webhook delivery foundation, database-derived metrics and merchant console.
- Acceptance suite: 8 passed, 0 failed (in-memory SQLite); both Alembic migrations applied from an empty SQLite database and `current` reports head; local server smoke flows succeeded for registration, payment capture, hosted payment-link checkout and database-derived dashboard metrics.
- Verified broad inventory count: 11 / 38 = 28.9%, measured from `REQUIREMENTS_TRACEABILITY.md`. The requested 70% sandbox target remains unmet.
- PostgreSQL support/migration files are present. PostgreSQL execution is blocked because Docker was unavailable and no local PostgreSQL service was found.
- No live processor, raw card handling, identity data, regulatory approval, or production readiness.

## Next work, in priority order

1. Run the suite, fix defects, and verify persisted ledger balance.
2. Test webhook delivery and implement durable retries/replay behavior.
3. Add tenant controls and PostgreSQL RLS when PostgreSQL is available.
4. Add billing/subscriptions, disputes and reconciliation.
5. Add risk rules and review queue, then graph relationships and a read-only assistant.
6. Expand the capability inventory before measuring the broader 70% target.

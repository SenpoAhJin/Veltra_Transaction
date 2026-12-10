# Implementation status

## Current milestone: sandbox payment slice

- Repository started empty; no user files were overwritten.
- Source blueprint has 175 pages. Extracted text from all pages; consolidated commercial chapters and technical requirements are summarized in `SOURCE_TRACEABILITY.md`.
- Implemented: owner registration/login, merchant-scoped customers/payments, deterministic simulator, idempotency records, simulated capture/refund ledger, single-use hosted sandbox checkout links, transactional outbox, localhost webhook configuration, database-derived metrics, read-only financial assistant and merchant console.
- Acceptance suite: 9 passed, 0 failed (in-memory SQLite); both Alembic migrations applied from empty SQLite and PostgreSQL 18 databases; local server smoke flows succeeded for registration, capture, partial refund, hosted payment-link checkout, database-derived dashboard metrics and the read-only financial assistant.
- Verified broad inventory count: 13 / 38 = 34.2%, measured from `REQUIREMENTS_TRACEABILITY.md`. The requested 70% sandbox target remains unmet.
- A disposable local PostgreSQL cluster validated schema and API behavior, then was stopped. Its ignored test data remains in `.pgtest/` because the environment blocked the recursive cleanup command.
- No live processor, raw card handling, identity data, regulatory approval, or production readiness.

## Next work, in priority order

1. Run the suite, fix defects, and verify persisted ledger balance.
2. Test webhook delivery and implement durable retries/replay behavior.
3. Add tenant controls and PostgreSQL RLS when PostgreSQL is available.
4. Add billing/subscriptions, disputes and reconciliation.
5. Add risk rules and review queue, then graph relationships and a read-only assistant.
6. Expand the capability inventory before measuring the broader 70% target.

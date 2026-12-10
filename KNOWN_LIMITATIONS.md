# Known limitations

- Prototype only; no processor, live funds, acquiring, settlement or payout.
- Alembic migrations and one local API flow were verified on a disposable PostgreSQL 18 cluster; the automated suite still uses in-memory SQLite. Production PostgreSQL roles, RLS, backups and operational hardening are unverified.
- PostgreSQL row-level security, DB role separation, MFA, rate limiting, CSRF policy, key rotation and complete audit logging are not implemented.
- Authentication uses bearer sessions; there is no revocation UI, refresh token or email verification.
- Ledger entries are balanced by application code and checked in tests, but append-only enforcement and currency/database constraints need stronger database controls.
- Concurrent idempotency requests and concurrent refunds need serialization/locking and integration tests.
- `processing` outcomes remain unresolved, but there is no provider event reconciliation endpoint.
- Webhook delivery is synchronous and localhost-only. Retry scheduling, replay UI and external HTTPS safeguards are unimplemented.
- No billing, subscriptions, invoices, disputes, settlement ingestion, reconciliation, risk scoring, graph intelligence, assistant, identity verification, Connect, Automate or admin module yet.
- Hosted checkout uses synthetic test tokens only; it does not collect payment credentials, support 3DS, or invoke a processor.
- No synthetic data is seeded automatically; start by registering a local merchant.
- Regulatory details and source research are not independently verified; counsel and partner decisions remain outstanding.
- A disposable PostgreSQL smoke-test data directory remains stopped and ignored at `.pgtest/`; automated cleanup was blocked by the environment's command policy.

# Known limitations

- Prototype only; no processor, live funds, acquiring, settlement or payout.
- PostgreSQL 18 migrations through revision 0005, restricted application-role API flows, tenant read/write isolation for payments and billing data, checkout and pooled-context reset were verified on a disposable local cluster. The standard suite uses in-memory SQLite; PostgreSQL backup/recovery and concurrent worker/financial tests remain unverified.
- PostgreSQL RLS is implemented and tested for the current schema; deployment-specific login provisioning and review remain required. MFA, rate limiting, CSRF policy, webhook secret rotation and complete audit logging are not implemented.
- Authentication uses bearer sessions; there is no revocation UI, refresh token or email verification.
- Ledger entries are balanced by application code and checked in tests, but append-only enforcement and currency/database constraints need stronger database controls.
- Concurrent idempotency requests and concurrent refunds need serialization/locking and integration tests.
- Sandbox `processing` outcomes have an explicit final-outcome resolution route; real provider events and provider reconciliation are not implemented.
- Webhooks run in a separate at-least-once worker, with HMAC signatures, 2/4/8/16-second retry delays, five-attempt dead-lettering, history and authenticated replay. Destinations are HTTP loopback only. There is no endpoint editing/deletion UI, secret rotation API or external HTTPS support. Receivers must deduplicate stable event IDs; exactly-once delivery is not claimed.
- Billing is a deterministic sandbox model: it supports catalog, PHP invoices, test-token payment attempts, monthly/yearly renewals, fixed retry schedule, cancellation and a manually advanced merchant clock. It has no external payment method, proration, tax, credit note, dunning communications, live scheduler or provider billing integration. Disputes, settlement ingestion/reconciliation, risk scoring, graph intelligence, identity verification, Connect, Automate and admin modules remain future work. The assistant is still a narrow read-only payment/refund query surface.
- Hosted checkout uses synthetic test tokens only; it does not collect payment credentials, support 3DS, or invoke a processor.
- Synthetic records are not seeded automatically; use the explicit sandbox seed command or register a local merchant.
- Regulatory details and source research are not independently verified; counsel and partner decisions remain outstanding.
- The ignored `.pgtest/` cluster is retained as local test data. Do not publish or delete it as part of normal development.

# Implementation status

## Current milestone: sandbox payments, billing, disputes, reconciliation and developer CLI

- The repository began empty; no pre-existing user files were overwritten. The 175-page source blueprint is text-extracted and traced in `SOURCE_TRACEABILITY.md`, including page 11 and pages 20 through 29.
- The payment slice includes owner registration/login, merchant-scoped customers and payment intents, deterministic simulated outcomes, request idempotency, capture/refund ledger entries, single-use hosted sandbox checkout, transactional outbox and a separate signed webhook delivery worker with retries, history, replay and dead-letter handling, database-derived metrics, a read-only financial assistant and merchant console.
- Payment recovery now includes `POST /v1/payment_intents/{id}/resolve` for an uncertain sandbox outcome. It accepts only processing intents, scopes access to the merchant, and posts a balanced charge only once. Step-up authentication can finish before any ledger posting. These routes model sandbox behavior; they do not reconcile a real processor.
- The Windows `veltra` CLI supports project discovery/configuration, status/doctor, managed API start/stop/restart, dashboard opening, log viewing/following, migration and marked test commands, module/progress reporting, safe Git status/log/fetch, and guarded SQLite backup/restore/reset plus synthetic seed operations.
- SQLite maintenance commands reject PostgreSQL, external database paths and production mode. Reset/restore require exact confirmation and create validated backups. The seed uses a synthetic merchant/customer and a stable idempotency key; a local run twice returned the same succeeded payment. The password is neither displayed nor saved.
- Billing now includes merchant-scoped products/prices, invoice snapshots and line items, idempotent invoice payment attempts, balanced ledger capture, CSV export, monthly/yearly subscriptions, retry scheduling, cancellation and a per-merchant simulated clock. `/billing` exposes these flows in the sandbox console.
- Disputes now have merchant-scoped cases, refund-adjusted amount limits, required evidence, append-only evidence history and outbox audit events. Settlement imports persist immutable synthetic batches and classify matched, missing, duplicate and mismatched rows against net captured activity; source replay is idempotent.
- Versioned deterministic amount and velocity rules produce reasoned risk scores and pending human reviews; reviewer identity and decision notes are recorded. The graph explorer derives customer-payment edges from source payment rows and stores those evidence references. Financial insight snapshots repeat a trailing net amount as a scenario and record contributing payments/refunds plus an explicitly uncalibrated range.
- Current measured inventory: 27 / 38 original capabilities (71.1%) and 35 / 48 including CLI items (72.9%). Only TESTED rows count in `REQUIREMENTS_TRACEABILITY.md`; the 70% sandbox target is met.
- Verification: 39 tests passed on in-memory SQLite, plus 2 PostgreSQL-specific security tests passed against PostgreSQL 18 using a restricted login role. The suite covers API flows, auth isolation, ledger outcomes, step-up and timeout resolution, real local webhook failure/retry/recovery and CLI log following, guarded database operations and migration reset in disposable SQLite projects. All eight PostgreSQL 18 migrations were applied from an empty verification database and API flows were checked under restricted roles; Migrations through `0008_graph_insights`, restricted-role billing, dispute, settlement, risk, graph and insight isolation, and webhook worker idle path were verified against PostgreSQL 18. RLS pooled-context reset, tenant reads/writes, immutable-history enforcement and restricted role attributes passed the opt-in database tests.
- The ignored `.pgtest/` PostgreSQL cluster is running locally on port 55432 for continued verification; its synthetic test database remains local and untracked. No live processor, raw card handling, real identity data, regulatory approval or production readiness is present.

## CLI installation and GitHub

- The current-user Windows installer places text launchers under the user Python Scripts directory and adds that location to user PATH. The command was installed and invoked outside the repository. A managed local API was health-checked and stopped through the CLI.
- `origin` is configured to the explicitly authorized public repository and the local branch is `main`. GitHub returned HTTP 403 for push, and connected account metadata reports no push permission for `Ajhin-CodeTalker`. No commit was uploaded. Local commits remain available for later push if access changes.

## Remaining work

1. Add PostgreSQL financial concurrency tests and database backup/restore drills.
2. Continue remaining UI, operations and prototype inventory gaps if broader scope is pursued.

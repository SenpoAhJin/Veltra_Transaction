# Implementation status

## Current milestone: sandbox payments and developer CLI

- The repository began empty; no pre-existing user files were overwritten. The 175-page source blueprint is text-extracted and traced in `SOURCE_TRACEABILITY.md`, including page 11 and pages 20 through 29.
- The payment slice includes owner registration/login, merchant-scoped customers and payment intents, deterministic simulated outcomes, request idempotency, capture/refund ledger entries, single-use hosted sandbox checkout, transactional outbox and a separate signed webhook delivery worker with retries, history, replay and dead-letter handling, database-derived metrics, a read-only financial assistant and merchant console.
- Payment recovery now includes `POST /v1/payment_intents/{id}/resolve` for an uncertain sandbox outcome. It accepts only processing intents, scopes access to the merchant, and posts a balanced charge only once. Step-up authentication can finish before any ledger posting. These routes model sandbox behavior; they do not reconcile a real processor.
- The Windows `veltra` CLI supports project discovery/configuration, status/doctor, managed API start/stop/restart, dashboard opening, log viewing/following, migration and marked test commands, module/progress reporting, safe Git status/log/fetch, and guarded SQLite backup/restore/reset plus synthetic seed operations.
- SQLite maintenance commands reject PostgreSQL, external database paths and production mode. Reset/restore require exact confirmation and create validated backups. The seed uses a synthetic merchant/customer and a stable idempotency key; a local run twice returned the same succeeded payment. The password is neither displayed nor saved.
- Current measured inventory: 16 / 38 original capabilities (42.1%) and 24 / 48 including CLI items (50.0%). Only TESTED rows count in `REQUIREMENTS_TRACEABILITY.md`; the 70% target remains unmet.
- Verification: 25 tests passed on in-memory SQLite. The suite covers API flows, auth isolation, ledger outcomes, step-up and timeout resolution, real local webhook failure/retry/recovery and CLI log following, guarded database operations and migration reset in disposable SQLite projects. PostgreSQL 18 migrations and API smoke flows were verified separately; RLS is still unimplemented. The webhook migration through `0003_webhook_delivery_jobs` and an idle worker run were also verified against PostgreSQL 18.
- The ignored `.pgtest/` PostgreSQL cluster and its synthetic test data are retained locally. No live processor, raw card handling, real identity data, regulatory approval or production readiness is present.

## CLI installation and GitHub

- The current-user Windows installer places text launchers under the user Python Scripts directory and adds that location to user PATH. The command was installed and invoked outside the repository. A managed local API was health-checked and stopped through the CLI.
- `origin` is configured to the explicitly authorized public repository and the local branch is `main`. GitHub returned HTTP 403 for push, and connected account metadata reports no push permission for `Ajhin-CodeTalker`. No commit was uploaded. Local commits remain available for later push if access changes.

## Remaining work

1. Add PostgreSQL row-level security and restricted-role tenant tests.
2. Build billing/subscriptions, disputes and settlement reconciliation.
3. Add versioned risk rules and review workflows, then graph storage and evidence-backed exploration.
4. Expand the broader prototype inventory and close the remaining gaps before claiming the 70% target.

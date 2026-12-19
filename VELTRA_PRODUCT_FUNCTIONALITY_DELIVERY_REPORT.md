# Product functionality delivery — December 19, 2026

Live payment processing remains disabled. This is a bounded engineering delivery, not commercial release approval.

## Verified change

ENG-037 fixes an existing financial workflow: an overdue subscription scheduled to end could collect payment after its cancellation boundary. The clock processor now checks scheduled cancellation before automatic overdue retries. Cancellation uses the existing period-end timestamp, clears the subscription retry schedule, emits the existing cancellation event, and preserves the unpaid invoice and its attempt history. Subsequent clock advancement does not capture or post ledger entries. Explicit payment of an existing invoice remains an independent existing operation; cancellation does not forgive debt or create a refund.

Billing uses “Ends” for scheduled cancellation and “Canceled” with the actual cancellation date for completed cancellation. Existing authentication, authorization, tenant scope, merchant/subscription locks and transactional outbox are retained. Routes affected: existing `POST /v1/billing/clock/advance`; UI `/billing`. No routes, tables or migrations added. Migration head: `0021_account_challenges`.

Implementation: `backend/billing.py`, `backend/ui/operations.js`. Regressions: `tests/test_billing.py`, `tests/test_subscription_cancellation_postgres.py`, `tests/test_subscription_cancellation_browser.py`.

## Execution evidence

- Starting workspace HEAD: `70681baca2fd26918834f90dedadcee152d67773`; fetched remote main: `9bdb7bb35444df06503cc8eca180f2a6dd538005`.
- Existing five billing tests passed before changes. New regression failed against the old implementation: expected canceled, observed active after a successful overdue retry beyond period end.
- Corrected focused run: **34 passed, 0 failed**, one Starlette/AnyIO deprecation warning. Command: `.venv312/Scripts/python.exe -m pytest -q tests/test_subscription_cancellation_postgres.py tests/test_postgres_rls.py tests/test_merchant_acceptance_postgres.py tests/test_payment_methods_postgres.py tests/test_billing.py tests/test_subscription_cancellation_browser.py`.
- Fresh disposable PostgreSQL 18 cluster, loopback port 55449; all migrations applied. Restricted API and worker logins use SCRAM; no existing user database was reset. Tests exercise RLS, six synthetic methods, inbox privilege/password checks, exactly-once concurrent invoice payment and balanced ledger entries, plus renewal/cancellation races.
- Actual Chromium 390 x 844 journey creates persisted synthetic overdue billing records, schedules cancellation through the UI, changes retry scenario, advances the clock and observes cancellation without collection or overflow. Screenshot: ignored `.artifacts/subscription-cancellation/billing-390.png` in the original workspace after the final run.
- Initial focused integration run: 7 failed, 27 passed. Six failures were caused by disposable-cluster trust authentication allowing stale passwords; corrected to SCRAM. One browser selector assumed sentence case instead of the rendered title case; corrected case-insensitively. No assertions were removed.
- Isolated clone source validation passed: 152 Python modules, 16 JavaScript files, whitespace and historical credential patterns. The original workspace history scan remains flagged by pre-existing local audit content.
- Initial broad run without PostgreSQL configuration: **477 passed, 88 skipped**, one warning, 539.83 seconds. It started before the fix and is not final acceptance. Latest UI-label follow-up: **7 passed**, one warning (billing plus actual mobile browser).
- Full PostgreSQL-enabled regression and PR CI are pending; do not infer full acceptance from the focused total. Overlapping results must not be added.

## Governance and delivery

ENG-038: inspected `Downloads/Veltra_GitHub_Governance_Pack/README.md` and `apply_pack.py`, then dry-ran: 11 missing files, zero conflicts. Applied those 11 files; `.github/workflows/ci.yml` is unchanged. Governance commit `11585ca`; billing commit `d6cae71`.

Verified CLI GitHub permissions: push/admin true; main branch protection returns “Branch not protected”; repository rulesets are empty. No settings were changed. This supersedes historical pack statements about read-only connected access; identities/transports can differ.

Delivery branch `fix/subscription-cancellation-delivery` starts at fetched origin/main in `.artifacts/subscription-delivery`. Local main and the investigation branch retain audit commits `81b154a` and `70681ba`; neither was rewritten or pushed. The audit history scanner flagged credential-like content, so these unreviewed commits are excluded from delivery. All five original untracked user items remain untouched.

Issue: https://github.com/SenpoAhJin/Veltra_Transaction/issues/1. PR: https://github.com/SenpoAhJin/Veltra_Transaction/pull/2. Initial CI run: https://github.com/SenpoAhJin/Veltra_Transaction/actions/runs/50471074259. Human review pending; no merge or deployment performed.

## Audit reconciliation and remaining work

The preserved master audit's December 19, 2024 header conflicts with its discovery evidence dated December 19, 2026. Its `9bdb7bb` “current HEAD” describes the remote baseline, not the local audit commit. Its 565-pass statement is historical evidence, not this session's result. Do not treat every endpoint, requirement description, privacy or worker claim in that unreviewed audit as current truth. Source routes include `/v1`; `backend/account_recovery.py`, `backend/privacy_exports.py`, `backend/inbox_worker.py` and deployment runbooks supersede older blanket unavailability descriptions. This note preserves the original record instead of silently rewriting it.

Concrete source correction: the audit's `/account-recovery/verify` example is not the implemented password-reset route. Current requests are `POST /v1/auth/password-recovery` and `POST /v1/auth/password-reset`; email verification uses `POST /v1/auth/email-verification` and `POST /v1/auth/verify-email`. Paginated exports use `POST /v1/privacy/exports` and `GET /v1/privacy/exports/{export_id}/{table}`. The credential scanner match was narrowed to an example password field on audit line 4348; no real credential exposure is asserted. The scanner was not weakened or bypassed.

Fixed requirement inventories remain 35/38 original and 45/48 expanded; VLT-033, VLT-035 and VLT-038 remain PARTIAL. Full audit claim-by-claim reconciliation, next-cycle plan changes, credit-note contracts and bounded cursor navigation remain open. Next feasible product task: design and implement explicit next-cycle subscription changes with persisted history and concurrency acceptance. No proration rule is approved here. Independent review, actual provider access, production custody/operations and commercial release remain separate gates.


## Final verification checkpoint

This section supersedes earlier pending status paragraphs; results overlap and must not be added.

- Local full PostgreSQL-enabled run: **567 passed, 1 failed, 0 skipped**, one dependency warning, 677.48 seconds. Failure: `tests/test_service_runtime.py::test_duplicate_process_lock_is_released_after_abrupt_exit`. This run started before the invoice-label-only follow-up; that follow-up separately passed seven billing/browser tests. Do not call this a passing final full local run.
- The runtime failure reproduced in isolation (9 passed, 1 failed). A diagnostic demonstrated that Windows virtual-environment launcher and lock-owner PIDs can differ. ENG-039 makes the crash test launch the base interpreter on Windows and assert the lock-owner PID equals the process being killed. All 10 runtime tests then passed; the failing case passed again separately. No production lock implementation or financial code was changed for this correction.
- Extended the existing Windows CI job's test command to include `tests/test_service_runtime.py`, preserving both jobs, PostgreSQL tests and existing triggers. The exact expanded Windows command passed locally: **33 passed**, one warning, 13.96 seconds. Governance installation itself did not overwrite CI; this later intentional extension is the only workflow change.
- GitHub CI on billing commit `d6cae712cfbf917b6e7835b37d8256574a2262cb` succeeded: run [50471074259](https://github.com/SenpoAhJin/Veltra_Transaction/actions/runs/50471074259), **568 passed**, one warning, PostgreSQL/Linux full suite; **23 passed**, one warning, Windows CLI; private deployment/worker crash smoke also passed. This is disposable CI smoke, not deployment to real users.
- Exact-head CI for subsequent UI/runtime-test changes remains pending. No final full local rerun after the runtime fixture correction is claimed. The final PR checks and human review remain required before merge. No main merge, release tag or real-user deployment occurred.
- Source checks passed in a clean, single-branch clone of the delivered history; the original local audit history remains preserved and still triggers its historical credential-pattern finding.
- Database tables/migrations added: none. Existing subscription/invoice/payment/outbox/ledger tables were exercised. Financial evidence includes no post-boundary automatic capture, retained unpaid history, balanced existing charges, idempotent invoice payments and concurrent renewal/cancellation cases. Restricted PostgreSQL RLS and six-method checks passed in the focused run.
- Outstanding product work: next-cycle subscription changes, credit-note/adjustment contracts, cursor navigation, broader reporting and the separate external/commercial gates. No claim of product-wide completion is made. Live processing remains disabled.

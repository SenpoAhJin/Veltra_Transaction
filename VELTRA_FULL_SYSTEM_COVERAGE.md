## December 20, 2026 ? ENG-042 verified implementation and delivery

[PR #6](https://github.com/SenpoAhJin/Veltra_Transaction/pull/6) is open, stacked
on PR #5 (which remains stacked on #4/#2). Implemented synthetic-only billing
notifications through the existing transactional outbox and outbound worker,
with immutable event-time snapshots, a local database mailbox, fenced recovery,
attempts, bounded retry/dead-letter, audited owner/finance replay/preferences,
and merchant Billing history/preview. External email, SMS, push and live payment
processing remain disabled. No real provider integration or customer portal is
implied. [Contract and rollback](docs/BILLING_NOTIFICATIONS.md).

Corrected implementation head `36e1fc114781ebcaeea0925ef7897d232f878674` passed
[CI run 50586646438](https://github.com/SenpoAhJin/Veltra_Transaction/actions/runs/50586646438):
**647 PostgreSQL/Linux tests passed** (530.05 seconds), **33 Windows CLI/runtime
tests passed** (21.02 seconds), each with the existing dependency warning.
Source checks, fresh migrations and private disposable deployment/worker crash
smoke passed. This is CI smoke, not deployment to real users. Subsequent
report-only HEAD verification is recorded by the checks on PR #6 and the final
original-workspace checkpoint. Independent human review remains required.

Local full restricted PostgreSQL run: **646 passed, 1 failed, 0 errors,
0 skipped**, one dependency warning, 990.55 seconds (JUnit 990.536).
Collection SHA `fbd1acf2352d30aa065a5e07b2ad696fd0398587`; production source
was unchanged during the run. The sole failure was the existing credit-note
browser selector matching newly added notification cards. Initial CI run
50586192500 likewise reported 646 passed/1 failed. It reproduced in isolation.
The correction scopes invoice-count and paid-state assertions to Recent Invoices;
all financial assertions are retained. Corrected credit-note/mobile/desktop
journeys separately passed **3 tests**; the 647-test CI verifies the final test
tree. No passing final full LOCAL rerun is claimed. Overlapping totals are not
summed. Earlier focused evidence: 21 API/browser/migration checks; 7 notification
PostgreSQL checks; 42 broader checks before final ownership/test additions.

Coverage includes all bounded event templates, exact PHP/net-credit amounts,
source identity, customer association, transaction rollback, idempotent source
consumption, preference suppression, tenant/role/cursor denial, concurrency,
retry/dead-letter/replay and real worker process death after claim, before
publication commit and after commit. The full suite retains six-method,
ledger, refund, worker, recovery, privacy and billing regressions. Actual Chromium
390?844 and 1440?900 passed. [Reviewed mobile preview](docs/evidence/notification-390.png)
shows synthetic-only content and attempts without horizontal overflow.

Migration `0024_billing_notifications`: three tables (preferences, local message/
delivery projections, attempts), compound ownership FKs, unique logical identity,
immutability guards and forced RLS. 178 routes/59 tables, generated without rows.
No second business outbox or duplicate financial event. Full credit yields two
delivery types from one credit event; there is no fabricated renewal event.
No copied customer email, name, credit reason, secret or raw payload. Outbound
gets limited delivery grants; inbox grants and webhook recipients/ack remain
unchanged. Fresh SQLite/PostgreSQL and populated 0023 upgrade passed, preserving
synthetic invoices/credits. SCRAM loopback PostgreSQL 18 port 51039 was stopped;
no existing database or key store was reset.

Original main remains `9bdb7bb35444df06503cc8eca180f2a6dd538005`; original local
audit commits, six untracked items and all existing worktrees are preserved.
Source/history checks passed in a clean single-branch delivery clone: 170 Python
modules, 16 JavaScript files, whitespace and credential patterns. No scanner rule
was weakened; the original audit-history pattern finding remains separate.
No PR merge, tag, auto-merge, independent approval or real-user deployment.

ENG-024 remains PARTIAL. Fixed inventories remain 35/38 and 45/48; VLT-033,
VLT-035 and VLT-038 remain PARTIAL. Paid-credit accounting, line/tax rules,
proration, wider cursors/reports, approved communication/payment provider access,
security/operations and commercial gates remain open. Next feasible milestone:
bounded invoice financial reporting with gross/credited/captured/outstanding
reconciliation, keeping refunds and cash-flow accounting explicit and separate.

## December 20, 2026 ? ENG-042 synthetic billing notifications

Implemented existing-outbox invoice/credit/subscription-cancellation consumption,
transactional immutable snapshots, a local database mailbox, attempts, fenced
leases, retries/dead-letter, audited owner/finance replay/preferences and Billing
history/preview. No external email/SMS/push transport; no live processing.
Migration `0024_billing_notifications`: three delivery/preference/history tables,
forced RLS, compound ownership and limited outbound grants; inbox grants unchanged.
178 routes, 59 tables; inventory generated without reading rows.
Contract: [docs/BILLING_NOTIFICATIONS.md](docs/BILLING_NOTIFICATIONS.md).

Latest focused API/browser/migration checks: **21 passed**, one dependency warning.
Latest restricted PostgreSQL notification checks: **7 passed**, one warning,
including concurrency, retries, RLS and three real process-crash windows. Earlier
broader focused run: **42 passed**, one warning, before the final ownership/test
additions. Results overlap and must not be added. Fresh bootstrap and populated
0023 upgrade preserved synthetic invoice and credit history. Chromium 390?844
and 1440?900 passed; mobile preview visually reviewed without horizontal overflow.
Initial two fixture collisions were corrected with separate/reused customer data;
no assertions were removed. Disposable PostgreSQL uses SCRAM and loopback 51039.

Full restricted PostgreSQL regression and exact-head CI are pending at this
implementation checkpoint. Branch `feature/billing-notifications` starts at
PR #5 head `ebc547920d6e64f1d61636df3877ad1f9705bd67`; the new PR must stack on it.
PRs #2/#4/#5 remain open. Main is `9bdb7bb35444df06503cc8eca180f2a6dd538005`.
No merge, tag, deployment, independent approval or commercial readiness is claimed.
Original databases, key stores, six untracked items and local audit history remain
preserved. Delivered history will be scanned separately without weakening rules.

Fixed inventories remain 35/38 and 45/48; ENG-024 and VLT-033/035/038 stay PARTIAL.
Paid-credit accounting, tax/line rules, proration, broader reporting, external
communication/provider integration and production gates remain open. Next feasible
milestone: bounded financial invoice reporting with credit/capture reconciliation.

## ENG-041 local full verification and delivery checkpoint

This checkpoint supersedes the earlier pending local result. Full restricted
PostgreSQL-enabled regression: **616 passed, 0 failed, 0 errors, 0 skipped**,
one existing dependency warning, 890.58 seconds; JUnit
`.artifacts/full-regression.xml`. Production source was unchanged during this
run. It collected tests before later acceptance additions and the browser's
explicit payment-completion wait. Latest additional coverage: **35 passed**
API/billing/migration/reopen checks, **10 passed** credit-specific restricted
PostgreSQL checks, **30 passed** API/browser checks and the corrected actual
mobile journey passed again separately. These results overlap; do not add them.
The final committed test tree still requires exact-head GitHub CI.

[PR #5](https://github.com/SenpoAhJin/Veltra_Transaction/pull/5) is open and stacked
on PR #4. Implementation commit `e11cace`; acceptance follow-up `c98ca20`.
Delivered-history checks passed on `c98ca209a17a60baa062cdb63807a1b176ec7ccb`:
163 Python modules, 16 JavaScript files, whitespace and credential patterns in a
clean single-branch clone. [Reviewed mobile screenshot](docs/evidence/credit-note-390.png).
The screenshot artifact was refined to a 390×844 view of the invoice balance.
The browser test now waits for the payment response and refreshed paid state
before reopening details; no financial assertion was removed.

GitHub connector PR creation was denied by its integration permissions; the
authenticated CLI successfully opened the authorized PR. Exact-head CI on
`c98ca209a17a60baa062cdb63807a1b176ec7ccb` succeeded in
[run 50582936177](https://github.com/SenpoAhJin/Veltra_Transaction/actions/runs/50582936177):
**623 passed** PostgreSQL/Linux (382.93 seconds), **33 passed** Windows CLI/runtime
(24.44 seconds), each with one existing dependency warning. Source checks,
migrations and private disposable deployment/worker crash smoke passed. This
verifies the later acceptance additions and mobile wait correction. Results
overlap the 616-test local run and must not be added. This later evidence-only
commit still requires its own exact-head check. Qualified independent financial/security review remains
pending. No main merge, tag, real-user deployment or live activation occurred.

Migration head `0023_credit_notes`; 173 routes, 56 tables. ENG-041's implemented
unpaid slice is tested locally; ENG-024 remains PARTIAL. Paid-credit accounting,
notifications, cursors, reporting and commercial/provider gates remain open.
Fixed inventories stay 35/38 and 45/48. Live processing remains disabled.

## December 20, 2026 — ENG-041 unpaid invoice credit notes

Implemented invoice-level partial/full unpaid credits through Billing, API,
authorization, append-only persistence and transactional outbox. Original totals,
items, subscription periods and payment evidence are retained. Payment uses the
remaining payable amount; full credit becomes `credited`, never cash-paid.
Credit issuance posts no cash ledger movement and creates no refund. Paid-invoice
credits remain unavailable pending an approved accounting contract. Existing
refunds, method capabilities, fees and connected-account compensation remain
separate. See [the accounting/API/rollback contract](docs/CREDIT_NOTES.md).

Migration: `0023_credit_notes`; four new routes, one history table, forced RLS,
compound ownership FKs, cumulative limits and immutable issuance guards. The
code-derived inventory contains 173 routes and 56 tables and reads no rows.
Branch `feature/billing-credit-notes` starts at verified PR #4 head
`ba381432c591d1492f8d5914d9f7915a216a24ec`; it must target
`feature/subscription-next-cycle` while that dependency remains open. PR #2 and
PR #4 remain unmerged; their exact-head CI runs 50472334910 and 50579796386 were
verified successful. Main remains `9bdb7bb35444df06503cc8eca180f2a6dd538005`.

Executed focused API/browser/migration checks: 26 passed, one dependency warning.
Restricted PostgreSQL/API/migration/method/RLS checks: 44 passed, one warning;
populated 0022→0023 upgrade preserved the synthetic merchant. Additional
saved-method evidence verifies reduced capture, existing fee allocation and
refund compensation. Actual 390×844 Chromium creates an invoice, issues a partial
credit, reloads history, rejects overcredit and captures the reduced balance.
Screenshot: `.artifacts/credit-notes/credit-note-390.png` in the feature worktree.
Results overlap and must not be added. Full local regression and exact-head CI
are pending at this checkpoint; no final acceptance is claimed yet.

Initial corrections: the existing migration assertion still expected 0022;
injected outbox failure was wrapped in Starlette's ExceptionGroup; PostgreSQL
replay timestamps needed canonical UTC; restricted DELETE was correctly denied
before reaching the immutable trigger. A saved-method test initially expected
only charge entries instead of the existing six charge/fee/seller entries; it now
checks all amounts, balance and compensation. No assertions were discarded.

The isolated disposable PostgreSQL clusters use SCRAM, loopback and restricted
API/worker roles. No existing database/key store was reset. Six original
untracked user items and local-only audit commits remain preserved. Delivered
history checks must use a clean single-branch clone; the original audit-history
pattern warning is neither erased nor bypassed.

ENG-024 remains PARTIAL. Fixed inventories remain 35/38 and 45/48. Paid-credit
contracts, line/tax adjustments, proration, notifications, bounded cursors,
reporting, authorized provider integration and production/commercial gates remain
open. Qualified independent financial/security review is requested. No review,
merge, tag, deployment or provider activation is asserted. Live processing remains
disabled. Next feasible task: synthetic invoice/credit notification delivery
through the existing outbox, without selecting a production email provider.

## December 20, 2026 — next-cycle billing delivery (ENG-040)

[Next-cycle delivery PR #4](https://github.com/SenpoAhJin/Veltra_Transaction/pull/4) depends on open PR #2; both require independent human review.

Implemented deferred subscription plan/price changes, effective-date history,
renewal preview and merchant scheduling/cancellation UI. Current migration head:
`0022_subscription_changes`. Contract and rollback boundary:
[docs/SUBSCRIPTION_CHANGES.md](docs/SUBSCRIPTION_CHANGES.md).
Existing invoices and ledger history are preserved; no proration, refunds or live
payments are introduced. A declined explicit payment no longer reactivates an
already canceled subscription. Fixed inventories remain 35/38 and 45/48;
VLT-033, VLT-035 and VLT-038 remain PARTIAL.

Local full PostgreSQL-enabled feature-tree regression: **580 passed, 1 failed, 0 errors, 0 skipped, one Starlette/AnyIO deprecation warning; 643.94 seconds**.
This run began before a scheduling-conflict UI follow-up and two additional tests;
the latest focused API/browser/migration/runtime run passed **23 tests**. The broad
failure is the readiness fixture's hard-coded 0021 head, corrected to the actual
Alembic head while retaining stale-schema rejection. No final-tree
full local rerun is claimed. Earlier overlapping checks:
**15 passed** API/Chromium/migration and **16 passed** PostgreSQL/RLS/method checks.
Do not add these overlapping totals. Implementation commit: `7ecba282163c90b725aed045bcb39b98766ef7c0`.
Exact final PR-head CI and human review remain required; no main merge or deployment.
PR #2 exact head `f5bba2b694161ebfb621a045023689738297d5ab` CI succeeded in
[run 50472334910](https://github.com/SenpoAhJin/Veltra_Transaction/actions/runs/50472334910);
its review list was empty. This feature depends on that open cancellation delivery.
Live processing remains disabled.

# Veltra full system coverage

As of December 18, 2026, Philippine Time. This is a separate engineering map; it does not replace the fixed inventories: **35/38 original and 45/48 expanded**. VLT-033, VLT-035 and VLT-038 remain open. No aggregate percentage is inferred from the new rows.

Every row has purpose, implementation, missing behavior, dependencies, risk, effort, acceptance, evidence, status, commit and external approval fields in [the machine-readable matrix](VELTRA_FULL_SYSTEM_COVERAGE.json). Effort S/M/L is relative planning scope, not a delivery estimate. TESTED means the stated implemented slice has executed evidence; its explicitly listed broader gaps remain open. NOT_STARTED rows may include existing behavior while identifying additional unimplemented acceptance coverage. No scope has been deferred by approval.

[Code-derived inventory](ENGINEERING_INVENTORY.json) lists all current registered routes and ORM tables with columns/foreign keys, active backend modules, worker entrypoints, migrations and CI workflows. It reads no database records or credentials. Table-level classification is preliminary; column sensitivity and accountable data owners require review.

| ID | Subsystem | Status | Evidence | Commit | Next action |
|---|---|---|---|---|---|
| ENG-001 | Runtime | TESTED | tests/test_service_runtime.py; tests/test_service_postgres.py | 0b4dcbf | OS reboot evidence |
| ENG-002 | Deployment | TESTED | compose.staging.yml; scripts/deployment_smoke.py; Actions run 50035478137 | ed5a215; 999e2ad | Host reboot, retained rollout/rollback drill and multi-host operations |
| ENG-003 | Health | TESTED | tests/test_service_runtime.py | 0b4dcbf | Fleet/multi-host readiness and external probes |
| ENG-004 | Inbox identity | TESTED | scripts/postgres_inbox_role.sql; tests/test_merchant_acceptance_postgres.py | merchant acceptance delivery | Deployment activation, independent privilege assessment and ongoing grant drift review |
| ENG-005 | Provider contracts | TESTED | tests/test_provider_contracts.py | 251cf18 | Provider-version wire format integration |
| ENG-006 | Provider test access | BLOCKED_EXTERNAL | PROVIDER_TEST_READINESS.md | 251cf18 | Authorized account, secrets and provider-specific test implementation |
| ENG-007 | Financial correctness | TESTED | tests/test_merchant_acceptance_postgres.py; tests/test_inbox_worker_postgres.py; tests/test_payment_methods_postgres.py | merchant acceptance delivery | Broader deterministic interleavings and simultaneous mixed financial stress beyond exercised cases |
| ENG-008 | Recovery | TESTED | scripts/postgres_recovery_drill.py; VELTRA_SECURITY_AND_RECOVERY_DELIVERY_REPORT.md | security and recovery delivery | Off-site durability, independent custody and approved recovery objectives |
| ENG-009 | Local key custody | TESTED | veltra/key_custody.py; scripts/rotate_local_custody.py; tests/test_security_recovery.py | security and recovery delivery | Production KMS, existing-directory Windows ACL review, independent custody and deployment review |
| ENG-010 | Off-site backup | BLOCKED_EXTERNAL | scripts/postgres_recovery_drill.py; veltra/backup_artifacts.py | ed5a215 | Approved off-site storage adapter activation and durable independent key recovery |
| ENG-011 | Data inventory | IMPLEMENTED_UNVERIFIED | ENGINEERING_INVENTORY.json; tests/test_privacy_engineering.py | 4e5476d | Column-level sensitivity and confirmed accountable owners/legal roles |
| ENG-012 | Privacy requests | TESTED | tests/test_privacy_engineering.py | 4e5476d | Real subject authority verification, complete statutory export and case deadlines |
| ENG-013 | Privacy holds | TESTED | tests/test_privacy_engineering.py | 4e5476d | Dedicated PostgreSQL concurrency/hold negative tests and broader hold categories |
| ENG-014 | Retention | TESTED | tests/test_privacy_engineering.py | 4e5476d | Approved nonfinancial cleanup and complete retention categories |
| ENG-015 | Merchant export | TESTED | backend/privacy_exports.py; tests/test_recovery_postgres.py | security and recovery delivery | Snapshot-consistent large exports, full UI states and independent policy review |
| ENG-016 | Session transport | IMPLEMENTED_UNVERIFIED | tests/test_security_recovery.py; SECURITY.md | security and recovery delivery | Complete approved HttpOnly cookie/CSRF migration and full client acceptance; JavaScript token exposure remains |
| ENG-017 | Security assessment | NOT_STARTED | tests/test_security_settings.py; tests/test_postgres_rls.py | 6471681 | Expanded attack matrix and independent assessment |
| ENG-018 | Account recovery | TESTED | backend/account_recovery.py; tests/test_security_recovery.py; tests/test_recovery_postgres.py; tests/test_recovery_browser.py | security and recovery delivery | Address-change flow, approved production recovery policy/provider, broader edge-abuse and complete state acceptance |
| ENG-019 | UI routes | IMPLEMENTED_UNVERIFIED | tests/test_merchant_acceptance_browser.py; tests/test_operations_browser.py | merchant acceptance delivery | Exhaustive route-by-role-by-state matrix and independent visual acceptance remain open |
| ENG-020 | Accessibility | IMPLEMENTED_UNVERIFIED | tests/test_recovery_browser.py; VELTRA_SECURITY_AND_RECOVERY_DELIVERY_REPORT.md | security and recovery delivery | All populated states, focus/contrast/touch matrix, qualified screen-reader and independent review |
| ENG-021 | Localization | IMPLEMENTED_UNVERIFIED | backend/ui/presentation.js; tests/test_recovery_browser.py | security and recovery delivery | Complete contextual localization and independent native-language acceptance |
| ENG-022 | Intelligence | NOT_STARTED | tests/test_intelligence.py; INTELLIGENT_WORKSPACE.md | 6471681 | Remaining billing/settlement/operational explanation intent coverage |
| ENG-023 | Billing edge cases | TESTED | backend/billing_api.py; tests/test_merchant_acceptance_postgres.py | merchant acceptance delivery | Larger repeated renewal/retry interleavings and measured sustained billing load |
| ENG-024 | Billing extensions | NOT_STARTED | backend/billing.py; backend/billing_api.py | 6471681 | Proration, credit notes, schedule changes, expiration and notification contracts |
| ENG-025 | Connect edge cases | TESTED | tests/test_merchant_acceptance_postgres.py; tests/test_connect_postgres.py | merchant acceptance delivery | Broader multi-account interleavings and independent operational review |
| ENG-026 | Automation operations | IMPLEMENTED_UNVERIFIED | backend/ui/operations.js; tests/test_operations_browser.py | merchant acceptance delivery | Complete automation role/failure matrix and larger sustained event volumes |
| ENG-027 | Observability | IMPLEMENTED_UNVERIFIED | backend/operations_api.py; veltra/alerting.py; tests/test_security_recovery.py | security and recovery delivery | Scheduled consolidated threshold evaluation, custody/backup aggregation, latency and external alert provider/on-call acceptance |
| ENG-028 | Search and pagination | NOT_STARTED | ENGINEERING_INVENTORY.json; backend/intelligence_api.py | 6471681 | Indexed deterministic cursors for remaining lists and bounded aggregates |
| ENG-029 | Capacity | TESTED | scripts/capacity_probe.py; ENCRYPTED_RECOVERY_AND_CAPACITY.md | ed5a215 | Billing throughput, network latency, sustained contention/recovery and large-data index measurements |
| ENG-030 | Developer experience | NOT_STARTED | tests/test_integration_clients.py; DEVELOPER_GUIDE.md | 6471681 | Complete cursor/rate/version/migration/error examples and packaged-SDK decision |
| ENG-031 | CI | IMPLEMENTED_UNVERIFIED |  .github/workflows/ci.yml | 0b4dcbf | Dedicated static/secret/link validation jobs and required-check governance |
| ENG-032 | Acceptance journeys | NOT_STARTED | tests/; TEST_RESULTS.md | 6471681 | Map all A-J acceptance steps and every listed role/state to evidence |
| ENG-033 | Architecture evidence | NOT_STARTED | ARCHITECTURE.md; ENGINEERING_INVENTORY.json | 6471681 | Full requested diagram inventory and exact schema ERD refresh |
| ENG-034 | Commercial package | BLOCKED_EXTERNAL | COMMERCIAL_RELEASE_READINESS.md | documentation commit | Actual named decisions, contracts, assessments and evidence |
| ENG-035 | Encrypted recovery | TESTED | tests/test_backup_artifacts.py; scripts/postgres_recovery_drill.py | security and recovery delivery | Actual off-site storage and independent key recovery remain external gates |
| ENG-036 | Rotation preparation | TESTED | tests/test_security_recovery.py; scripts/rotate_local_custody.py | security and recovery delivery | Production provider/independent custody and operational review |

## Current priority

Verify retained same-schema rollout/rollback evidence and review the delivered local custody, recovery and privacy slices. Continue remaining financial interleavings, scheduled alert evaluation, full populated UI/accessibility/language acceptance, snapshot exports and expanded capacity. External provider/commercial gates remain independent blockers; they do not justify marking feasible engineering work complete.

## Historical documentation

README, IMPLEMENTATION_STATUS, TEST_RESULTS, PAYMENT_METHODS_DELIVERY_REPORT and INTEGRATION_REPORT contain dated historical checkpoints. Earlier 0014/0016/0019 migration heads, missing inbox worker/logo claims and old test totals are superseded by later sections and current code. Current migration head is 0021_account_challenges. See VELTRA_SECURITY_AND_RECOVERY_DELIVERY_REPORT.md for the current bounded evidence. No financial records were reset or existing milestones rebuilt. The original untracked logo PDF is preserved. See VELTRA_COMPLETE_ENGINEERING_DELIVERY_REPORT.md for actual final verification and delivery boundaries.

## December 19, 2026

ENG-037 (TESTED, d6cae71): overdue scheduled cancellation checked before collection; Billing period labels corrected. Evidence: 34 passing focused tests including restricted PostgreSQL and actual mobile Chromium. Broader regression/CI pending. ENG-038: governance pack installed, 11 files, no conflicts or CI changes. Separate tasks/checkpoint in `.agents/tasks/veltra-development`. Fixed requirement inventories unchanged. See VELTRA_PRODUCT_FUNCTIONALITY_DELIVERY_REPORT.md.

ENG-039 (TESTED slice): corrected Windows abrupt-death fixture to assert actual lock-owner PID; runtime suite now included in existing Windows CI. Corrective runtime suite 10 passed; expanded Windows command 33 passed. Earlier billing CI d6cae71 passed 568 full PostgreSQL/Linux tests and 23 Windows tests; latest-head CI pending. Local full-run failure and correction are retained separately in the delivery report.

ENG-040: focused verification passed; full exact-head CI required. ENG-024 remains PARTIAL for other billing extensions.

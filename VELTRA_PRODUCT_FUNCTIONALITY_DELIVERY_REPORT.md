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

## December 20, 2026 — ENG-040 next-cycle subscription delivery

This is a bounded engineering milestone; the complete commercial development
mission remains open. Original workspace starting SHA:
`bf1c32a87a2d634b3bc6f96bc841c48766b798b9`. Remote main was fetched and verified at
`9bdb7bb35444df06503cc8eca180f2a6dd538005`. Feature branch
`feature/subscription-next-cycle` was created from main and fast-forwarded to
PR #2 dependency `f5bba2b694161ebfb621a045023689738297d5ab`. Implementation ending
SHA: `7ecba282163c90b725aed045bcb39b98766ef7c0`. Subsequent tracker-only commit is identified by branch HEAD.
Issue: [#3](https://github.com/SenpoAhJin/Veltra_Transaction/issues/3).
[PR #4](https://github.com/SenpoAhJin/Veltra_Transaction/pull/4) is stacked on PR #2. Final exact-head CI is pending at this checkpoint.
No PR was merged, no tag created, and no real-user deployment performed.

PR #2 inspection confirmed cancellation precedes overdue automatic retry, unpaid
invoice/attempt history and actual boundary dates are retained, and no refund is
created. Its exact head CI succeeded in run 50472334910. No human reviews were
available; the PR remains open. The feature retains its cancellation regression
and adds protection against reactivation after an explicit declined invoice payment.

Backend/API: schedule an existing active PHP monthly/yearly price for the stored
next boundary; replace a pending choice only after cancellation; preserve old/new
price references, actor, effective/resolution dates, status and reason. Same-key
replay returns the same change's current state; conflicting requests return 409.
Changing products changes the plan; choosing another price changes its amount or
interval. Unpaid invoices retain their original price and must still be collected
before renewal. Inactive targets cancel the change and fall back to the current
price. Preview is read-only and explains blockers/fallbacks. History returns the
latest 100 changes; cursor navigation remains open.

New routes: `POST /v1/subscriptions/{id}/changes`,
`GET /v1/subscriptions/{id}/changes`,
`POST /v1/subscriptions/{id}/changes/cancel`, and
`GET /v1/subscriptions/{id}/renewal-preview`. Existing route responses are retained.
Frontend: `/billing` has accessible next-cycle price selection, scheduling,
cancellation, renewal preview and readable price/date/status history. PHP formatting,
Philippine Time and existing brand assets are preserved. Actual Chromium at
390 x 844 scheduled a persisted change and verified the renewed invoice. Screenshot:
ignored `.artifacts/subscription-changes/billing-390.png` inside the feature worktree;
visually reviewed with no horizontal overflow. Initial browser checks exposed a
label selector issue, a wrong dialog selector and object-string history rendering;
selectors and rendering were corrected, with no assertions removed.

Migration `0022_subscription_changes` adds one history table, a partial unique
pending-change index and indexed tenant/subscription history under forced RLS.
Fresh PostgreSQL bootstrap initially exposed legacy 0001's current-metadata import;
`migrations/env.py` now defers this table until 0022, leaving applied migrations
unchanged. Fresh SQLite/PostgreSQL and populated 0021 upgrade checks passed.
No historical invoice table/column is changed. Runtime default grants remain in
the existing role provisioning contract; the restricted inbox role gains no grant.
The inventory was regenerated from code: 169 routes, 55 tables, no database rows read.

Financial/security effects: integer minor units; no scheduling ledger posting,
no rewritten paid invoice, no debt forgiveness, no credit note or implicit refund,
no real provider call. Existing merchant/subscription locks serialize mutation
with renewal/cancellation/payment; transaction/outbox boundaries are retained.
Restricted PostgreSQL verifies duplicate scheduling/replay, scheduling versus renewal,
change cancellation versus renewal, subscription cancellation versus scheduling,
forced RLS and cross-tenant read/update denial. Existing money/method/ledger and
worker tests are included in the full run. Viewer/unauthenticated checks passed.

Execution: full restricted PostgreSQL-enabled run:
**580 passed, 1 failed, 0 errors, 0 skipped, one Starlette/AnyIO deprecation warning; 643.94 seconds**; JUnit `.artifacts/full-regression.xml`. This began on the implemented
feature tree before commit and before the later scheduling-conflict UI correction.
That correction, the readiness fixture correction and two additional checks were
verified in the latest 23-pass API/browser/migration/runtime run. The full run's
single failure was test_readiness_requires_current_database_and_all_workers,
whose simulated version table still named 0021. The fixture now uses the actual
Alembic head and continues to reject a stale version. The UI clears deterministic scheduling conflicts
while retaining existing payment timeout recovery. No final-tree full local rerun
is claimed; exact final-head CI remains required. Earlier
overlapping successful runs: 15 API/browser/migration checks and 16 PostgreSQL
checks. Initial unit failures were a reused customer fixture email and timezone
string comparisons, corrected by distinct catalog fixtures and instant comparisons.
The fresh disposable PostgreSQL 18 cluster used loopback port 54156, SCRAM and
restricted API/worker logins, and was stopped after the run. No existing database
was reset. Final exact-head GitHub CI is separate and pending at this checkpoint.

Changed source: `backend/billing.py`, `backend/billing_api.py`,
`backend/subscription_changes.py`, `backend/governance_api.py`,
`backend/ui/operations.js`, `migrations/env.py`,
`migrations/versions/0022_subscription_changes.py`,
`scripts/engineering_inventory.py`, `tests/test_access_migration.py`,
`tests/test_subscription_changes.py`, `tests/test_subscription_changes_postgres.py`,
`tests/test_subscription_changes_browser.py`, `tests/test_service_runtime.py`; contract/inventory/required trackers
are updated alongside them. Original local audit commits and all six observed
untracked items, including the existing DB journal, were preserved in the original
worktree. Delivered-history source/secret verification is recorded separately;
the original audit-history pattern warning is not erased or bypassed.

Remaining: independent human review, credit-note/adjustment contracts, broader
billing events and synthetic invoice notification delivery, bounded cursors,
financial reporting, provider contracts/test integration, payout/settlement
evidence, security/operations and commercial gates. No authorized provider test
account or secure credential reference was supplied; no private user files were
searched for credentials. Live payment processing remains disabled.

Delivery-history source checks passed in a clean single-branch clone at implementation SHA `7ecba282163c90b725aed045bcb39b98766ef7c0`: 157 Python modules, 16 JavaScript files, whitespace and credential-pattern history scan. Original local audit history was preserved; the scanner was not weakened.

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

### ENG-042 browser selector correction

PR #6: https://github.com/SenpoAhJin/Veltra_Transaction/pull/6, stacked on PR #5.
Clean delivery-history checks at `85d3c1f385d0f0ceeb42dc5a0fb5cc259444e5f1`
passed: 170 Python modules, 16 JavaScript files, whitespace and credential patterns.
The initial full local run reported an existing credit-note browser selector
matching both invoice records and new notification cards. It reproduced in
isolation. The selector now targets Recent Invoices; invoice-count, paid-state,
net-capture and ledger assertions are retained. Corrected credit-note plus
mobile/desktop notification journeys: **3 passed**, one dependency warning.
Full local result and corrected exact-head CI remain pending at this checkpoint.
The original GitHub connector cannot create PRs with its integration permissions;
the authorized authenticated CLI created PR #6. No merge or deployment occurred.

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

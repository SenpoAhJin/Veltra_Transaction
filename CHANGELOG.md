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

## Final December 19 verification checkpoint

Local PostgreSQL full run: 567 passed, 1 Windows crash-fixture failure; reproduced and corrected by asserting the actual lock-owner PID. Expanded Windows CLI/runtime command then passed 33 tests. Earlier billing SHA d6cae71 CI passed 568 PostgreSQL/Linux tests, 23 Windows CLI tests and deployment smoke (run 50471074259). Latest UI/runtime exact-head CI and independent review remain pending; no passing final full local rerun is claimed. See VELTRA_PRODUCT_FUNCTIONALITY_DELIVERY_REPORT.md for non-overlapping scope and all results. ENG-039 adds Windows runtime coverage to the existing CI job. Live processing remains disabled.

## December 19, 2026 ? bounded billing delivery

Fixed scheduled cancellation of overdue subscriptions before automatic invoice retries; Billing shows Ends/Canceled dates. Added persisted SQLite, restricted PostgreSQL and mobile Chromium regressions. Installed the inspected GitHub governance pack; existing CI unchanged. No migration or live-payment activation.

## 2026-12-18 Merchant Acceptance Engineering

- Added recoverable synthetic identity steps and evidence-before-creation dispute guidance, with atomic optional initial evidence and serialized reference replay.
- Added guided policy configuration, generated seller references, risk cause/time explanations and fixed English/Tagalog/Taglish priority workflow guidance.
- Added native dialog focus wrapping, disclosure target improvements and measured small-text contrast fixes; manual accessibility and full language acceptance remain open.
- Serialized billing state/idempotency decisions; added audited unpaid one-time invoice cancellation; serialized Connect restrictions with automatic allocation; restored post-commit settlement response tenant context.
- Added optional inbox-only PostgreSQL grants, operator merchant assignments, restrictive RLS and dedicated worker configuration, plus financial/role/browser acceptance tests.
- Kept six synthetic payment methods, saved fee policy, append-only financial history and disabled live rails. Detailed evidence and remaining limits: VELTRA_MERCHANT_ACCEPTANCE_DELIVERY_REPORT.md.

## Business Workflow Update — December 18, 2026

Current scope and evidence are in [the business workflow delivery report](VELTRA_BUSINESS_WORKFLOW_DELIVERY_REPORT.md), [the UI audit](VELTRA_FULL_UI_AUDIT.md), [the financial language standard](VELTRA_FINANCIAL_LANGUAGE_STANDARD.md), [the merchant workflow guide](VELTRA_MERCHANT_WORKFLOW_GUIDE.md) and [the official Stripe/BSP reference](STRIPE_BUSINESS_WORKFLOW_REFERENCE.md). Registered UI routes are also inventoried in VELTRA_FULL_UI_AUDIT.json using `python scripts/audit_business_ui.py` without database-row access.

Implemented: guided derivative test-settlement generation, bounded CSV parsing/column mapping/preview/confirmation, actual comparison summaries and investigation differences; collapsed compatible JSON import; shared exact PHP conversion across payments, links/demo, disputes, billing, Connect and automation; separate hosted customer collection and fixed-outcome simulation; controlled synthetic verification examples/capture explanations; method-filtered disputes with internal references; educational read-only English/Tagalog/Taglish answers; contextual assistance and progressive disclosure. No payment infrastructure, migration, ledger policy, live-payment setting or real identity collection was introduced.

Restricted PostgreSQL verification passed 70 tests on a disposable PostgreSQL 18 cluster. Final full-suite, browser, GitHub and screenshot evidence are recorded in the delivery report and TEST_RESULTS.md; dated historical counts elsewhere are not this run's result. Figma metadata was accessible, but new screenshots hit the Starter-plan tool limit. VLT-035 remains PARTIAL. Complete role/state visual coverage, independent accessibility/design acceptance, remaining technical seller/rule workflows and broader language coverage remain open. Commercial release and real rails remain disabled.

2026-12-14: Integrated the supplied intelligent workspace UI patch with ignored backups and repeatable canonical installer. Added fourteen-type tenant-scoped backend search, `/ask`, deterministic evidence-based explanations, versioned advisory rules, persisted relationship projections, timezone-aware exact aggregates, mobile navigation and contextual record links. Financial mutation and live rails remain under existing controls. See INTELLIGENT_WORKSPACE.md.

## 2026-12-13 patch and sandbox workflow integration

The extracted patch was found at `VELTRA_Unavailable_UI_Implementation_Patch/veltra_ui_patch`. README, installer, assets and fixture test were inspected; dry-run reported five intended files; installation created ignored backups. Its Windows path/encoding test defect was fixed and both supplied/canonical installer tests passed. The refined canonical installer now reports no changes on repeat dry-run. Extracted duplicates, caches, backups, databases and secrets are excluded from Git.

New routes: `/customers`, `/disputes`, `/reconcile`, `/risk`, `/insights`, `/developers`, `/connect`, `/automate`, `/administration`, `/privacy`, `/security`. Billing and Identity now use the shared shell. Actual APIs supply data and mutations; empty/error/loading states and text-only untrusted rendering are exercised. Administration remains role restricted; supported scope is stated on each page. No static financial sample records replace API results.

Connect adds balanced allocations, synthetic onboarding, idempotent payouts, compensating refunds, debt accounting and immutable audit. Automate adds immutable policy versions, approvals, a tenant-scoped worker, leases/retries/kill switch and audit; its sole permitted action generates non-financial scenarios. Identity adds a purpose-scoped reviewer queue, case history and requirement-level requests. Security adds encrypted TOTP/recovery, scoped keys/rotation, persistent rate limits, memberships, session management and access review. Privacy exports omit credentials and preserve immutable financial records during contact anonymization. Separate admin/reviewer roles prevent ordinary merchant platform access.

Migrations: `0010_identity_review_queue` through `0014_security_controls`; forced PostgreSQL RLS and immutable financial/audit triggers cover the new tables. Code review identified a stale pre-lock refund idempotency read. The endpoint now rechecks after acquiring the payment lock; the deterministic concurrent regression verifies one refund and one compensation.

Figma design contexts/screenshots inspected: Billing `2:233`, Identity `2:354`, Connect `3:2`, Automate `3:80`. The Figma Starter tool limit blocked subsequent Administration inspection; remaining design translations are not claimed complete. Privacy retention approvals, broader erasure/export, remaining visual work and commercial approvals remain unresolved. Verified inventory: **35/38 original; 45/48 expanded**. Historical sections below retain their earlier evidence.


# 2026-12-13

- Added synthetic verification lifecycle, purpose-scoped platform decisions, merchant/reviewer interface, capture restrictions, immutable audit history and PostgreSQL RLS migration 0009.
- Fixed browser-only sign-out with server-side session revocation and bounded login credentials.
- Added executed Python, JavaScript, TypeScript and PowerShell standalone clients and real-HTTP integration tests.
- Fixed progress reporting to validate and count the complete fixed inventory.
- Updated GitHub Actions runtimes and explicit Node 24 client coverage.

# Changelog

## Unreleased

- Applied inspected Figma Overview, Payments and mobile checkout designs to real sandbox routes without changing frontend frameworks.
- Added payment details/refund history, real risk counts, filters, export, recovery controls and replay-safe browser behavior.
- Added Chromium mobile preview commands and browser acceptance at six phone sizes plus desktop.
- Fixed restricted PostgreSQL duplicate-payment rollback recovery and forced the conflicting insert in the concurrency regression test.

- Added sandbox product and price catalog, invoice snapshots and payment retries, monthly/yearly subscriptions, cancellation, merchant billing clocks and a billing console.
- Added migration 0005 and forced PostgreSQL tenant policies for billing records; verified clean PostgreSQL 18 migration and restricted-role tenant tests.
- Limited webhook worker table grants to delivery queue tables and added billing lifecycle and balance tests.
- Added merchant-scoped dispute evidence workflows and synthetic settlement reconciliation for matched, missing, duplicate and mismatched payment rows.
- Added versioned deterministic risk rules and reviews, evidence-backed graph relationships and persisted forecast snapshots with uncertainty ranges.

- Added migrations 0006 through 0008 for disputes, settlement imports, risk, graph links and insights, with forced tenant policies and immutable history triggers.

## 0.1.0 — Initial sandbox slice

- Added FastAPI modular-monolith foundation and SQLAlchemy data model.
- Added forward-only Alembic migrations for merchant/payment core and hosted sandbox payment links.
- Added merchant registration/login, tenant-scoped customers and payments, idempotency, deterministic simulator, capture/refund ledger records, and outbox events.
- Added one-time hosted sandbox checkout, PHP-only dashboard summary, localhost-only webhook configuration, and browser merchant console.
- Added a read-only financial assistant that computes merchant-scoped totals from fixed queries and returns data provenance.
- Added source and requirements traceability, startup/security notes, automated tests and an implementation status record.

## 0.2.0 - Durable sandbox webhooks

- Added a forward-only migration for durable webhook delivery jobs and retry scheduling.
- Added a separate worker with signed loopback delivery, backoff, leases, attempt history, dead-letter handling and authenticated event replay.
- Added API history and replay endpoints and local HTTP receiver tests for failure, recovery, signature validation, tenant isolation and worker restart recovery.

## 0.3.0 - PostgreSQL tenant enforcement

- Added migration 0004 with forced RLS policies for merchant-owned tables, nested webhook records, sessions, login lookup and hosted public checkout.
- Added transaction-local session and merchant context, including registration, login and anonymous hosted checkout paths.
- Added separate NOLOGIN runtime and worker role groups and PostgreSQL-specific tests against restricted login roles.

## 2026-12-14 ? Secure Integration Foundation

- Excluded the local credential directory before inspection; no tracked credentials found.
- Added bounded, validated server-only inventory configuration with rotation reload and managed-store interface; external activation fails closed.
- Added platform-admin Integration Status API and mobile panel.
- Added explicit deterministic intent and external-sharing metadata to existing evidence-backed Ask Veltra responses.
- Added synthetic configuration/security tests and mobile admin-panel assertions. No provider connection or approved logo export is claimed.


## 2026-12-14 - Separate Account Access And Merchant Orientation

- Replaced the combined authentication form with a dedicated responsive access
  shell, separate Sign In/Create Account, password confirmation/visibility,
  conditional MFA, one-use recovery entry, and authenticated MFA enrollment.
- Preserved backend MFA/session/security algorithms and existing bearer clients;
  added safe post-password MFA signaling, atomic registration conflict handling,
  registration validation/rate control, and account/login success audit entries.
- Added optional owner orientation persisted under forced tenant RLS in migration
  0015; registration and orientation do not grant live payment capabilities.
- Connected session expiry, logout and browser history handling across existing
  workspace/operations, with API, PostgreSQL and Chromium regression coverage.
- Password reset/email verification remain unavailable; no approved logo export
  or authentication transport replacement is claimed.


## Guided Payment Demo UI - 2026-12-15

Integrated the supplied Payment Demo UI Fix with the existing route structure. Added responsive three-stage UI, PHP validation and illustrative preview, safe sign-in return, expired-session handling, actual failed/processing/succeeded result states, transaction-specific refund/fee reporting and ledger evidence. Added readable event timelines, receipt and merchant transaction links, role-restricted revenue views, installer compatibility tests and SQLite/PostgreSQL Chromium acceptance. Preview commands default to Payment Demo. No financial-write or migration changes; no live processing enabled.


## Payment Links Management ? 2026-12-16

Added merchant Payment Links workspace, optional timezone-aware expiry, disable/detail APIs, durable merchant creation retries with concurrency protection, server pagination/search/status filters, sign-in return destination, copy/public checkout navigation, tab reload retry recovery, and read-only link/fee intelligence. Preserved historical payment outcomes and receipts after link disabling. Added migration 0017 and API/Chromium/restricted PostgreSQL acceptance. Live processing remains disabled.


## Natural-Language Presentation Update - 2026-12-16

Payment-link expiration presets, Philippine Time formatting, immediate creation feedback, readable checkout receipts and selected workspace labels are implemented. Exact IDs remain available in authorized details; accounting and live-payment settings are unchanged. See [PAYMENT_LINKS.md](PAYMENT_LINKS.md) for behavior, verification evidence and limitations. Approved logo/favicon integration is blocked: no ZIP or production export was found in the recursive workspace search; existing Canva board previews are unsuitable. The current wordmark remains. Broader copy review and full branding acceptance remain pending.


Follow-up review (2026-12-16): repeated the hidden/nested asset search and inspected all five 596 x 336 Canva board previews. No production logo export or archive exists locally; approved logo/favicon installation remains blocked. Development continued with readable Billing, Connect, Automation, Security, Privacy and risk summaries, explicit technical disclosures, date-boundary fixes and pending-checkout guidance. See PAYMENT_LINKS.md for exact asset evidence and remaining limits, and TEST_RESULTS.md for executed verification. Live processing remains disabled.


Original Canva PDF integration (2026-12-16) supersedes the earlier logo blocker: the subsequently supplied `Veltra Logo Design Board.pdf` identifies approved Canva design `DAHdqwy3ht0` and contains original transparent monograms plus native wordmark glyphs. Those objects now provide the shared light/dark application logos, receipt branding, app icon and favicon. No preview crop, tracing, replacement font or bitmap upscaling was used. See PAYMENT_LINKS.md and `backend/ui/brand/manifest.json` for provenance, UI coverage, extraction method and source-resolution limits. Live processing remains disabled.


## Human-Readable Financial UI - December 16, 2026

Extended the existing VeltraUI presentation layer for recorded fees, refunds, settlements, customers, chronological events, safer errors and exact integer-centavo formatting. Reorganized Payment Details; improved demo, receipt reference copying, assistant supporting evidence, invoice failures, reconciliation feedback, payment-link search and natural paragraph capitalization. Technical records remain accessible through existing authorized APIs/disclosures. Approved logo assets, financial state machines and live-payment settings are unchanged. See [HUMAN_READABLE_UI_AUDIT.md](HUMAN_READABLE_UI_AUDIT.md) for scope, evidence and remaining limits, and TEST_RESULTS.md for executed totals.


## Synthetic Payment Methods - December 16, 2026

Added six original synthetic payment engines, method registry and owner settings, unified checkout and local bank redirect, separate authentication/authorization/capture, retry-safe attempt history, durable signed simulator inbox, synthetic recurring consent/binding, pending/failed refunds, method-aware refunds/disputes, method reporting and read-only intelligence. Reused existing fee snapshots, balanced ledger, allocation compensation, receipts and outbound webhooks. Added migrations 0018/0019 and API, restricted PostgreSQL and Chromium coverage. Preserved logos, historical records and legacy token flows.


## Core Infrastructure Hardening - December 17, 2026

Added automatic tenant-scoped inbox claims, leases, retry scheduling, dead letters, owner replay, history and heartbeat diagnostics; forward-only migration 0020; read-only financial integrity and admin operational APIs; actual runtime revision/source digest; safe local API/inbox lifecycle locking and Windows child-tree shutdown; PostgreSQL merchant lock hardening; concurrent settlement-source serialization; bounded delayed checkout refresh; provider-neutral simulator delegation; and expanded recovery/concurrency/browser/security verification. Live processing remains disabled.

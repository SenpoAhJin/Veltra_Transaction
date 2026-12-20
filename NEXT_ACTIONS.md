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

## December 20, 2026 — resumable next work

[Next-cycle delivery PR #4](https://github.com/SenpoAhJin/Veltra_Transaction/pull/4) depends on open PR #2; both require independent human review.

ENG-040 implements next-cycle plan/price changes, effective-date history and renewal
preview; see the product delivery report and docs/SUBSCRIPTION_CHANGES.md.
Obtain independent review of PR #2 and the dependent next-cycle branch after
exact-head CI. Next feasible product milestone: credit notes and partial/full
invoice adjustments with an explicit paid/unpaid accounting contract, double-credit
prevention, immutable original invoices and no implicit refund. Broader billing
events/notification adapters, cursor navigation, financial reporting and all
provider/production/commercial gates remain open. No approved provider test
credentials were supplied or searched for. Keep live payments disabled.

## Final December 19 verification checkpoint

Local PostgreSQL full run: 567 passed, 1 Windows crash-fixture failure; reproduced and corrected by asserting the actual lock-owner PID. Expanded Windows CLI/runtime command then passed 33 tests. Earlier billing SHA d6cae71 CI passed 568 PostgreSQL/Linux tests, 23 Windows CLI tests and deployment smoke (run 50471074259). Latest UI/runtime exact-head CI and independent review remain pending; no passing final full local rerun is claimed. See VELTRA_PRODUCT_FUNCTIONALITY_DELIVERY_REPORT.md for non-overlapping scope and all results. ENG-039 adds Windows runtime coverage to the existing CI job. Live processing remains disabled.

## December 19, 2026 ? bounded billing delivery

Review PR #2 and await exact-head CI. Next product task: next-cycle subscription price changes with persisted history and concurrency acceptance. Preserve local audit commits; see delivery report for history-scan findings and audit corrections. Do not duplicate the completed scheduled-cancellation fix. Production/provider and independent review gates remain open.

## Security And Recovery Update - December 18, 2026

Current bounded delivery and remaining acceptance are in [VELTRA_SECURITY_AND_RECOVERY_DELIVERY_REPORT.md](VELTRA_SECURITY_AND_RECOVERY_DELIVERY_REPORT.md). Migration head is `0021_account_challenges`. Local persistent MFA custody/activation, synthetic password recovery and email verification, bounded expiring privacy export pages, additional worker drift/password checks and native browser zoom observations extend the previous milestone. Earlier statements that all recovery is unavailable or rotation is only in memory are historical. Production email/KMS/cookie transport, independent reviews and live rails remain unapproved. VLT-033, VLT-035 and VLT-038 remain PARTIAL; fixed inventories stay 35/38 and 45/48. Exact executed results belong to TEST_RESULTS.md; focused and full totals overlap.

## Current Merchant Acceptance Next Actions - December 18, 2026

1. Review the delivered [merchant acceptance report](VELTRA_MERCHANT_ACCEPTANCE_DELIVERY_REPORT.md) and [actual exercised matrix](VELTRA_MERCHANT_ACCEPTANCE_MATRIX.json). Do not repeat the completed identity/dispute steps or merchant-reference improvements.
2. Provision the dedicated inbox grant script and explicit login-to-merchant assignments in an approved deployment. Supply a private inbox-only environment file; independently assess privilege drift and financial INSERT authority. Existing runtime fallback is compatibility behavior, not narrow-role activation.
3. Complete manual screen-reader and actual 200/400 percent browser zoom/reflow acceptance, populated-state contrast and contextual touch-target review. Exhaustive route/role/state visual acceptance and independent Figma/design review remain open; VLT-035 stays PARTIAL.
4. Independently review the English/Tagalog/Taglish guidance and extend dynamic decision/error message coverage. No user record, immutable evidence or identifier should be translated.
5. Broaden deterministic financial interleavings and sustained mixed-operation load beyond the new billing/refund/payout/reconciliation/allocation/fee-snapshot races. Preserve existing worker restart, tenant isolation and six-method invariants.
6. Obtain actual provider, legal, commercial, security, key-custody and off-site operational approvals. VLT-038 remains PARTIAL. Keep live payments disabled.

Historical planning and evidence follow; newer implementation status above supersedes older statements that these delivered workflow slices are unimplemented.

## Business Workflow Update — December 18, 2026

Current scope and evidence are in [the business workflow delivery report](VELTRA_BUSINESS_WORKFLOW_DELIVERY_REPORT.md), [the UI audit](VELTRA_FULL_UI_AUDIT.md), [the financial language standard](VELTRA_FINANCIAL_LANGUAGE_STANDARD.md), [the merchant workflow guide](VELTRA_MERCHANT_WORKFLOW_GUIDE.md) and [the official Stripe/BSP reference](STRIPE_BUSINESS_WORKFLOW_REFERENCE.md). Registered UI routes are also inventoried in VELTRA_FULL_UI_AUDIT.json using `python scripts/audit_business_ui.py` without database-row access.

Implemented: guided derivative test-settlement generation, bounded CSV parsing/column mapping/preview/confirmation, actual comparison summaries and investigation differences; collapsed compatible JSON import; shared exact PHP conversion across payments, links/demo, disputes, billing, Connect and automation; separate hosted customer collection and fixed-outcome simulation; controlled synthetic verification examples/capture explanations; method-filtered disputes with internal references; educational read-only English/Tagalog/Taglish answers; contextual assistance and progressive disclosure. No payment infrastructure, migration, ledger policy, live-payment setting or real identity collection was introduced.

Restricted PostgreSQL verification passed 70 tests on a disposable PostgreSQL 18 cluster. Final full-suite, browser, GitHub and screenshot evidence are recorded in the delivery report and TEST_RESULTS.md; dated historical counts elsewhere are not this run's result. Figma metadata was accessible, but new screenshots hit the Starter-plan tool limit. VLT-035 remains PARTIAL. Complete role/state visual coverage, independent accessibility/design acceptance, remaining technical seller/rule workflows and broader language coverage remain open. Commercial release and real rails remain disabled.

Current ordered work (December 17, 2026): consult [the engineering matrix](VELTRA_FULL_SYSTEM_COVERAGE.md) for the complete discovered list and verified slices. Retain passing private deployment smoke and complete retained rollout/rollback operations, the dedicated inbox grant model, durable key custody and remaining financial concurrency cases first. Then extend privacy PostgreSQL/hold races, account recovery with fake delivery, UI/accessibility and reviewed English/Tagalog/Taglish explanations; bound remaining list/export queries and measure billing/sustained load. Provider test access, off-site recovery and commercial approvals remain independent external gates. No additional engineering scope has been declared complete or deferred. Live activation remains unavailable.

2026-12-14 intelligence next actions: expand direct contextual links to every record card; complete inverse relationship/traversal coverage and authoritative workflow planning; extend language and temporal parsing; benchmark indexed full-text search; establish versioned authorized data before optional ML experiments. Review the separate acceptance inventory in INTELLIGENT_WORKSPACE.md. Existing production/privacy/design gates remain open.

# Next executable work

Live processing remains disabled. Patch integration and supported sandbox navigation are implemented; do not reinstall the original extracted bundle over refinements.

1. Resume high-fidelity Figma inspection when the Starter tool limit resets or authorized plan access changes. Billing `2:233`, Identity `2:354`, Connect `3:2` and Automate `3:80` were inspected in this integration; Administration and Security requests were blocked. Finish the remaining operations/admin/security translations and visual comparison. VLT-035 stays PARTIAL.
2. Extend privacy beyond the current allowlisted merchant export and synthetic customer name/email anonymization. Retention periods and legal bases need actual owner/legal approval. Keep automatic financial/audit deletion disabled. VLT-033 stays PARTIAL.
3. Complete actual commercial/legal/partner/security ownership and approval evidence. Do not invent approvals or enable live payments. VLT-038 stays PARTIAL.
4. Broaden financial acceptance to invoice/subscription renewal/settlement replay races, larger automation event volumes, access-role edge cases, MFA encryption-key recovery/rotation and off-site recovery. Current Automate supports approved non-financial scenario generation only; financial actions are rejected.
5. Production hardening remains separate: approved retention, key custody, authenticated infrastructure, distributed edge abuse controls, off-site backups/RPO/RTO and accessibility/security assessment are not established by sandbox tests.

Use `.venv312/Scripts/python.exe -m pytest -q`. To include PostgreSQL, point `VELTRA_RLS_TEST_URL` at a migrated disposable database with restricted API role and set `WORKER_DATABASE_URL` to its limited webhook-worker login. This integration used ignored `.pgtest/operations-verification`, loopback port 55434; migrations are at `0014_security_controls`. Local SQLite was backed up and migrated without resetting its records.

`veltra security init` initializes an ignored local MFA encryption key once, preserving an existing key. `veltra worker automate once|run <merchant-uuid>` runs the tenant-scoped automation worker using the configured restricted API database connection. The original webhook-worker and preview commands remain available. `testing` means show the actual latest 390 × 844 mobile rendering, with the six-size browser suite available separately.

Fixed verified inventory: 35/38 original; 45/48 expanded. Detailed evidence and remaining scope are in INTEGRATION_REPORT.md and TEST_RESULTS.md.

## Integration Prerequisites ? 2026-12-14

- Securely provision actual provider configuration; the discovered local Markdown file is empty. Keep values out of source and chat.
- Establish provider-specific official API compatibility, scopes, costs, model access and approved data-sharing policy before implementing/activating network adapters.
- Supply authorized Canva production SVG/PNG exports; connected board reading works but export tooling is unavailable.
- Provision private Windows ACLs or an authorized managed store before production credential use. Live financial operations remain disabled.


## After Account Access - 2026-12-14

Apply migration `0015_merchant_onboarding` before running the updated app. New
merchant owners receive optional persisted orientation; existing merchants are
not forced into a new checklist. The `testing` preview now includes Sign In and
Create Account at 390 x 844, with a 360 x 800 check.

Remaining: approve email delivery and ownership/recovery policy before building
password reset or email verification; review HttpOnly cookies and CSRF protections
across every UI/API/CLI client before changing transport; independently assess
accessibility, operational key custody, recovery and production readiness. No live
payment capability is granted by registration, MFA, or orientation.


## Guided Payment Demo UI - 2026-12-15

Use `veltra preview mobile` or the current `/payment-demo` route for the standing `testing` request. Reinstall from tracked `scripts/apply_payment_demo_ui.py --project . --dry-run`; do not blindly reapply the older supplied UI over the integrated refinements. Remaining commercial dependencies: approved production operating model and payment partners, reconciliation evidence, legal/regulatory/security review, recovery and operational readiness. Customer-open analytics are not recorded; settlement appears only from actual matched synthetic reconciliation rows. Provider cost/tax schedules do not book actual expenses or calculate net profit.


## Payment Links Management ? 2026-12-16

Use `/payment-links` after applying migration 0017. Remaining product work: cursor pagination for mutation-heavy large datasets, richer inline financial/settlement summaries (currently linked to existing payment details), manual assistive-technology review and consent/retention design before any customer-open analytics. Fee/link Ask Veltra summaries currently cover all time; evidence lists are bounded. Commercial release still requires authorized provider arrangements, operating-model/legal review, security assessment and release approval. Real rails remain disabled.


## Natural-Language Presentation Update - 2026-12-16

Payment-link expiration presets, Philippine Time formatting, immediate creation feedback, readable checkout receipts and selected workspace labels are implemented. Exact IDs remain available in authorized details; accounting and live-payment settings are unchanged. See [PAYMENT_LINKS.md](PAYMENT_LINKS.md) for behavior, verification evidence and limitations. Approved logo/favicon integration is blocked: no ZIP or production export was found in the recursive workspace search; existing Canva board previews are unsuitable. The current wordmark remains. Broader copy review and full branding acceptance remain pending.


Follow-up review (2026-12-16): repeated the hidden/nested asset search and inspected all five 596 x 336 Canva board previews. No production logo export or archive exists locally; approved logo/favicon installation remains blocked. Development continued with readable Billing, Connect, Automation, Security, Privacy and risk summaries, explicit technical disclosures, date-boundary fixes and pending-checkout guidance. See PAYMENT_LINKS.md for exact asset evidence and remaining limits, and TEST_RESULTS.md for executed verification. Live processing remains disabled.


Original Canva PDF integration (2026-12-16) supersedes the earlier logo blocker: the subsequently supplied `Veltra Logo Design Board.pdf` identifies approved Canva design `DAHdqwy3ht0` and contains original transparent monograms plus native wordmark glyphs. Those objects now provide the shared light/dark application logos, receipt branding, app icon and favicon. No preview crop, tracing, replacement font or bitmap upscaling was used. See PAYMENT_LINKS.md and `backend/ui/brand/manifest.json` for provenance, UI coverage, extraction method and source-resolution limits. Live processing remains disabled.


## Human-Readable Financial UI - December 16, 2026

Implemented the shared financial presentation and grouped payment dialog described in [HUMAN_READABLE_UI_AUDIT.md](HUMAN_READABLE_UI_AUDIT.md). Preserve exact technical evidence and the approved logo. Remaining work includes exhaustive populated-state/role combinations and full accessibility certification; neither is claimed by route smoke coverage. The standing `testing` request continues to mean an actual rendered mobile preview at 390 x 844 unless another screen/size is requested. Live payments remain disabled.


## Synthetic Payment Methods - December 16, 2026

Before any real adapter, obtain explicit partner test-environment authorization and verify provider-specific signatures, event mappings, mode/currency eligibility, refunds and reconciliation. Assess the Philippine legal/BSP operating model, privacy program, PCI scope, security and operational approvals. Automatic inbox scheduling/deployment and actual settlement/payout reconciliation remain future integration work. Pending inbox rows are replayable through the authorized retry endpoint. Bank debit/digital wallet families remain unavailable; transfer/virtual-account in-app refunds are intentionally unsupported. Legacy method-less captures stay outside new method success-rate denominators. Keep live processing disabled.


## Core Infrastructure Hardening - December 17, 2026

Automatic local inbox recovery is complete; preserve the existing worker/capture boundaries. Configure explicit PostgreSQL merchant scopes before starting a deployed inbox process. Next infrastructure work: approved OS-service/container supervision and reboot behavior; a dedicated hardened worker identity/tenant-assignment mechanism; scalable indexed operational aggregation and retained-heartbeat policy; independent alert delivery and service objectives; broader provider-specific refund/reconciliation contracts; approved off-site recovery/key custody; production-grade abuse controls and independent security/accessibility assessment. Keep live processing unavailable. Exact implemented controls and local runbooks are in [Inbox Worker Operations](INBOX_WORKER_OPERATIONS.md).

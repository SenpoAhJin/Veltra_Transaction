## December 19, 2026 ? bounded billing delivery

Separate engineering task ENG-037 covers overdue scheduled cancellation, with source/tests/commit d6cae71 in VELTRA_PRODUCT_FUNCTIONALITY_DELIVERY_REPORT.md and .agents/tasks/veltra-development/tasks.json. ENG-038 covers governance installation. Fixed inventories remain 35/38 and 45/48; VLT-033, VLT-035 and VLT-038 remain PARTIAL.

## Security And Recovery Update - December 18, 2026

Current bounded delivery and remaining acceptance are in [VELTRA_SECURITY_AND_RECOVERY_DELIVERY_REPORT.md](VELTRA_SECURITY_AND_RECOVERY_DELIVERY_REPORT.md). Migration head is `0021_account_challenges`. Local persistent MFA custody/activation, synthetic password recovery and email verification, bounded expiring privacy export pages, additional worker drift/password checks and native browser zoom observations extend the previous milestone. Earlier statements that all recovery is unavailable or rotation is only in memory are historical. Production email/KMS/cookie transport, independent reviews and live rails remain unapproved. VLT-033, VLT-035 and VLT-038 remain PARTIAL; fixed inventories stay 35/38 and 45/48. Exact executed results belong to TEST_RESULTS.md; focused and full totals overlap.

## Merchant Acceptance Update - December 18, 2026

The continuing engineering delivery is documented in [VELTRA_MERCHANT_ACCEPTANCE_DELIVERY_REPORT.md](VELTRA_MERCHANT_ACCEPTANCE_DELIVERY_REPORT.md) and its [explicit role/state matrix](VELTRA_MERCHANT_ACCEPTANCE_MATRIX.json). It adds recoverable synthetic identity steps, atomic initial-evidence dispute creation, generated/disclosed seller and automation references, recorded risk explanations, nine-route English/Tagalog/Taglish decision guidance, dialog focus wrapping and measured text-contrast fixes. Billing and Connect decisions have additional serialization; one-time unpaid invoice cancellation is compatible with the existing API. PostgreSQL settlement import responses restore tenant scope after commit.

An optional dedicated inbox login uses operator merchant assignments and restrictive RLS with narrow grants; existing runtime fallback remains compatible. Six-method fee/allocation, financial races and privilege denials are exercised by new restricted PostgreSQL tests. Exact final test totals and CI evidence are in TEST_RESULTS.md and the delivery report. This checkpoint does not claim exhaustive route/role/state coverage, full localization, actual browser zoom/screen-reader acceptance, independent certification or external approval. VLT-035 and VLT-038 remain PARTIAL. Live processing stays disabled. Earlier entries below retain historical evidence.

## Business Workflow Update — December 18, 2026

Current scope and evidence are in [the business workflow delivery report](VELTRA_BUSINESS_WORKFLOW_DELIVERY_REPORT.md), [the UI audit](VELTRA_FULL_UI_AUDIT.md), [the financial language standard](VELTRA_FINANCIAL_LANGUAGE_STANDARD.md), [the merchant workflow guide](VELTRA_MERCHANT_WORKFLOW_GUIDE.md) and [the official Stripe/BSP reference](STRIPE_BUSINESS_WORKFLOW_REFERENCE.md). Registered UI routes are also inventoried in VELTRA_FULL_UI_AUDIT.json using `python scripts/audit_business_ui.py` without database-row access.

Implemented: guided derivative test-settlement generation, bounded CSV parsing/column mapping/preview/confirmation, actual comparison summaries and investigation differences; collapsed compatible JSON import; shared exact PHP conversion across payments, links/demo, disputes, billing, Connect and automation; separate hosted customer collection and fixed-outcome simulation; controlled synthetic verification examples/capture explanations; method-filtered disputes with internal references; educational read-only English/Tagalog/Taglish answers; contextual assistance and progressive disclosure. No payment infrastructure, migration, ledger policy, live-payment setting or real identity collection was introduced.

Restricted PostgreSQL verification passed 70 tests on a disposable PostgreSQL 18 cluster. Final full-suite, browser, GitHub and screenshot evidence are recorded in the delivery report and TEST_RESULTS.md; dated historical counts elsewhere are not this run's result. Figma metadata was accessible, but new screenshots hit the Starter-plan tool limit. VLT-035 remains PARTIAL. Complete role/state visual coverage, independent accessibility/design acceptance, remaining technical seller/rule workflows and broader language coverage remain open. Commercial release and real rails remain disabled.

2026-12-14: New intelligent-workspace work is tracked separately in [INTELLIGENT_WORKSPACE.md](INTELLIGENT_WORKSPACE.md). Original denominators and counts remain 35/38 and 45/48. This work does not complete privacy/retention, remaining design translation or launch approvals.

Current verified inventory after the 2026-12-13 integration: **35/38 original (92.1%) and 45/48 expanded (93.8%)**. Only TESTED rows count. The historical measurement paragraphs below describe earlier checkpoints. VLT-033 (broader privacy/retention), VLT-035 (remaining Figma translation) and VLT-038 (actual commercial launch approvals) remain PARTIAL. These counts do not assert production readiness.

# Sandbox capability inventory and traceability

This is the fixed, broad prototype inventory used for the current completion measure. Status values: TESTED capabilities alone count as complete. PARTIAL, IMPLEMENTED, BLOCKED and DEFERRED do not count. Live-money processing is explicitly excluded from the sandbox denominator and remains a separate production gate.

| ID | Source | Requirement / acceptance | Module | Verification | Status |
|---|---|---|---|---|---|
| VLT-001 | Blueprint pp. 1, 5, 9, 170 | System reports simulated mode and keeps live processing disabled | Core | Health/API test and UI banner | TESTED |
| VLT-002 | Blueprint pp. 6, 169 | Merchant owner can register and authenticate with hashed password/session | Identity | Register/login tests | TESTED |
| VLT-003 | Blueprint pp. 6, 169 | Tenant scoped reads and mutations prevent cross-merchant payment access | Security | Cross-tenant tests | TESTED |
| VLT-004 | Blueprint pp. 2, 25–29 | Merchant can create a customer under its account | Customers | Customer create test | TESTED |
| VLT-005 | Supplement pp. 5–8; blueprint pp. 4, 160 | Merchant creates a PHP payment intent using integer minor units | Payments | API flow test | TESTED |
| VLT-006 | Blueprint pp. 4, 35, 115, 170 | Simulator supports success, decline, timeout, and step-up state | Payments | Success, decline, timeout/uncertain resolution and step-up completion tests | TESTED |
| VLT-007 | Blueprint pp. 4, 111, 160 | Payment creation idempotency replays matching requests and rejects changed requests | Payments | Replay/conflict test | TESTED |
| VLT-008 | Blueprint pp. 4, 159 | Captures/refunds post equal debits and credits in minor units | Ledger | Persisted balance tests | TESTED |
| VLT-009 | Supplement pp. 6, 36 | Refunds enforce cumulative limits and are idempotent | Refunds | Partial refund/replay/limit test | TESTED |
| VLT-010 | Blueprint pp. 4, 160 | State changes create durable merchant-scoped outbox events | Events | Persisted event test | TESTED |
| VLT-011 | Blueprint pp. 2, 25–29, 38 | Merchant creates a hosted single-use sandbox checkout link | Payments/Checkout | Checkout end-to-end test | TESTED |
| VLT-012 | Blueprint pp. 4, 9, 169 | Dashboard metrics derive from merchant records in the database | Insights | Dashboard API test | TESTED |
| VLT-013 | Blueprint pp. 4, 5, 9 | Versioned Alembic migrations run against PostgreSQL | Data | PostgreSQL 18 migrated empty through 0008, verified no future identity tables, then upgraded to head 0009_synthetic_identity | TESTED |
| VLT-014 | Blueprint pp. 2, 18, 32 | Developer API docs and integration example are usable | Developers | OpenAPI and four standalone language clients executed against a migrated real HTTP server; capture/status/refund/checkout/webhook configuration and totals asserted; signed delivery separately covered by webhook tests | TESTED |
| VLT-015 | Blueprint pp. 4, 6, 111, 119 | Signed webhook events deliver with retries, replay and history | Developers/Events | Local receiver returned 503 then 204; HMAC/timestamp, exponential backoff, history, dead-letter, replay tenant scope and expired-lease recovery tested | TESTED |
| VLT-016 | Blueprint pp. 12-18, 57-58, 156-160 | Products and prices persist with merchant ownership | Billing | Merchant-scoped API, integer PHP prices, billing console and restricted-role PostgreSQL tenant test | TESTED |
| VLT-017 | Blueprint pp. 12-18, 57, 162 | Invoices and line items calculate and persist correctly | Billing | Snapshot totals, idempotency replay/conflict, payment retries, balanced ledger, formula-safe CSV and PostgreSQL tenant isolation tests | TESTED |
| VLT-018 | Blueprint pp. 12-18, 57, 162 | Subscription renewals, retries and cancellation operate | Billing | Deterministic monthly/yearly periods, declined retry recovery, sandbox clock renewals and cancellation path implemented; API lifecycle tests pass | TESTED |
| VLT-019 | Blueprint pp. 12-18, 107 | Disputes and evidence records are merchant scoped and auditable | Disputes | Open/resolve lifecycle, required append-only evidence, outbox audit events, refund-adjusted limits and tenant isolation tests | TESTED |
| VLT-020 | Blueprint pp. 4, 36, 58, 160 | Settlement/payout records reconcile to captured activity | Reconcile | Imported rows persist expected net amounts and matched/missing/duplicate/mismatch outcomes; API and tenant tests pass | TESTED |
| VLT-021 | Blueprint pp. 12-18, 58, 120, 161 | Settlement imports find matched, missing, duplicate and mismatched records | Reconcile | Synthetic JSON batch import, source replay/conflict handling and all four row classifications tested | TESTED |
| VLT-022 | Blueprint pp. 7, 14, 39, 59 | Versioned deterministic fraud rules produce reasons and risk decisions | Risk | Versioned amount/velocity rules, deterministic scoring, reason snapshots, ruleset idempotency and tenant tests | TESTED |
| VLT-023 | Blueprint pp. 7, 14, 59, 135 | Risk review queue records human decisions and feedback | Risk | Pending review queue, merchant-scoped approval/rejection, actor/note/timestamp and immutable assessment tests | TESTED |
| VLT-024 | Blueprint pp. 7, 39, 91-98 | Graph relationships can be stored, explored and shown with evidence | Graph | Idempotent customer-to-payment relationship build and evidence-backed tenant-scoped exploration tests | TESTED |
| VLT-025 | Blueprint pp. 7, 40, 162-166 | Financial insight/forecast records show evidence and uncertainty | Insights | Persisted deterministic trailing-net scenarios with source payment/refund evidence and explicit uncalibrated range tests | TESTED |
| VLT-026 | Blueprint pp. 7, 40, 164, 169 | Read-only assistant uses merchant-scoped deterministic calculations, provenance and cross-tenant refusal | Intelligence | API/UI query, provenance and tenant refusal test | TESTED |
| VLT-027 | Blueprint pp. 3, 6, 13, 42, 148–155 | Synthetic identity verification workflow enforces capability states | Identity | Purpose-scoped queue/case history, requirement-specific requests, assignment/decisions/reverification, synthetic-only forms, capture gates, Chromium reviewer workflows and PostgreSQL assignment/decision/capture races verified | TESTED |
| VLT-028 | Blueprint pp. 12–18, 167–170 | Connected account allocations remain simulated and balanced | Connect | Synthetic seller onboarding/restrictions, integer balanced seller/platform splits, idempotent simulated payouts, cumulative refund compensation including post-payout debt, immutable audit, Chromium flow and restricted PostgreSQL allocation/payout/refund races verified | TESTED |
| VLT-029 | Blueprint pp. 12–18, 78, 167–168 | Event automation has policy bounds, approvals, audit and kill switch | Automate | Immutable policy versions; captured-payment/refund triggers and amount condition; allowlisted non-financial scenario action; per-execution owner approval; leases, retries, kill switch, audit and competing restricted-role background processes verified | TESTED |
| VLT-030 | Blueprint pp. 6, 49, 62, 137 | Admin tools record actor, reason, entity and state changes | Administration | Separate operator-provisioned platform_admin and platform_reviewer roles; purpose-scoped merchant oversight and investigations record actor/role/time/reason/entity/previous/resulting state; unauthorized merchants refused; Chromium and PostgreSQL verified | TESTED |
| VLT-031 | Blueprint pp. 6, 169 | PostgreSQL RLS independently enforces tenant boundaries | Security | PostgreSQL 18 migrations through 0008; restricted login; tenant read/write checks across all current module tables; immutable evidence, rules, graph and forecast records; pooled context reset | TESTED |
| VLT-032 | Blueprint pp. 6, 168–169 | MFA, rate limits, key rotation, security logging and access reviews | Security | Encrypted TOTP, replay prevention and one-use recovery, scopes/API-key rotation/revocation, durable login/credential rate limits, single-merchant memberships/role enforcement, session listing/revocation and audited access reviews verified through API, Chromium and restricted PostgreSQL | TESTED |
| VLT-033 | Blueprint pp. 3, 6, 42, 151–154 | Data inventory, retention, deletion and privacy roles are documented | Privacy | Complete current table inventory, explicit unapproved retention policy, credential-free allowlisted export, privacy role and audited synthetic customer contact anonymization implemented; broader erasure/export and approved retention schedules remain | PARTIAL |
| VLT-034 | Blueprint pp. 5, 9, 54, 112, 172 | Synthetic seed, reset and persistence recovery are repeatable | Reliability | CLI seed repeated against the local sandbox; reset/migration and validated backup/restore tested in disposable SQLite projects | TESTED |
| VLT-035 | Blueprint pp. 9, 20–29, 41, 143 | Merchant UI connects to real API with responsive checkout/dashboard | Web | All sidebar destinations have supported API workflows and responsive Chromium acceptance; Billing/Identity/Connect/Automate design contexts inspected; remaining high-fidelity Figma translation blocked by Figma Starter tool limit | PARTIAL |
| VLT-036 | Blueprint pp. 4, 9, 20, 65 | Critical financial invariants, tenant security and lifecycle tests run | QA | Combined run: 40 SQLite/API/CLI tests plus 4 PostgreSQL 18 tests under restricted roles; concurrent duplicate creation/capture and refund-limit races preserve one payment, one charge and balanced ledger postings | TESTED |
| VLT-037 | Blueprint pp. 6, 8, 49, 137–139 | Incident, recovery, webhook, dispute and security runbooks exist | Operations | Sandbox runbooks plus executable disposable PostgreSQL backup/restore drill: all table digests match, ledger/refund/Connect invariants and restored RLS verified; no production RPO/RTO or off-site recovery claim | TESTED |
| VLT-038 | Blueprint pp. 3, 6, 9–10 | Legal/partner/security launch gates are explicit and live mode unavailable | Governance | No live path; gates documented as unresolved | PARTIAL |

## Measured completion

Verified completion: 29 / 38 = 76.3%. Only TESTED rows count; partial rows do not. The 2026-12-13 combined run passed 61 tests without skips, including PostgreSQL 18 checks and four real-HTTP standalone clients; without PostgreSQL test URLs, the PostgreSQL-only tests skip. The PostgreSQL suite includes concurrent duplicate payment creation and confirmation plus competing partial refunds, and verifies one charge, the refund ceiling and balanced ledger postings. All eight Alembic migrations were applied from an empty PostgreSQL 18 database; local API tests cover registration, payment capture/refund, checkout, dashboard metrics, read-only assistant, billing invoices/subscriptions, dispute evidence/audit, settlement reconciliation, ledger balance, CSV formula safety and sandbox clock lifecycle. PostgreSQL restricted-role tests cover tenant isolation for payment, billing, dispute, settlement, risk, graph and insight data; immutable history triggers and role policies are also exercised. The CLI synthetic seed was run twice and returned the same succeeded payment; database reset, migration and validated backup/restore were exercised in disposable SQLite projects. PostgreSQL test data stays ignored and local.

## Expanded prototype inventory — CLI and repository workflow

These additions are tracked independently and do not change the fixed 38-item baseline above.

| ID | Requirement | Evidence | Status |
|---|---|---|---|
| CLI-001 | Python console entry point installs as `veltra` | Editable and current-user installs completed | TESTED |
| CLI-002 | Windows command resolves regardless of capitalization | `veltra`, `VELTRA`, and mixed-case commands resolved and ran from `%TEMP%` | TESTED |
| CLI-003 | Project discovery/configuration works without a hardcoded developer path | User config written under `%LOCALAPPDATA%\Veltra`; project found outside workspace | TESTED |
| CLI-004 | Status and diagnostics report live observations | Runtime HTTP health/frontend checks, actual database connectivity, applied-versus-expected migration revision, and PostgreSQL runtime-role/RLS observations; missing/migrated database diagnostics tested | TESTED |
| CLI-005 | API start/stop/restart manage only the Veltra process | Started the actual local API, received `/health` 200 in simulated mode, then stopped the recorded process from `%TEMP%` | TESTED |
| CLI-006 | Open dashboard and inspect/follow service logs | Local dashboard open command verified with URL dispatch; log follow verified against appended service log lines and clean Ctrl+C exit | TESTED |
| CLI-007 | Run automated tests and Alembic migrations from CLI | Current 40-test non-PostgreSQL suite passes; CLI migration and applied-revision status commands were verified | TESTED |
| CLI-008 | Report modules, requirements and implementation progress | `modules` and `progress` render current workspace inventory and status docs | TESTED |
| CLI-009 | Destructive database reset/restore and seed are confirmation-safe | Exact confirmation required; reset/restore create validated backups and were tested in disposable SQLite projects; real synthetic seed run twice returned the same payment | TESTED |
| CLI-010 | Git fetch/status/log are available and push is restricted to authorized destination | Dynamic status/doctor, destination and history checks, permission-aware push path and guarded non-forced push verified against authorized origin; remote `main` hash matched local `c0e759c` | TESTED |

The expanded set contains 48 capabilities (38 original + 10 CLI/workflow items). Nine CLI items are verified (CLI-001 through CLI-003, CLI-005 through CLI-010); VLT-006, VLT-015, VLT-016, VLT-017, VLT-018, VLT-019, VLT-020, VLT-021, VLT-022, VLT-023, VLT-024, VLT-025, VLT-031, VLT-034 and VLT-036 are also verified. The measured completion is 38 / 48 = 79.2%; the original 38-item inventory is 29 / 38 = 76.3%. The global installer modifies only user-level PATH and configuration. The authorized public repository received the local history through the guarded push workflow, and remote `main` matched the verified local commit.


## Account Access Acceptance Mapping - 2026-12-14

| Acceptance | Implementation | Verification |
|---|---|---|
| Separate sign-in/registration | `access.html`, `access.js`; no registration fields in sign-in | `test_access_browser.py` at seven sizes |
| Registration validation/retry | `RegisterIn`, atomic register transaction; generic conflict guidance | `test_access.py`, PostgreSQL concurrent-registration test |
| Conditional MFA/recovery | Existing login verifies password and factors on every attempt; post-password MFA header | `test_access.py`, `test_security_settings.py`, browser MFA journey |
| Enrollment | Existing setup/enable endpoints; one-time setup view and explicit recovery-code download | `test_access_browser.py`, operations browser regression |
| Merchant orientation | `/v1/onboarding`, migration 0015; owner-only progression and optional skip | API persistence/role tests, browser refresh, restricted PostgreSQL RLS |
| Session/role isolation | Existing session checks, shared browser guard, server logout | Existing session/security/RLS suites, access browser expiry and logout |
| Previous schema upgrade | New migration leaves existing merchant records intact | `test_access_migration.py` |
| Password reset/email verification | Unavailable; no approved delivery provider | No reset-success claims or Forgot Password control |

Full state/endpoint/security mapping is in [AUTHENTICATION_FLOW.md](AUTHENTICATION_FLOW.md).


## Guided Payment Demo UI - 2026-12-15

| Acceptance | Source And Evidence |
|---|---|
| Supplied patch, guarded installation, backups and repeatability | `veltra_payment_demo_ui_patch/`; canonical `scripts/apply_payment_demo_ui.py`; `test_payment_demo_installer.py` |
| Session gating, expiry, return destination, price validation and keyboard interaction | `payment-demo.js`, `access.js`; `test_platform_fees_browser.py` |
| Actual capture, fee split, receipt, merchant detail and authorized revenue | Existing checkout/Connect APIs; seven-size Chromium acceptance |
| Per-payment ledger and cumulative refund evidence | `platform_fees.py`; `test_payment_demo_reporting.py` |
| Restricted PostgreSQL browser payment, post-payout partial and remaining refund | `test_payment_demo_postgres_browser.py` plus existing concurrent Connect/refund suites |
| Live processing and commercial approvals | Disabled; approved operating model, partners, security/regulatory review and operational readiness remain external dependencies |


## Payment Links Management ? 2026-12-16

Payment Links acceptance maps to `tests/test_payment_links.py` (creation/replay/conflict, tenant ownership, amount/expiry/session validation, lifecycle/history, search/pagination and intelligence), `test_payment_links_postgres.py` (restricted-role creation and disable/capture races), `test_payment_links_browser.py` (seven widths, sign-in return, public checkout/copy, fees, disable, expired session, XSS, actual pagination and lost-response/reload replay), and `test_payment_links_postgres_browser.py` (restricted PostgreSQL merchant/customer browser journey). Existing platform-fee, refund, Connect, reconciliation and RLS acceptance remains in the full suite.


## Synthetic Payment Methods - December 16, 2026

Separate extension inventory; original fixed inventory above is unchanged.

| Requirement | Implementation | Verification |
|---|---|---|
| Method capabilities, eligibility, settings | payment_methods.py and payment-methods UI | test_payment_methods.py, test_payment_methods_browser.py |
| Six functional flows and retry recovery | start/perform/receive, unified checkout | per-method API and seven-width Chromium matrix |
| Authentication and manual capture | separate attempt state fields and actions | challenge/expiry tests, PostgreSQL concurrent capture |
| Authenticated durable inbox | HMAC/timestamp/schema/ownership/mapping/deduplication | malicious, mismatch, duplicate, late, conflict, restart and PostgreSQL races |
| Shared fee and balanced ledger | existing platform_fees/Connect services | PHP 1000/20/980 per-method assertions and refund compensation |
| Method-specific refunds/disputes | capability checks, pending/failed refunds | test_payment_methods_extended.py plus existing dispute/refund suites |
| Consent and recurring | scoped synthetic saved references, opt-in binding | renewal integration test and existing billing suite |
| Reporting and intelligence | method report, recorded-cause answers | API report/knowledge assertions |
| Migration and tenant isolation | 0018/0019 forced RLS and unique operation indexes | historical upgrade, restricted-role/pool, concurrency tests |

Architecture diagrams, pseudocode and API contracts: PAYMENT_METHODS_ARCHITECTURE.md. Public source research: STRIPE_REFERENCE_AND_VELTRA_MAPPING.md.


## Core Infrastructure Hardening - December 17, 2026

This is a separate infrastructure extension, not a promotion of the original fixed capability inventory. Automatic inbox recovery, leases/retries/dead letters, financial auditing, local lifecycle, restricted concurrency/crash recovery, scoped diagnostics and delayed-confirmation browser checks are mapped in [Inbox Worker Operations](INBOX_WORKER_OPERATIONS.md) and [Test Results](TEST_RESULTS.md). Commercial/reliability production gates remain open.

## December 17, 2026 coverage continuation

The original 38 and expanded 48 requirement inventories in this document remain fixed: **35/38 and 45/48 TESTED**. VLT-033, VLT-035 and VLT-038 are not promoted. New runtime, adapter, privacy and encrypted recovery slices are separately tracked in [VELTRA_FULL_SYSTEM_COVERAGE.md](VELTRA_FULL_SYSTEM_COVERAGE.md) and its machine-readable matrix. Their tests do not substitute for full privacy/UI/commercial acceptance or external approvals. Live processing remains disabled.

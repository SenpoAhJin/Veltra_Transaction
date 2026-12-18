## Security And Recovery Update - December 18, 2026

Current bounded delivery and remaining acceptance are in [VELTRA_SECURITY_AND_RECOVERY_DELIVERY_REPORT.md](VELTRA_SECURITY_AND_RECOVERY_DELIVERY_REPORT.md). Migration head is `0021_account_challenges`. Local persistent MFA custody/activation, synthetic password recovery and email verification, bounded expiring privacy export pages, additional worker drift/password checks and native browser zoom observations extend the previous milestone. Earlier statements that all recovery is unavailable or rotation is only in memory are historical. Production email/KMS/cookie transport, independent reviews and live rails remain unapproved. VLT-033, VLT-035 and VLT-038 remain PARTIAL; fixed inventories stay 35/38 and 45/48. Exact executed results belong to TEST_RESULTS.md; focused and full totals overlap.

## Business Workflow Update — December 18, 2026

Current scope and evidence are in [the business workflow delivery report](VELTRA_BUSINESS_WORKFLOW_DELIVERY_REPORT.md), [the UI audit](VELTRA_FULL_UI_AUDIT.md), [the financial language standard](VELTRA_FINANCIAL_LANGUAGE_STANDARD.md), [the merchant workflow guide](VELTRA_MERCHANT_WORKFLOW_GUIDE.md) and [the official Stripe/BSP reference](STRIPE_BUSINESS_WORKFLOW_REFERENCE.md). Registered UI routes are also inventoried in VELTRA_FULL_UI_AUDIT.json using `python scripts/audit_business_ui.py` without database-row access.

Implemented: guided derivative test-settlement generation, bounded CSV parsing/column mapping/preview/confirmation, actual comparison summaries and investigation differences; collapsed compatible JSON import; shared exact PHP conversion across payments, links/demo, disputes, billing, Connect and automation; separate hosted customer collection and fixed-outcome simulation; controlled synthetic verification examples/capture explanations; method-filtered disputes with internal references; educational read-only English/Tagalog/Taglish answers; contextual assistance and progressive disclosure. No payment infrastructure, migration, ledger policy, live-payment setting or real identity collection was introduced.

Restricted PostgreSQL verification passed 70 tests on a disposable PostgreSQL 18 cluster. Final full-suite, browser, GitHub and screenshot evidence are recorded in the delivery report and TEST_RESULTS.md; dated historical counts elsewhere are not this run's result. Figma metadata was accessible, but new screenshots hit the Starter-plan tool limit. VLT-035 remains PARTIAL. Complete role/state visual coverage, independent accessibility/design acceptance, remaining technical seller/rule workflows and broader language coverage remain open. Commercial release and real rails remain disabled.

Current engineering checkpoint (December 17, 2026): foreground API/worker supervision, conservative worker-aware readiness, separate private staging configuration, expanded synthetic provider contracts, privacy requests/holds/retention dry runs, encrypted disposable recovery and a bounded capacity probe are implemented. See [full coverage](VELTRA_FULL_SYSTEM_COVERAGE.md), [deployment](DEPLOYMENT_RELIABILITY.md), [privacy](PRIVACY_ENGINEERING.md), [recovery](ENCRYPTED_RECOVERY_AND_CAPACITY.md) and the [delivery report](VELTRA_COMPLETE_ENGINEERING_DELIVERY_REPORT.md) for exact verification and open engineering/approval gates. Current schema is `0020_inbox_worker`; fixed counts remain 35/38 and 45/48. Live processing remains unavailable. Dated checkpoints below retain historical evidence and may contain superseded migration heads or limitations.

Latest branding update: approved original Canva PDF objects now supply the shared application logo and favicon. See PAYMENT_LINKS.md for verified provenance and TEST_RESULTS.md for test evidence. Live payments remain disabled.

Intelligent workspace (2026-12-14): the supplied dashboard patch is integrated; `/ask` and `/v1/search` now use read-only, merchant-scoped database tools. See [INTELLIGENT_WORKSPACE.md](INTELLIGENT_WORKSPACE.md) for contracts, evidence, separate acceptance inventory and limitations. Live payments remain disabled.

Latest integration: the supplied operations patch is integrated. See [INTEGRATION_REPORT.md](INTEGRATION_REPORT.md) for verified routes, API/browser/PostgreSQL/recovery evidence and remaining gaps. Run `python -m alembic upgrade head` before using the updated application. `veltra security init` initializes local encrypted-MFA key custody without displaying the key. `veltra worker automate run <merchant-uuid>` runs approved non-financial scenario automation using the restricted API database connection. Live payment processing remains disabled.

# Veltra sandbox

Veltra is a financial infrastructure company. This repository contains its sandbox implementation: it does not connect to a payment processor, hold funds, or perform live financial operations.

## Run locally

1. Create and activate a virtual environment with Python 3.11 or 3.12.
2. Install dependencies: `python -m pip install -r requirements-dev.txt`.
3. Apply the database migration: `python -m alembic upgrade head`.
4. Start the API: `python -m uvicorn backend.app:app --reload`.
5. Open `http://127.0.0.1:8000/` for the local merchant console and `/docs` for OpenAPI.

The local default is SQLite so the prototype can run without PostgreSQL or Docker. For PostgreSQL, configure an administrative migration URL and apply migrations through the current head. Run `psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f scripts/postgres_roles.sql` as the database owner, provision separate LOGIN identities, grant `veltra_runtime` to the API login and `veltra_worker` to the worker login, then use the API login in `DATABASE_URL` and the worker login in `WORKER_DATABASE_URL`. RLS and tenant context were tested on PostgreSQL 18; this does not constitute production security approval. `requirements.lock.txt` captures the verified dependency set.

Do not use synthetic records or SQLite for deployment. Live mode is intentionally unavailable.

## Veltra CLI on Windows

From PowerShell, install the current workspace for the current user:

```powershell
.\scripts\install-veltra.ps1
```

Open a new PowerShell or Command Prompt window, then run `veltra --help`. The command is available from any directory, discovers this workspace from user configuration, and is case-insensitive on Windows. The installer changes only the current user's PATH and `%LOCALAPPDATA%\Veltra\config.json`; it does not require administrator rights or change the PowerShell execution policy. It uses text launchers because application control blocked the generated Python executable in the current environment.

Useful commands include `veltra`, `veltra status`, `veltra doctor`, `veltra start`, `veltra stop`, `veltra open`, `veltra logs`, `veltra db migrate`, `veltra test`, `veltra worker once`, `veltra worker run`, `veltra modules`, `veltra progress`, and `veltra git doctor`. `veltra config set-project <path>` registers another workspace. The default project is sandbox-only and binds the API to loopback.

SQLite database backup/restore/reset and synthetic seeding are available with safeguards. The `/billing` sandbox console supports catalog products/prices, invoice creation/payment, subscriptions and advancing the simulated billing clock. Dispute evidence workflows and synthetic settlement reconciliation are included; they do not connect to processors or ingest a real provider file. Graph exploration, deterministic risk rules/reviews, and scenario-only financial forecasts are also available through the API. Synthetic identity submission/review and capture restrictions are available at `/identity`; this module remains partial. Connect, approved non-financial Automate, role-separated administrative oversight, security settings and synthetic privacy workflows are available with documented sandbox bounds. `veltra git push` checks that the destination is the authorized repository, verifies write access where GitHub CLI is available, and reports actual push and remote verification results. Repository access is checked at runtime; the authorized owner account successfully pushed the current milestones. On Linux and macOS use the lowercase command name; executable lookup is case-sensitive there.

## Included slice

- Merchant registration and password login with bearer sessions.
- Merchant scoped customers and payment intents.
- Reusable merchant-created, single-use hosted sandbox payment links.
- Deterministic payment simulator, idempotent creation/confirmation, and captured/declined outcomes.
- Balanced ledger posting on simulated capture (append-only at the API layer; database enforcement remains unfinished).
- Transactional outbox with a separate durable webhook worker, HMAC-signed requests, retry scheduling, delivery history, dead-letter state and authorized replay. Delivery is at-least-once; receivers should deduplicate on the stable `Veltra-Event-Id`.
- Sandbox products, PHP prices, invoice snapshots, line items, retryable simulated payment attempts, monthly/yearly subscriptions and merchant-scoped sandbox clock renewals.
- Dispute evidence workflows and JSON settlement batch reconciliation against captured sandbox payments and refunds.
- Versioned deterministic amount/velocity risk rules, a human review queue, evidence-backed customer/payment graph links, and deterministic financial forecast snapshots with explicit uncertainty.
- Partial refunds with refundable-balance checks and balancing ledger entries.
- Database-derived dashboard totals and a simple responsive merchant console.
- Read-only, merchant-scoped financial assistant with query provenance (no LLM or generated SQL).

Run `veltra db migrate` before `veltra worker run`. Use `veltra worker once` for a single poll/attempt. Webhook destinations are limited to HTTP loopback addresses; redirects are disabled. See `DEVELOPER_GUIDE.md` and `examples/` for executed Python, JavaScript, TypeScript and PowerShell integration clients, and `OPERATIONAL_RUNBOOKS.md` for sandbox recovery procedures. See `CLI_GUIDE.md`, `TEST_RESULTS.md`, `IMPLEMENTATION_STATUS.md`, `REQUIREMENTS_TRACEABILITY.md`, and `KNOWN_LIMITATIONS.md` for verified scope and limitations.

GitHub Actions runs the locked Python suite against PostgreSQL 18 with restricted API and worker roles, plus a Windows CLI smoke test. It has read-only repository permissions and does not deploy.

## Secure Integration Configuration

See [INTEGRATIONS.md](INTEGRATIONS.md) for the server-only configuration loader and platform-admin Integration Status panel. Ask Veltra remains deterministic and reports its intent and external-data-sharing state. External calls and live payments are disabled.


## Account Access And Merchant Orientation

Open `/access` for Welcome, Sign In, Create Account, MFA verification/recovery,
and authenticated MFA enrollment. Registration creates a merchant-owned sandbox
workspace; optional orientation persists across sessions and devices. Existing
merchant sessions and bearer API/CLI clients remain compatible. Apply
`python -m alembic upgrade head` before starting this version (head:
`0016_platform_fees`). See [AUTHENTICATION_FLOW.md](AUTHENTICATION_FLOW.md)
for the blueprint mapping, guarded transitions, security boundaries and tests.
Email password reset and email verification are unavailable. Live payments remain disabled.

## Automatic Sandbox Fees

Hosted checkout now snapshots a configurable 2% merchant-paid platform fee and records balanced Connect allocations on successful capture. Open /payment-demo or Run Payment Demo in navigation. Apply Alembic through 0016_platform_fees first. See [SANDBOX_PLATFORM_FEES.md](SANDBOX_PLATFORM_FEES.md) for policy, reports, refunds and verification. Live processing remains disabled.


## Guided Payment Demo UI - 2026-12-15

Open `/payment-demo` for the three-stage guided sandbox: Prepare Checkout, Complete Test Payment, Review Payment Results. Prices are entered in PHP and converted to integer centavos. Sign-in returns to the demo without bypassing MFA. The initial 2% preview is illustrative; saved capture/allocation records determine actual results. `veltra preview mobile`, `desktop`, and `responsive` now open this route. See INTEGRATION_REPORT.md for patch installation and verification evidence.


## Payment Links Management ? 2026-12-16

Payment Links is available at `/payment-links` under Money. Sign in, enter PHP pesos and a description, optionally set an expiry, create/copy a customer checkout URL, and inspect its payment. The server keeps integer centavos and the existing 2% capture policy. Apply `python -m alembic upgrade head` (0017) before starting. See PAYMENT_LINKS.md for lifecycle, API compatibility and limitations.


## Natural-Language Presentation Update - 2026-12-16

Payment-link expiration presets, Philippine Time formatting, immediate creation feedback, readable checkout receipts and selected workspace labels are implemented. Exact IDs remain available in authorized details; accounting and live-payment settings are unchanged. See [PAYMENT_LINKS.md](PAYMENT_LINKS.md) for behavior, verification evidence and limitations. Approved logo/favicon integration is blocked: no ZIP or production export was found in the recursive workspace search; existing Canva board previews are unsuitable. The current wordmark remains. Broader copy review and full branding acceptance remain pending.


Follow-up review (2026-12-16): repeated the hidden/nested asset search and inspected all five 596 x 336 Canva board previews. No production logo export or archive exists locally; approved logo/favicon installation remains blocked. Development continued with readable Billing, Connect, Automation, Security, Privacy and risk summaries, explicit technical disclosures, date-boundary fixes and pending-checkout guidance. See PAYMENT_LINKS.md for exact asset evidence and remaining limits, and TEST_RESULTS.md for executed verification. Live processing remains disabled.


Original Canva PDF integration (2026-12-16) supersedes the earlier logo blocker: the subsequently supplied `Veltra Logo Design Board.pdf` identifies approved Canva design `DAHdqwy3ht0` and contains original transparent monograms plus native wordmark glyphs. Those objects now provide the shared light/dark application logos, receipt branding, app icon and favicon. No preview crop, tracing, replacement font or bitmap upscaling was used. See PAYMENT_LINKS.md and `backend/ui/brand/manifest.json` for provenance, UI coverage, extraction method and source-resolution limits. Live processing remains disabled.


## Human-Readable Financial UI - December 16, 2026

Extended the existing VeltraUI presentation layer for recorded fees, refunds, settlements, customers, chronological events, safer errors and exact integer-centavo formatting. Reorganized Payment Details; improved demo, receipt reference copying, assistant supporting evidence, invoice failures, reconciliation feedback, payment-link search and natural paragraph capitalization. Technical records remain accessible through existing authorized APIs/disclosures. Approved logo assets, financial state machines and live-payment settings are unchanged. See [HUMAN_READABLE_UI_AUDIT.md](HUMAN_READABLE_UI_AUDIT.md) for scope, evidence and remaining limits, and TEST_RESULTS.md for executed totals.


## Synthetic Payment Methods - December 16, 2026

Hosted checkout now offers six functional synthetic methods: card, e-wallet, non-payable QR reference, bank transfer, virtual account and bank redirect. Open `/payment-methods` for owner-controlled simulator settings. Merchant payment details support attempt actions and manual capture. Live providers remain disabled. Apply `python -m alembic upgrade head` before restarting the server. Existing mobile preview behavior is preserved.

See [Payment Methods Architecture](PAYMENT_METHODS_ARCHITECTURE.md) for the separate new inventory, APIs, diagrams and pseudocode; [Reference Mapping](STRIPE_REFERENCE_AND_VELTRA_MAPPING.md) records public source research.


## Core Infrastructure Hardening - December 17, 2026

Automatic inbox recovery is implemented in migration `0020_inbox_worker`. `veltra start` manages the local API plus a separate inbox worker; PostgreSQL requires explicit `VELTRA_INBOX_MERCHANT_IDS` and a restricted runtime login. Use `veltra worker inbox once|run|status <merchant-uuid>` and `retry <merchant-uuid> <inbox-uuid>`. Existing outbound worker commands retain their semantics. `/health/runtime` exposes import-time revision/source-digest evidence; owner-only operational APIs provide queue and read-only integrity observations. See [Inbox Worker Operations](INBOX_WORKER_OPERATIONS.md) for leases, retry/replay, deferred signed ingestion, diagnostics and deployment limits. Live processing remains unavailable.

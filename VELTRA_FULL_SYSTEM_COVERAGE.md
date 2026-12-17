## Business Workflow Update — December 18, 2026

Current scope and evidence are in [the business workflow delivery report](VELTRA_BUSINESS_WORKFLOW_DELIVERY_REPORT.md), [the UI audit](VELTRA_FULL_UI_AUDIT.md), [the financial language standard](VELTRA_FINANCIAL_LANGUAGE_STANDARD.md), [the merchant workflow guide](VELTRA_MERCHANT_WORKFLOW_GUIDE.md) and [the official Stripe/BSP reference](STRIPE_BUSINESS_WORKFLOW_REFERENCE.md). Registered UI routes are also inventoried in VELTRA_FULL_UI_AUDIT.json using `python scripts/audit_business_ui.py` without database-row access.

Implemented: guided derivative test-settlement generation, bounded CSV parsing/column mapping/preview/confirmation, actual comparison summaries and investigation differences; collapsed compatible JSON import; shared exact PHP conversion across payments, links/demo, disputes, billing, Connect and automation; separate hosted customer collection and fixed-outcome simulation; controlled synthetic verification examples/capture explanations; method-filtered disputes with internal references; educational read-only English/Tagalog/Taglish answers; contextual assistance and progressive disclosure. No payment infrastructure, migration, ledger policy, live-payment setting or real identity collection was introduced.

Restricted PostgreSQL verification passed 70 tests on a disposable PostgreSQL 18 cluster. Final full-suite, browser, GitHub and screenshot evidence are recorded in the delivery report and TEST_RESULTS.md; dated historical counts elsewhere are not this run's result. Figma metadata was accessible, but new screenshots hit the Starter-plan tool limit. VLT-035 remains PARTIAL. Complete role/state visual coverage, independent accessibility/design acceptance, remaining technical seller/rule workflows and broader language coverage remain open. Commercial release and real rails remain disabled.

# Veltra full system coverage

As of December 17, 2026, Philippine Time. This is a separate engineering map; it does not replace the fixed inventories: **35/38 original and 45/48 expanded**. VLT-033, VLT-035 and VLT-038 remain open. No aggregate percentage is inferred from the new rows.

Every row has purpose, implementation, missing behavior, dependencies, risk, effort, acceptance, evidence, status, commit and external approval fields in [the machine-readable matrix](VELTRA_FULL_SYSTEM_COVERAGE.json). Effort S/M/L is relative planning scope, not a delivery estimate. TESTED means the stated implemented slice has executed evidence; its explicitly listed broader gaps remain open. NOT_STARTED rows may include existing behavior while identifying additional unimplemented acceptance coverage. No scope has been deferred by approval.

[Code-derived inventory](ENGINEERING_INVENTORY.json) lists all 156 registered routes, 53 ORM tables with columns/foreign keys, active backend modules, worker entrypoints, migrations and CI workflows. It reads no database records or credentials. Table-level classification is preliminary; column sensitivity and accountable data owners require review.

| ID | Subsystem | Status | Evidence | Commit | Next action |
|---|---|---|---|---|---|
| ENG-001 | Runtime | TESTED | tests/test_service_runtime.py; tests/test_service_postgres.py | 0b4dcbf | OS reboot evidence |
| ENG-002 | Deployment | TESTED | compose.staging.yml; scripts/deployment_smoke.py; Actions run 50035478137 | ed5a215; 999e2ad | Host reboot, retained rollout/rollback drill and multi-host operations |
| ENG-003 | Health | TESTED | tests/test_service_runtime.py | 0b4dcbf | Fleet/multi-host readiness and external probes |
| ENG-004 | Inbox identity | NOT_STARTED | backend/inbox_worker.py; backend/service_worker.py | 6471681 | Dedicated narrower inbox role and grant migration |
| ENG-005 | Provider contracts | TESTED | tests/test_provider_contracts.py | 251cf18 | Provider-version wire format integration |
| ENG-006 | Provider test access | BLOCKED_EXTERNAL | PROVIDER_TEST_READINESS.md | 251cf18 | Authorized account, secrets and provider-specific test implementation |
| ENG-007 | Financial correctness | NOT_STARTED | tests/test_postgres_concurrency.py; tests/test_inbox_worker_postgres.py | 6471681 | Complete requested additional race matrix |
| ENG-008 | Recovery | TESTED | scripts/postgres_recovery_drill.py | 6471681 | Encrypted artifact/storage adapters and measured recovery package |
| ENG-009 | Key custody | NOT_STARTED | veltra/key_custody.py; tests/test_backup_artifacts.py | ed5a215 | Production store adapter, durable key custody, MFA runtime rotation integration and audit |
| ENG-010 | Off-site backup | BLOCKED_EXTERNAL | scripts/postgres_recovery_drill.py; veltra/backup_artifacts.py | ed5a215 | Approved off-site storage adapter activation and durable independent key recovery |
| ENG-011 | Data inventory | IMPLEMENTED_UNVERIFIED | ENGINEERING_INVENTORY.json; tests/test_privacy_engineering.py | 4e5476d | Column-level sensitivity and confirmed accountable owners/legal roles |
| ENG-012 | Privacy requests | TESTED | tests/test_privacy_engineering.py | 4e5476d | Real subject authority verification, complete statutory export and case deadlines |
| ENG-013 | Privacy holds | TESTED | tests/test_privacy_engineering.py | 4e5476d | Dedicated PostgreSQL concurrency/hold negative tests and broader hold categories |
| ENG-014 | Retention | TESTED | tests/test_privacy_engineering.py | 4e5476d | Approved nonfinancial cleanup and complete retention categories |
| ENG-015 | Merchant export | NOT_STARTED | backend/governance_api.py | 6471681 | Streaming/paginated complete merchant export and artifact authorization |
| ENG-016 | Session transport | NOT_STARTED | SECURITY.md; tests/test_auth_sessions.py | 6471681 | Reviewed HttpOnly cookie transport, CSRF/origin controls and compatibility plan |
| ENG-017 | Security assessment | NOT_STARTED | tests/test_security_settings.py; tests/test_postgres_rls.py | 6471681 | Expanded attack matrix and independent assessment |
| ENG-018 | Account recovery | NOT_STARTED | AUTHENTICATION_FLOW.md | 6471681 | Password recovery/email verification token lifecycles and local fake delivery |
| ENG-019 | UI routes | NOT_STARTED | ENGINEERING_INVENTORY.json; HUMAN_READABLE_UI_AUDIT.md | 6471681 | Complete route-by-role/state acceptance matrix including new privacy controls |
| ENG-020 | Accessibility | NOT_STARTED | HUMAN_READABLE_UI_AUDIT.md | 6471681 | Full keyboard/dialog/contrast/zoom/screen-reader coverage |
| ENG-021 | Localization | NOT_STARTED | backend/intelligence_api.py; tests/test_natural_answers.py | 6471681 | Reviewed language catalog and all priority explanation flows |
| ENG-022 | Intelligence | NOT_STARTED | tests/test_intelligence.py; INTELLIGENT_WORKSPACE.md | 6471681 | Remaining billing/settlement/operational explanation intent coverage |
| ENG-023 | Billing edge cases | NOT_STARTED | tests/test_billing.py; tests/test_payment_methods_postgres.py | 6471681 | Requested remaining renewal/cancel/invoice race matrix |
| ENG-024 | Billing extensions | NOT_STARTED | backend/billing.py; backend/billing_api.py | 6471681 | Proration, credit notes, schedule changes, expiration and notification contracts |
| ENG-025 | Connect edge cases | NOT_STARTED | tests/test_connect_postgres.py; tests/test_platform_fees_postgres.py | 6471681 | Complete restriction/multi-account/refund-payout race review |
| ENG-026 | Automation operations | NOT_STARTED | tests/test_automation.py; tests/test_automation_postgres.py | 6471681 | Complete policy-role/state/failure coverage and broader runbook validation |
| ENG-027 | Observability | NOT_STARTED | backend/operations_api.py; backend/diagnostics.py | 6471681 | Complete latency/auth/billing metrics and alert adapter/local sinks |
| ENG-028 | Search and pagination | NOT_STARTED | ENGINEERING_INVENTORY.json; backend/intelligence_api.py | 6471681 | Indexed deterministic cursors for remaining lists and bounded aggregates |
| ENG-029 | Capacity | TESTED | scripts/capacity_probe.py; ENCRYPTED_RECOVERY_AND_CAPACITY.md | ed5a215 | Billing throughput, network latency, sustained contention/recovery and large-data index measurements |
| ENG-030 | Developer experience | NOT_STARTED | tests/test_integration_clients.py; DEVELOPER_GUIDE.md | 6471681 | Complete cursor/rate/version/migration/error examples and packaged-SDK decision |
| ENG-031 | CI | IMPLEMENTED_UNVERIFIED |  .github/workflows/ci.yml | 0b4dcbf | Dedicated static/secret/link validation jobs and required-check governance |
| ENG-032 | Acceptance journeys | NOT_STARTED | tests/; TEST_RESULTS.md | 6471681 | Map all A-J acceptance steps and every listed role/state to evidence |
| ENG-033 | Architecture evidence | NOT_STARTED | ARCHITECTURE.md; ENGINEERING_INVENTORY.json | 6471681 | Full requested diagram inventory and exact schema ERD refresh |
| ENG-034 | Commercial package | BLOCKED_EXTERNAL | COMMERCIAL_RELEASE_READINESS.md | documentation commit | Actual named decisions, contracts, assessments and evidence |
| ENG-035 | Encrypted recovery | TESTED | tests/test_backup_artifacts.py; scripts/postgres_recovery_drill.py | ed5a215 | Durable off-site storage and independent real key backup remain separate gates |
| ENG-036 | Rotation preparation | TESTED | tests/test_backup_artifacts.py | ed5a215 | Persistence, actual user-key activation and operational audit are outside this tested preparation slice |

## Current priority

Retain passing private deployment smoke and complete retained rollout/rollback operations, then implement the dedicated inbox permission matrix, durable recovery/key custody and the remaining financial concurrency cases. Continue with privacy PostgreSQL/state coverage, complete UI/accessibility/language work, bounded reporting/cursors and expanded measured capacity. External provider/commercial gates remain independent blockers; they do not justify marking feasible engineering work complete.

## Historical documentation

README, IMPLEMENTATION_STATUS, TEST_RESULTS, PAYMENT_METHODS_DELIVERY_REPORT and INTEGRATION_REPORT contain dated historical checkpoints. Earlier 0014/0016/0019 migration heads, missing inbox worker/logo claims and old test totals are superseded by later sections and current code. Current migration head remains 0020_inbox_worker. No financial records were reset or existing milestones rebuilt. The original untracked logo PDF is preserved. See VELTRA_COMPLETE_ENGINEERING_DELIVERY_REPORT.md for actual final verification and delivery boundaries.

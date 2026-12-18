# Veltra full system coverage

As of December 18, 2026, Philippine Time. This is a separate engineering map; it does not replace the fixed inventories: **35/38 original and 45/48 expanded**. VLT-033, VLT-035 and VLT-038 remain open. No aggregate percentage is inferred from the new rows.

Every row has purpose, implementation, missing behavior, dependencies, risk, effort, acceptance, evidence, status, commit and external approval fields in [the machine-readable matrix](VELTRA_FULL_SYSTEM_COVERAGE.json). Effort S/M/L is relative planning scope, not a delivery estimate. TESTED means the stated implemented slice has executed evidence; its explicitly listed broader gaps remain open. NOT_STARTED rows may include existing behavior while identifying additional unimplemented acceptance coverage. No scope has been deferred by approval.

[Code-derived inventory](ENGINEERING_INVENTORY.json) lists all 157 registered routes, 53 ORM tables with columns/foreign keys, active backend modules, worker entrypoints, migrations and CI workflows. It reads no database records or credentials. Table-level classification is preliminary; column sensitivity and accountable data owners require review.

| ID | Subsystem | Status | Evidence | Commit | Next action |
|---|---|---|---|---|---|
| ENG-001 | Runtime | TESTED | tests/test_service_runtime.py; tests/test_service_postgres.py | 0b4dcbf | OS reboot evidence |
| ENG-002 | Deployment | TESTED | compose.staging.yml; scripts/deployment_smoke.py; Actions run 50035478137 | ed5a215; 999e2ad | Host reboot, retained rollout/rollback drill and multi-host operations |
| ENG-003 | Health | TESTED | tests/test_service_runtime.py | 0b4dcbf | Fleet/multi-host readiness and external probes |
| ENG-004 | Inbox identity | TESTED | scripts/postgres_inbox_role.sql; tests/test_merchant_acceptance_postgres.py | merchant acceptance delivery | Deployment activation, independent privilege assessment and ongoing grant drift review |
| ENG-005 | Provider contracts | TESTED | tests/test_provider_contracts.py | 251cf18 | Provider-version wire format integration |
| ENG-006 | Provider test access | BLOCKED_EXTERNAL | PROVIDER_TEST_READINESS.md | 251cf18 | Authorized account, secrets and provider-specific test implementation |
| ENG-007 | Financial correctness | TESTED | tests/test_merchant_acceptance_postgres.py; tests/test_inbox_worker_postgres.py; tests/test_payment_methods_postgres.py | merchant acceptance delivery | Broader deterministic interleavings and simultaneous mixed financial stress beyond exercised cases |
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
| ENG-019 | UI routes | IMPLEMENTED_UNVERIFIED | tests/test_merchant_acceptance_browser.py; tests/test_operations_browser.py | merchant acceptance delivery | Exhaustive route-by-role-by-state matrix and independent visual acceptance remain open |
| ENG-020 | Accessibility | IMPLEMENTED_UNVERIFIED | tests/test_merchant_acceptance_browser.py; .artifacts/merchant-acceptance/accessibility-observations.json | merchant acceptance delivery | Actual browser 200/400 percent zoom, manual screen-reader, complex-background contrast and exhaustive populated-state acceptance |
| ENG-021 | Localization | IMPLEMENTED_UNVERIFIED | backend/ui/navigation.js; tests/test_merchant_acceptance_browser.py; tests/test_natural_answers.py | merchant acceptance delivery | Complete contextual message-state localization and independent native-language/product review |
| ENG-022 | Intelligence | NOT_STARTED | tests/test_intelligence.py; INTELLIGENT_WORKSPACE.md | 6471681 | Remaining billing/settlement/operational explanation intent coverage |
| ENG-023 | Billing edge cases | TESTED | backend/billing_api.py; tests/test_merchant_acceptance_postgres.py | merchant acceptance delivery | Larger repeated renewal/retry interleavings and measured sustained billing load |
| ENG-024 | Billing extensions | NOT_STARTED | backend/billing.py; backend/billing_api.py | 6471681 | Proration, credit notes, schedule changes, expiration and notification contracts |
| ENG-025 | Connect edge cases | TESTED | tests/test_merchant_acceptance_postgres.py; tests/test_connect_postgres.py | merchant acceptance delivery | Broader multi-account interleavings and independent operational review |
| ENG-026 | Automation operations | IMPLEMENTED_UNVERIFIED | backend/ui/operations.js; tests/test_operations_browser.py | merchant acceptance delivery | Complete automation role/failure matrix and larger sustained event volumes |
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

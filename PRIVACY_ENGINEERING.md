# Synthetic privacy engineering

These controls extend the existing owner/privacy-officer APIs. They do not establish statutory compliance, real data-subject identity verification or legally approved retention. VLT-033 remains partial in the fixed inventory.

Requests are persisted as immutable `privacy.request` records in the existing tenant-RLS-protected `governance_audit`. No migration or rewrite of financial history is required. Each state records actor, role, reason and the preceding/resulting state. Customer row locks serialize hold changes and request fulfillment. Credential proof uses the existing password and configured MFA verification. Synthetic evidence references must start with `syn_`; the service does not accept identity documents as proof. A qualified real-world identity/authority process is still required.

| API | Behavior |
|---|---|
| `POST /v1/privacy/requests` | Create `customer_export` or `contact_anonymization` for a tenant-owned customer; starts `pending_verification` |
| `GET /v1/privacy/requests/{id}` | Read the merchant-scoped latest request state |
| `POST /v1/privacy/requests/{id}/verify` | Requires password, configured MFA and synthetic evidence reference; moves to `synthetic_verified` |
| `POST /v1/privacy/requests/{id}/fulfill` | Requires verified state; performs bounded customer summary export or synthetic contact anonymization once |
| `POST /v1/privacy/customers/{id}/holds/enable` | Password/MFA proof and synthetic evidence; retain a contact under hold |
| `POST /v1/privacy/customers/{id}/holds/release` | Password/MFA proof and an audited release reason |
| `GET /v1/privacy/retention/dry-run` | Audited observation only; never deletes or anonymizes records |

The existing `/v1/privacy/customers/{id}/anonymize` endpoint also respects holds. Anonymization replaces contact fields while retaining the customer ID and all linked financial/audit records. Request exports contain one customer's contact details and at most 1,000 linked payment summaries; excess results fail explicitly instead of silently truncating. Other customers, reusable credentials and internal verification documents are excluded. This scoped summary is not represented as a complete statutory access response. Existing merchant-wide allowlist export remains available; its full streaming/bounded export redesign remains open.

The operator-only optional `VELTRA_SYNTHETIC_RETENTION_JSON` accepts exactly `contact_days` (integer 1–36,500) and `approval_reference` (`syn_...`). No default legal duration is supplied. Unconfigured policy is inactive. Configured policy remains **synthetic dry run only**: it finds tenant-owned old contacts, omits already-anonymized records, excludes active holds and returns customer IDs and a proposed verified-request action. It scans at most 1,001 candidates and refuses oversized synchronous work. It cannot enable bulk deletion or financial cleanup. Invalid configuration returns a generic 503 without exposing the value.

Access requires `owner` or `privacy_officer`; other roles inherit the existing denial. Verification authenticates the operator, not the real-world data subject. Export payloads/passwords are excluded from immutable audit state. Synthetic evidence-reference metadata is retained. Retention-policy approval, controller/processor allocation, legal holds authority, broader data-subject scope, retention cleanup categories, statutory response timing and independent privacy assessment remain owner/qualified-review dependencies.

`tests/test_privacy_engineering.py` verifies proof/state gates, repeat fulfillment denial, tenant request isolation, export minimization, both hold-protected anonymization paths, credential classification, inactive policy, configured candidate selection, hold exclusion, no contact mutation during dry run and invalid-policy refusal. Existing governance and security tests remain in regression. New workflow concurrency and restricted PostgreSQL-specific negative tests remain additional coverage work; existing table RLS is preserved, not recertified by SQLite tests.

```mermaid
stateDiagram-v2
  [*] --> pending_verification: tenant-authorized request
  pending_verification --> synthetic_verified: operator password/MFA and synthetic evidence
  synthetic_verified --> fulfilled: export or hold-free contact anonymization
  note right of synthetic_verified
    Active hold prevents contact anonymization.
    Financial and audit records remain immutable.
  end note
```

# Engineering Delivery Sequence

This pack is governance preparation, not an assertion that system feature milestones have been implemented.

1. Verify local-only audit commit (`70681ba`) and restore/merge its accurate content safely. Correct incorrect dates, stale API paths, VLT-033/035 definitions, and privacy semantics before designating it canonical.
2. Apply this governance pack on a feature branch; open a PR and verify CI. Have an owner configure branch rules in GitHub settings after confirming required check names.
3. Billing credit notes: explicit accounting policy, double-entry and idempotency tests, migrations where needed, UI and integration tests.
4. Subscription changes: schedule, cancellation, proration/credit policy only after accounting model review.
5. Cursor pagination: billing/payment/customer/settlement APIs and deterministic indexed queries, compatible UI.
6. Evidence-based merchant reporting and Ask Veltra query coverage with source links.
7. Alert scheduling, de-duplication and safe local delivery; operator workflows.
8. Connect/reconciliation UI completeness, populated accessibility and EN/Tagalog/Taglish acceptance.
9. Restricted PostgreSQL finance/security/load regressions, staging rollback and approved release artifacts.
10. Provider/legal/production security approvals separately; sandbox remains disabled for live funds.

Every stage: issue/requirement → branch → PR → tests → review → merged SHA → CI → changelog/release when warranted.

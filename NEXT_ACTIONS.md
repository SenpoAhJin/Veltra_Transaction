# Next executable work

The application is incomplete. Keep live processing disabled.

1. Finish synthetic identity: purpose-scoped review queue, reviewer case details, requirement-level information requests, additional PostgreSQL review concurrency and browser interaction checks. Concurrent assignment, conflicting decisions and capture/restriction races already pass. VLT-027 stays PARTIAL. Capture enforcement starts when a legacy merchant submits verification; evaluate mandatory onboarding as an explicit compatibility change.
2. Implement connected accounts and balanced allocations with compensating refunds and restricted-role PostgreSQL race tests (VLT-028).
3. Implement governed automation, approvals, leases and kill switch (VLT-029), then broader audited administration (VLT-030).
4. Finish MFA, keys/scopes/rotation, rate limits, membership, access reviews and security logs (VLT-032).
5. Standalone Python/JavaScript/TypeScript/PowerShell integrations are now TESTED (VLT-014). Complete privacy workflows (VLT-033), merchant UI (VLT-035), runtime diagnostics (CLI-004), PostgreSQL recovery drills (VLT-037), and production gate ownership/evidence register (VLT-038).
6. Extend financial concurrency, developer, browser and recovery acceptance. Keep original inventory denominators 38 and 48, and count TESTED rows only.

Use `.venv312/Scripts/python.exe -m pytest -q`. Local disposable PostgreSQL 18 data is under ignored `.pgtest/identity-verification`; port 55433. New migration head is `0009_synthetic_identity`. Apply migrations with the owner, then `scripts/postgres_roles.sql`; ordinary API/worker identities must remain restricted. No production approval is present.

Latest local full suite: 61 passed, no failures or skips, including PostgreSQL restricted-role tests and all four language clients. `veltra progress` derives 29/38 original and 38/48 expanded from the inventory.

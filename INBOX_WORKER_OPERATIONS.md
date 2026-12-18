## Security And Recovery Update - December 18, 2026

Current bounded delivery and remaining acceptance are in [VELTRA_SECURITY_AND_RECOVERY_DELIVERY_REPORT.md](VELTRA_SECURITY_AND_RECOVERY_DELIVERY_REPORT.md). Migration head is `0021_account_challenges`. Local persistent MFA custody/activation, synthetic password recovery and email verification, bounded expiring privacy export pages, additional worker drift/password checks and native browser zoom observations extend the previous milestone. Earlier statements that all recovery is unavailable or rotation is only in memory are historical. Production email/KMS/cookie transport, independent reviews and live rails remain unapproved. VLT-033, VLT-035 and VLT-038 remain PARTIAL; fixed inventories stay 35/38 and 45/48. Exact executed results belong to TEST_RESULTS.md; focused and full totals overlap.

## Optional Dedicated Inbox Login - December 18, 2026

After schema migration and `scripts/postgres_roles.sql`, apply `scripts/postgres_inbox_role.sql` as the database owner. Provision a separate login with no superuser/BYPASSRLS/createdb/createrole privileges and no runtime/outbound group memberships, grant only `veltra_inbox`, and insert its allowed merchant UUIDs in `inbox_worker_assignments` as owner. Do not grant the worker write access to that assignment table. Forced RLS and assignment policies both apply; a forged tenant GUC cannot expand the login's assignment.

Supply `INBOX_DATABASE_URL` privately to both inbox launchers. A private staging `VELTRA_INBOX_ENV_FILE` can replace the previous runtime env file for that service; the existing runtime fallback remains compatible. Set the inbox process's `DATABASE_URL` to its own dedicated connection too, rather than sharing API secrets. The connection pool is cached and normal tenant state remains transaction-local. Startup validates flags, membership, schema head and financial-table ownership. Explicit merchant scopes are still required. No automatic cross-merchant discovery, provider activation or live mode is added.

Necessary capture INSERTs to ledger/outbox/allocation tables remain a trusted backend privilege; updates/deletes of ledger history and irrelevant security/identity-reference reads are denied. Actual activation needs operator assignment, secret provisioning and independent security review. The new restricted-role tests cover all six methods, competing claims, financial integrity and negative privilege/tenant/pool checks. Existing crash/replay and deadlock tests remain separate evidence. See TEST_RESULTS.md and VELTRA_MERCHANT_ACCEPTANCE_DELIVERY_REPORT.md for exact executed scope. Historical architecture below retains the earlier compatible runtime mode.

# Inbox Worker Operations

Verified scope: local synthetic infrastructure, December 17, 2026 (Philippine Time). Live processing is unavailable. This document supersedes earlier statements that automatic inbox recovery is unimplemented.

## Architecture And Transaction Boundaries

Migration `0020_inbox_worker` extends the existing `provider_event_inbox` with attempt/replay counts, retry scheduling, token-owned leases and completion time. It adds forced-tenant-RLS processing history and worker heartbeats. Existing payloads, event keys, hashes and terminal results are preserved. Historical migration 0001 excludes the new tables so fresh PostgreSQL databases create them in dependency order. SQLite legacy migration preservation is tested.

The queue is the existing inbox. Claiming commits a random lease token, a 60-second deadline and a monotonically increasing attempt count. PostgreSQL uses `FOR UPDATE SKIP LOCKED` plus a conditional update; SQLite uses the conditional update. A claim never captures a payment. Processing acquires the existing payment lock before the inbox lock, verifies current ownership and deadline, restores tenant context, checks persisted payload/hash/provider/attempt/payment mapping and calls the existing event processor. Capture, balanced postings, fee allocation, outbound events, completion and processing history commit in one transaction. PostgreSQL processing has a five-second lock timeout and 20-second statement timeout.

Merchant serialization uses `FOR NO KEY UPDATE`. This prevents the foreign-key-lock upgrade deadlock reproduced when different payments for the same merchant capture concurrently, while retaining serialization with identity and fee-policy checks. Payment locks and unique successful-attempt, ledger-operation and allocation constraints remain the financial backstops.

## States And Retry Rules

| State | Eligible Action |
|---|---|
| `pending` | Claim when no future retry deadline exists |
| `leased` | Current token owner processes; an expired lease can be reclaimed |
| `retry_scheduled` | Claim after `next_attempt_at` |
| `processed` | Terminal; includes an unknown provider outcome, which does not imply capture |
| `unmatched` | Terminal reference/amount/currency mismatch; investigate source evidence |
| `ignored` | Terminal late notification; financial history is retained |
| `rejected` | Terminal unsupported authentication bypass; finish the original authentication flow |
| `dead_lettered` | Owner-authorized replay after investigation |

Five processing attempts are allowed. Transient failures roll back financial work and schedule exponential delays of 2, 4, 8 and 16 seconds (the implementation caps backoff at 300 seconds). Schema/mapping/hash errors and HTTP 4xx financial capability refusals dead-letter immediately. HTTP 5xx and database errors retry. Repeated crashes consume the same budget; a further reclaimed claim dead-letters without processing once the budget is exhausted. A worker that loses its token cannot finish an old lease. Database errors also retry in the polling process; ordinary logs retain exception types, never exception messages, payloads or credentials.

## Commands And Deployment

```
veltra worker inbox once <merchant-uuid>
veltra worker inbox run <merchant-uuid>
veltra worker inbox status <merchant-uuid>
veltra worker inbox retry <merchant-uuid> <inbox-uuid>
```

`once` polls one event for that merchant; `run` continues polling. The original `veltra worker once`, `run` and `automate` commands retain their existing outbound/automation semantics. For direct module use, `python -m backend.inbox_worker run <merchant-uuid> --poll-seconds 1` supports intervals from 0.1 to 30 seconds.

`veltra start` starts the API and a separately managed inbox worker; repeated starts reuse verified managed processes. `stop` and `restart` stop only command-line-verified processes and their child trees on Windows. Lifecycle operations use an OS-released file lock and bounded readiness checks. PID metadata and separate API/inbox logs live under the existing local Veltra runtime directory. This is a local development launcher, not an OS service or automatic machine-reboot supervisor.

SQLite local startup discovers synthetic merchant scopes. PostgreSQL requires an explicit merchant UUID or the operator-controlled comma-separated `VELTRA_INBOX_MERCHANT_IDS`. Missing scope is reported, and no platform-wide RLS bypass is introduced. The inbox uses `DATABASE_URL` with the restricted runtime login; its executable rejects superuser/BYPASSRLS roles. Do not use the separately privileged outbound `WORKER_DATABASE_URL`. Tenant GUC selection remains a trusted backend/operator boundary, as in the existing API and automation architecture; it is not authorization for an untrusted database client.

Signed ingestion retains synchronous compatibility by default. With `VELTRA_INBOX_DEFER_PROCESSING=1`, the authenticated, exact-body-HMAC endpoint durably accepts a pending event and lets the worker process it. This switch changes scheduling only; it cannot activate a provider. Existing customer simulator actions remain immediate. A receipt committed before an interrupted synchronous transaction is automatically eligible even without deferred mode. The owner retry endpoint preserves synchronous pending recovery, schedules dead-letter replay, and leaves leased or completed work unchanged. CLI replay is a trusted local operator action audited as `local_operator`; HTTP replay requires the authenticated merchant owner.

## Diagnostics And Alerts

`veltra status` reports the actual API import-time Git revision and backend source digest, compares the digest to current disk source, and identifies a stale application. `/health` retains its legacy response; `/health/runtime` provides immutable process revision evidence. An uncommitted build is identified by its digest as well as its parent commit.

`veltra doctor` checks database connectivity, migration head and scoped inbox observations. `GET /v1/operations/inbox` requires the tenant owner. It reports state counts, oldest pending event/payment age, failures in the last 24 hours, last worker processing time, fresh worker count and heartbeat/version evidence. Running processes alone do not prove progress. Heartbeats are retained per worker instance; an old instance can remain fresh briefly after shutdown.

Default alert conditions are heartbeat older than 30 seconds, queued receipt older than 300 seconds, any dead letter and any scheduled retry. The authenticated diagnostics query accepts bounded `stale_seconds` and `queue_age_seconds` thresholds. No unsolicited email or messaging is configured. `GET /v1/admin/operations/{merchant}` additionally requires the existing platform-admin role and includes tenant-scoped outbound queue counts, reconciliation exceptions and an integrity snapshot. It does not assert outbound process liveness from queue state.

`GET /v1/operations/integrity` is owner-only and read-only. PostgreSQL auditing uses a repeatable-read snapshot. Checks cover balanced/currency-consistent ledger transactions, capture postings/events, successful attempts, captured fee policy, allocations/postings, pending refund reservations, refund postings/compensation ceilings and policy, payouts and cross-tenant/missing visible relationships. Anomalies contain authorized references, never corrective mutations. The auditor is an investigation aid over the implemented financial schema; it cannot establish actual bank balances or third-party settlement.

## Investigation And Recovery

1. Check `veltra status`, `doctor` and scoped inbox status. Confirm simulated mode, current schema, runtime revision and fresh heartbeat.
2. If the worker is stopped, use `veltra start` or an explicit scoped `worker inbox run`. If PostgreSQL scope is missing, provision it through the trusted operator environment. If database connectivity fails, correct connectivity and inspect the redacted worker log.
3. If events are leased, inspect age and worker progress. Do not clear an active token. After a crash, leave the receipt intact: expiry permits safe reclaim. A transaction interrupted before commit rolls back money; a transaction committed before process death is already terminal.
4. For dead letters, inspect authorized attempt/payment/source evidence and processing history. Correct an actual capability/configuration defect first. Then use owner-authenticated `POST /v1/simulator/events/{inbox}/retry` or the trusted local CLI. Replay resets the current attempt budget, increments the replay count and records an audit event. Successful/ignored/unmatched/rejected rows are not reopened.
5. For integrity anomalies, preserve logs, source evidence and a verified backup. Investigate under the authorized merchant scope. Do not update balances or ledger rows to silence alerts. Corrections require a separately reviewed financial workflow.
6. For settlement exceptions, retain the original batch/hash/rows and submit corrected source evidence under a new source identifier. Same-source concurrent imports are serialized and idempotent; conflicting content is rejected. Capture does not prove settlement.

## Executed Verification And Limits

Evidence and exact suite totals are in `TEST_RESULTS.md`. Tests exercise all six methods, simultaneous workers, expired/stolen leases, transient rollback/backoff, poison isolation, authorized replay, tenant RLS, late events, fee/refund invariants, abrupt process exit before and after financial commit, and real PostgreSQL background completion without a replay call. Chromium covers delayed success and failure at all seven required sizes and bounded automatic customer refresh (90 polls, two seconds apart; refresh the page for another observation window).

The recovery drill creates new databases only, compares every table digest before recovery, restores restricted-role processing and audits financial invariants after reclaim. It also tests the encrypted MFA key dependency. Its synthetic key is retained only for the drill process and is not published; real operational key custody still needs a separate approved backup procedure. No persistent user database is overwritten, existing database dropped, off-site recovery established or production RPO/RTO claimed.

The provider-neutral adapter exposes implemented simulator capabilities and delegates to the existing engine. Its signature verifier is used by real inbound ingestion. Capability gates and fake-provider contract tests verify unsupported methods/operations, signature tampering and expired/non-ASCII signatures are rejected. Unsupported provider-test/production selection is rejected. No genuine provider, bank/QR/wallet acceptance, actual settlement, card-network authentication, commercial certification or live-mode activation is supplied. Provider-specific refund/reconciliation contracts and authorized test adapters remain integration work.

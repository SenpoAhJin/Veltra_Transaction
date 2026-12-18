## Security And Recovery Update - December 18, 2026

Current bounded delivery and remaining acceptance are in [VELTRA_SECURITY_AND_RECOVERY_DELIVERY_REPORT.md](VELTRA_SECURITY_AND_RECOVERY_DELIVERY_REPORT.md). Migration head is `0021_account_challenges`. Local persistent MFA custody/activation, synthetic password recovery and email verification, bounded expiring privacy export pages, additional worker drift/password checks and native browser zoom observations extend the previous milestone. Earlier statements that all recovery is unavailable or rotation is only in memory are historical. Production email/KMS/cookie transport, independent reviews and live rails remain unapproved. VLT-033, VLT-035 and VLT-038 remain PARTIAL; fixed inventories stay 35/38 and 45/48. Exact executed results belong to TEST_RESULTS.md; focused and full totals overlap.

## Disposable PostgreSQL recovery drill

Set `VELTRA_DRILL_ADMIN_URL` to an administrative URL on a disposable loopback PostgreSQL cluster, then run `.venv312/Scripts/python.exe scripts/postgres_recovery_drill.py`. The script creates unique source/restore databases, migrates and seeds synthetic capture/allocation/refund records, runs `pg_dump`/`pg_restore`, and compares every table count/digest. It verifies ledger balance, refund ceilings, balanced Connect allocations and restored RLS. It never uses DROP, `--clean` or an existing restore target. Outputs remain ignored under `.artifacts/recovery/`; inspect before manually retiring disposable databases. PostgreSQL client tools must match the server's major version. This is not a production recovery or off-site durability claim.

Local MFA key custody: use `veltra security init` once or provide `VELTRA_MFA_ENCRYPTION_KEY`. Preserve the encryption key separately from database backups; restoring encrypted MFA rows without their key cannot restore authenticator use. MFA recovery codes are one-use and stored hashed. API keys are shown only when created/rotated, and can be revoked through Security settings. Stop Automate with its merchant kill switch; a committed stop blocks subsequent worker effects for that merchant.


# Sandbox operations runbooks

These procedures apply to the local Veltra prototype in simulated mode. They do not authorize live payment activity. Do not put customer card data, passwords, bearer tokens, webhook signing secrets or personal identity documents in incident notes.

## 1. Triage and service recovery

1. Record incident time, environment, affected synthetic merchant, request or event IDs, and observed symptom. Keep credentials and secret headers out of logs and screenshots.
2. From the configured project, run `veltra status`, `veltra doctor`, `veltra git status`, and `veltra logs --follow` (press Ctrl+C to stop following). Confirm the API is in sandbox mode and inspect the latest application error.
3. Check `GET /health` and the generated API reference at `http://127.0.0.1:8000/docs`. Do not retry a payment mutation unless its idempotency key and resulting state are understood.
4. If the local API is stopped, use `veltra start`; to stop it use `veltra stop`. Use `veltra restart` only after recording relevant request IDs and checking for in-flight work.
5. After recovery, verify `/health`, inspect the affected merchant-scoped resource, and record the observed outcome. Do not claim a real processor or external partner was reconciled.

## 2. Unknown sandbox payment outcome

1. Locate the intent with the owning merchant session: `GET /v1/payment_intents`. Check its ID and status.
2. If it is still `processing`, call `POST /v1/payment_intents/{id}/resolve` with one documented simulator value (`tok_success` or `tok_declined`). This endpoint models deterministic sandbox resolution only.
3. If already terminal, do not resolve again. Inspect `GET /v1/ledger/entries` and the payment intent. A successful capture must have balanced ledger postings.
4. If state and ledger disagree, stop manual mutations, preserve the local database and logs, and escalate as a prototype defect. There is no real-processor reconciliation path.

## 3. Webhook delivery failure

1. Check `veltra status`, `veltra logs`, and deliveries using `GET /v1/webhook_endpoints/{endpoint_id}/deliveries` with the owning merchant session.
2. Confirm the receiver is an intentional loopback URL, running, and returns a 2xx response. The sandbox rejects non-loopback destinations and does not follow redirects.
3. For transient failures, keep `veltra worker run` running or execute `veltra worker once` for one poll/attempt. Delivery is at least once; handlers must validate `Veltra-Signature` and deduplicate by `Veltra-Event-Id`.
4. For a dead-lettered event, inspect delivery history and receiver logs first. After correcting the receiver, use `POST /v1/outbox/{event_id}/replay` with the supported replay request and owning merchant session. Verify the new attempt and final history.
5. Do not disclose webhook secrets in an incident ticket. The prototype has no dedicated endpoint-secret rotation workflow.

## 4. Dispute evidence and decision

1. Use `GET /v1/disputes` and `GET /v1/disputes/{dispute_id}` under the owning merchant account. Confirm it is open and check the amount against captured value less prior refunds.
2. Add required evidence with `POST /v1/disputes/{dispute_id}/evidence`. Evidence is append-only; do not include real identity documents or sensitive payment credentials.
3. Resolve through `POST /v1/disputes/{dispute_id}/resolve` with a supported decision and rationale. Verify the resulting state and audit event.
4. If dispute or evidence appears cross-merchant, stop and preserve IDs/logs. Do not directly edit ownership or erase history.

## 5. Settlement import exception

1. Inspect `GET /v1/settlements` and the affected batch detail. Imported batches are synthetic and immutable.
2. Review missing, duplicate or mismatched rows against source payment IDs and expected net captured activity.
3. Correct the synthetic source file and submit a new import using its documented source identifier. Replaying the same source is idempotent; conflicting replay is rejected.
4. Do not alter a persisted batch to force a match. Preserve both source files for debugging.

## 6. Local SQLite backup and restore

These CLI database commands are restricted to the project's local SQLite database. They reject PostgreSQL, external database paths and production mode.

1. Stop local services with `veltra stop` and create a backup: `veltra db backup`.
2. Preserve the generated file under the project's `backups/` directory. The CLI validates SQLite integrity and expected Veltra schema.
3. To restore, run `veltra db restore <backup-file> --confirm RESTORE`. The current database is saved before replacement.
4. Run `veltra db status`, `veltra doctor`, and `veltra start`; verify `/health` and affected synthetic records.
5. If restore validation fails, stop and retain both original and backup. Do not copy a database from outside the project into the restore path.

## 7. Security incident and data handling

1. Stop the affected local process with `veltra stop`; preserve timestamps, request IDs and relevant redacted logs. Do not paste tokens, passwords, private keys or personal data into issues or chat.
2. Revoke exposed local credentials through the relevant local account/configuration mechanism. The prototype does not implement MFA, API key rotation, centralized security monitoring or a production identity provider.
3. Check `SECURITY.md`, `KNOWN_LIMITATIONS.md` and `PRODUCTION_READINESS.md` before deciding what the prototype can establish. Notify the responsible project owner through the approved channel.
4. Resume only after the defect is understood, a regression test or verification is recorded, and the local sandbox is healthy. This is not a production incident-response plan.

## 8. Known recovery limits

- PostgreSQL backup/restore and disaster-recovery drills are not implemented or verified by the `veltra db` CLI; its database commands must not be used for PostgreSQL.
- There is no live processor, real settlement feed, real merchant verification, MFA, production alerting, service-level objective, or live-money recovery procedure.
- No third-party payment, bank, identity, or webhook provider was exercised. Simulator state is not evidence of a real financial outcome.


## Synthetic Payment Methods - December 16, 2026

For uncertain multi-method outcomes, inspect the original attempt and inbox evidence; recover it instead of creating another charge. Receipt persistence precedes processing, so interrupted work may leave a pending row. POST /v1/simulator/events/{inbox}/retry with the owning merchant session resumes it. Identical redelivery also resumes pending work. Investigate mismatched references/amounts without editing ledger history. Pending card authentication must not be bypassed. Terminal late events remain ignored. Automatic production inbox scheduling and provider adapters are not deployed by this extension.


## Core Infrastructure Hardening - December 17, 2026

Use [Inbox Worker Operations](INBOX_WORKER_OPERATIONS.md) for automatic queue processing, process ownership, configured PostgreSQL tenant scopes, heartbeat/queue alerts, owner replay, immutable integrity investigation and disposable recovery. This supersedes older statements that automatic inbox processing or PostgreSQL drills are unavailable. Existing encrypted MFA, scoped API credentials, role controls and credential rotation remain implemented; earlier historical text saying MFA/rotation are absent is obsolete. A running API/worker alone does not establish successful processing. Keep live processing disabled.

## Local custody operator procedure

Use newly created private directories for primary and recovery versions. Provision `LocalKeyStore.put_new(KeyReference(name, version), key)` in each independently authorized local store; exclusive creation refuses existing versions. Explicitly preserve/import any legacy MFA key as the first retained version before configuring `VELTRA_MFA_KEY_STORE`. Never run automatic key generation over an existing credential store. Existing Windows directories need operator ACL inspection; newly created directories grant current user and SYSTEM only.

The trusted operator sets `VELTRA_CUSTODY_DATABASE_URL` privately for a complete MFA credential inventory and invokes `python scripts/rotate_local_custody.py --store <primary-directory> --recovery-store <recovery-directory> --name mfa --expected-version <current> --next-version <new> --approve`. Omit `--expected-version` only for a new empty active manifest, after separately verifying existing legacy dependencies. The tool requires full PostgreSQL operator inventory authority and suppresses secret/error values. Do not grant this authority to a merchant or worker. Verify the active manifest, private attempt/result audit, restart and MFA/recovery probes. Preserve every retained key and encrypted backup dependency. There is no key deletion or production KMS activation command.

A crash before replacement retains the prior manifest; inspect a stale `active.next` before any operator cleanup. A crash after replacement may have activated the new version even if no completion was received: read the manifest and audit before retrying. Reverting an active version is another approved compare-and-set activation that retains newer dependencies, never a blind manifest overwrite. No actual user key was changed during this delivery.

## Synthetic delivery and privacy export

Set `VELTRA_FAKE_MAIL_DIR` to a private operator directory outside HTTP assets. It contains synthetic link messages and is never served by an API. Open only the selected disposable account link locally; do not publish mailbox contents, capture link tokens or enter real identity data. No SMTP is configured. Links expire in 20 minutes, and enrolled MFA still applies to password reset. Delete expired synthetic mailbox material under an operator-approved retention procedure; the application performs no automatic unapproved deletion.

Owner/privacy-officer export sessions use POST `/v1/privacy/exports` with a reason and optionally a verified customer request ID. Fetch authorized pages from `/v1/privacy/exports/{id}/{table}?limit=100&after={cursor}` until `next` is null. Server access expires after 20 minutes; downloaded copies remain the recipient's responsibility. These are current-record pages, not a frozen database snapshot. Holds protect contact anonymization and financial/audit history remains immutable.

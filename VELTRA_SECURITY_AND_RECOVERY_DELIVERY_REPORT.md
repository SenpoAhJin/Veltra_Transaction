# Veltra Security And Recovery Delivery Report

Started December 18; finalized December 19, 2026, Asia/Manila. Starting commit `c550d1e0c1a393cc9bffd23fc8e757190c93712c`; fetched `origin/main` matched. The five original untracked user items and existing user databases/keys are preserved. Live processing remains disabled. This is a bounded engineering delivery; the complete Milestone 7 acceptance remains PARTIAL for the gaps below.

## Persistent Local Custody

`veltra/key_custody.py` adds immutable exclusively created key versions, a private local store, a process lock, compare-and-set activation, an atomically replaced/fsynced manifest, retained old versions and attempt/result audit records. New MFA ciphertext identifies its key name/version; retained legacy Fernet ciphertext still decrypts. `VELTRA_MFA_KEY_STORE` explicitly selects this runtime adapter; the existing environment/file path remains compatible. Nothing automatically imports, replaces or rotates an existing user key.

The operator-only `scripts/rotate_local_custody.py` requires explicit approval, the expected active version, separately provisioned recovery versions and a complete encrypted MFA credential inventory. PostgreSQL inventory requires operator superuser/BYPASSRLS authority, never merchant-owner authority. All configured recovery versions must match, and every saved credential must decrypt before activation. Old keys remain retained, so concurrent setup is not stranded. Compare-and-set rejects a second competing rotation. Errors suppress key values, plaintext and database URLs. A failed/uncertain completion requires inspecting the active manifest and private audit before retrying. Stale `active.next` files cause a safe refusal; operators inspect rather than silently overwrite them.

New local directories use mode 0700/0600 on POSIX and current-user/SYSTEM inherited ACLs on Windows. Existing Windows directories are preserved and still require operator ACL verification and drift review. Local files are not a production KMS, independently controlled custody, revocation service or off-site key backup. The provider-neutral read protocol remains available for separately authorized adapters. No production credentials were rotated.

## Password Recovery And Email Verification

Migration `0021_account_challenges` adds a purpose-bound hash-only challenge table with forced tenant RLS and an exact-hash read policy. It follows `0020_inbox_worker`; existing financial history is unchanged. Runtime grants apply through the established role script; inbox/outbound receive no challenge-table grants. No irreversible downgrade or user database migration was performed locally.

`VELTRA_FAKE_MAIL_DIR` enables private local synthetic mailbox files; there is no SMTP sender or public mailbox-reading endpoint. Unknown and eligible email requests return the same 202 body. Delivery configuration failure is explicit. Tokens have 256 bits of randomness, 20-minute expiry, purpose/address binding and atomic conditional consumption. Password reset serializes with login, requires enrolled MFA or an unused recovery code, invalidates sibling reset links and revokes all existing user sessions in the same transaction. Login rechecks the password under the user lock. Failed MFA does not consume the reset link. Durable per-email/per-token throttles remain bounded; these are not a production edge-abuse or timing-resistance assessment.

`/access` guides request, synthetic delivery instructions, link confirmation, new password and return to sign-in. Links use a fragment, are immediately removed with history replacement and are submitted only in POST bodies. Same-document links work too. Account/security/privacy responses use no-store and no-referrer headers. Verification supports issuance/resend, purpose/expiry/replay checks and current-address status without granting KYC or payment capabilities. Security Settings links to the verification flow. There is no address-change UI or approved production recovery/delivery policy.

## Session Transport Decision

The complete browser/API/CLI bearer contract is retained. Browsers do not receive an ambient authentication cookie; cross-origin cookie-only requests cannot authorize operations, and untrusted-origin preflights receive no CORS grant. A complete HttpOnly cookie migration would need coordinated cookie/session issuance, CSRF tokens, origin validation and every client migration. No partial cookie transport was introduced. JavaScript-readable localStorage bearer exposure remains an open production security concern; the added tests do not claim to resolve it.

## Privacy And Observability

The legacy merchant export is now capped at 1,000 rows per allowlisted table and refuses oversized responses. A new audited export session expires after 20 minutes; each authorized page has at most 100 records with an explicit cursor. Merchant pages exclude identity/security/credential tables. Customer pages require an existing verified customer-export request and include only that customer and linked payments. There are no public download capabilities or credential exports. Pages reflect current records and explicitly do not claim snapshot consistency.

Privacy UI supports paginated merchant downloads, synthetic customer request creation, password/MFA authority review and final export/anonymization. Holds and anonymization share the customer lock. Immutable financial/audit history stays intact. Existing privileged bounded legacy identity exports remain compatible; their real-world policy scope still needs review. Retention remains dry-run only, with no automatic deletion. Export expiry controls server access; it cannot recall files already downloaded by an authorized user.

Owner-only `/v1/operations/security` supplies one-hour counts of known-account authentication/recovery/verification events, attempted unpaid invoices and revision. Existing inbox/backlog/dead-letter/integrity observations remain. A provider-neutral redacted alert interface and explicit `VELTRA_LOCAL_ALERT_DIR` file sink support worker-failure alerts. Local custody and backup reports remain operator-owned. Threshold scheduling, consolidated custody/backup monitoring, external delivery, on-call response and independent operational acceptance remain open.

## Worker, Deployment And Encrypted Recovery

Dedicated inbox acceptance now detects unexpected secret-table or mutable-ledger grants. Tests replace only disposable SCRAM passwords, retire the old pool, reject a fresh connection with the old password, restart with the replacement and verify no duplicate capture. The assignment/role/ledger/secret denials and all six synthetic methods remain covered. Container smoke now provisions its own new assigned inbox login and private inbox-only environment file. Images carry a build revision, and the smoke checks revision, readiness and worker crash/restart before retaining a redacted report.

Local Docker daemon access was unavailable. GitHub CI for `491b79b` passed private deployment, assigned inbox capture, crash/restart and integrity checks. It correctly refused rollback to `c550d1e` because that image expects migration 0020. The final push runs the retained same-schema prior-image rollback path; its exact result is verified separately in the delivery response. No migration downgrade is attempted. OS reboot, remote deployment and production credential rotation remain outside this run.

The disposable PostgreSQL drill sealed a dump with authenticated metadata, schema and versioned backup/MFA dependencies, reopened separately retained local recovery files, restored only a newly created target, compared all 55 table digests and verified financial/RLS/expired-lease recovery and MFA decryption. The final repeat used the recovered MFA file in a new verification process: observed restore **2.74 seconds**, total drill **15.66 seconds**. The earlier repeat observed 1.38/13.11 seconds; these are separate runs. Source and target remain separate. These are local synthetic timings, not production RPO/RTO, independent custody or off-site durability.

## Executed Evidence

Independent baseline checkout `c550d1e`: **16 passed** in 11.07 seconds across authentication, MFA, encrypted artifacts and restricted PostgreSQL concurrency. This is a focused baseline replay, not a repeated historical 546-test run.

New focused verification: **19 passed** in 39.27 seconds across recovery/custody, restricted PostgreSQL reset consumption/privacy holds/export pages and Chromium. Focused totals overlap the full suite. Dedicated six-method SCRAM/grant-drift/password-replacement cases separately passed in 8.93 seconds.

Local full regression: **565 passed, 0 failed, 0 skipped**, 796.73 seconds, one upstream Starlette/AnyIO warning. Command: `.venv312/Scripts/python.exe -m pytest -q --junitxml=.artifacts/security-recovery/final-regression.xml`, with disposable restricted API/outbound roles and owner provisioning URL. The run began before final password-proof, column-grant drift, access navigation/language and alert-validation refinements; focused verification covers those changes and exact-tree CI verifies the pushed tree. An earlier full run was interrupted and is not a passing result.

First pushed implementation `491b79b`: [GitHub Actions 50239440404](https://github.com/SenpoAhJin/Veltra_Transaction/actions/runs/50239440404) passed **565 tests** in 476.22 seconds, Windows CLI and private deployment smoke. Final follow-up checks passed eight recovery/zoom/language browser cases, three restricted PostgreSQL recovery/privacy cases, six dedicated SCRAM/column-grant-drift cases and eight security/custody/alert/session cases. These overlap the full suite and must not be added together. The final remote SHA and exact-tree workflow result are verified in the delivery response.

Chromium exercises recovery and verification at 320×720, 360×800, 375×812, 390×844, 414×896, 430×932 and 1440×900. Native `chrome.tabs.setZoom` at 100/200/400 percent verifies device-pixel-ratio changes and overflow on nine access/security/privacy/identity/dispute/payment entry views. This is actual browser zoom, not CSS zoom or a substituted narrow viewport. PNGs and observations remain under ignored `.artifacts/security-recovery/`. Existing role/state/financial/browser suites continue separately. Empty entry views and overflow checks do not establish every populated state, focus sequence, complex-background contrast or touch-target exception. Global custody is an operator CLI, with no merchant key-rotation UI. Qualified screen-reader and independent accessibility review remain OPEN.

English/Tagalog/Taglish fixed dynamic messages cover recovery, password change, verification, MFA/link failures, pending payments, refund submission, identity restrictions, privacy export and settlement review. Record values, IDs and original payloads are preserved. Full message-state localization and independent native-language review remain open.

## Remaining Acceptance And Release Boundary

Production KMS/provider adapters, approved real email/recovery policy, address changes, complete cookie/CSRF migration, consistent large-data export snapshots, independent privacy/legal review, rollback across differing migration heads, sustained mixed inbox/outbound load, exhaustive deterministic financial interleavings, consolidated scheduled alert evaluation, all populated accessibility states and qualified manual reviews remain unfinished. Existing financial tests cover capture/refund, invoice cancellation, subscription renewal/retry/cancel, payout/refund, reconciliation/refund, merchant restriction, fee snapshots and worker restarts; they are not proof of every schedule.

The fixed inventories remain **35/38 original and 45/48 expanded**. VLT-033, VLT-035 and VLT-038 remain PARTIAL. Legal/commercial/provider/security/off-site/on-call approvals remain external OPEN/BLOCKED gates. No automated result authorizes live rails.

## Git Delivery

Implementation commit `491b79b9dbf95b6af1d24e98ed31e4a9470070d2` was normally pushed to `main` and passed CI. A normal follow-up commit records the final refinements and evidence. Its ending SHA, remote equality and workflow outcome are verified in the delivery response; this document does not predict a successful future check.

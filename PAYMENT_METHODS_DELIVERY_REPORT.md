# Veltra Payment Infrastructure Delivery Report

Current infrastructure verification: December 17, 2026 (Philippine Time), starting commit `d9b1ac7d9084caf521a59779851cfb5dbee3b8a1`. The December 17 section below supersedes the historical automatic-inbox limitation. Final pushed revision, remote equality and CI are reported in the delivery message.

## Historical Payment-Method Milestone

Verified December 16, 2026 (Philippine Time). Starting local/fetched commit: `1703d67e963eaabac65cb2b0712d6a87a3e3de90`. Final pushed commit, remote equality and GitHub Actions result are supplied in the delivery message.

## Implemented functionality

- Server-authoritative method registry, capability/eligibility checks and audited owner settings.
- Reused PaymentIntent with retry-safe PaymentAttempt history, separate authentication/authorization/capture states, expiry, cancellation and uncertain-outcome recovery.
- Six functional synthetic methods: card; e-wallet approval/decline; non-payable QR reference with notification; bank transfer matching; non-payable virtual account matching; local test-bank redirect with independently verified outcome.
- Optional synthetic card challenge, automatic/manual capture, authorization expiry and capture failure. No real card collection or genuine 3DS.
- Separate authenticated inbound simulator inbox, exact-body HMAC, timestamp/replay window, strict schema/provider/ownership mapping, event-key/hash deduplication, durable receipt/retry and terminal late-event handling. Existing signed merchant webhooks remain outbound.
- Unified checkout, method-specific instructions/actions, recovery and receipts; owner settings and human-readable method reporting; merchant attempt controls; read-only Ask Veltra method evidence.
- Method-aware refunds/disputes; pending/failed refund scenarios and successful compensation; scoped synthetic saved references and opt-in consent-bound recurring attempts using existing invoice scheduling/dunning services.

New API contracts are listed in [architecture](PAYMENT_METHODS_ARCHITECTURE.md#new-api-contracts). Forward-only migrations: `0018_payment_methods` (configuration, attempts, inbound inbox, consent) and `0019_synthetic_recurring_consent` (subscription binding). New tables force PostgreSQL tenant RLS. Existing financial records are retained.

## Verified financial behavior

Each method's successful PHP 1,000.00 capture records PHP 20.00 platform fee and PHP 980.00 merchant allocation exactly once under the default historical 200 bps policy. Authentication, authorization, declined/expired/canceled/unconfirmed activity and unmatched transfer notifications produce no fee or charge posting. Shared ledger transactions balance in integer minor units. Unique operations and PostgreSQL locks prevent duplicate capture/allocation.

Applicable methods passed full/partial/duplicate/pending/failed refunds and post-payout compensation. Pending refunds reserve headroom; only succeeded refunds reverse allocation/fee amounts. Transfers and virtual accounts reject unsupported in-app refunds. Card disputes retain existing evidence/reviewer workflows; non-card attempts reject card-dispute operations. All six methods passed synthetic settlement matching; recorded settlement and account-level payout evidence remain separate from capture and allocations. Provider costs and net profit are unknown, not invented.

## Executed tests

Final full regression: **424 passed, 0 failed, 0 skipped**, 308.23 seconds, two existing dependency warnings. All **36 PostgreSQL checks** passed with restricted API and separate outbound-worker roles. No test was disabled to obtain the count.

| New tests | Passed |
|---|---:|
| Method API, card authentication/capture, wallet, QR, transfers, inbox and fees | 49 |
| Extended refunds, consent/recurring, intelligence, settlement and payouts | 24 |
| Chromium checkout matrix and owner settings | 43 |
| Restricted PostgreSQL concurrency, RLS/pool reuse and recurring | 9 |
| Six method journeys through PostgreSQL-backed Chromium | 6 |
| New extension total | 131 |

Card coverage includes challenge approve/fail/expiry/repeated submission, authorization separate from capture, manual capture, expiry, capture failure and signed-event/legacy-route authentication bypass denial. Non-card coverage includes success/failure/cancel/expiry, asynchronous/unknown outcomes, exact matching, duplicate/conflicting/late/out-of-order events and safe recovery. Every new successful method path asserts fees and balanced ledger records. Existing full-suite coverage also exercises outbound webhook delivery, security, Billing, Connect, disputes, risk, intelligence, CLI and browser/mobile regressions.

Chromium covered all six methods at 320x720, 360x800, 375x812, 390x844, 414x896, 430x932 and 1440x900. All six also completed at 390x844 with restricted PostgreSQL. Additional standalone checks verified keyboard Tab/Enter, wallet approval, QR expiry/retry and 320px reporting. Screenshots and JUnit/log evidence are ignored local artifacts; detailed results and development fixes are retained in [TEST_RESULTS.md](TEST_RESULTS.md).

Local sandbox was backed up, migrated through 0019 and started at http://127.0.0.1:8000. Health confirms simulated mode with live processing disabled. Unauthorized method APIs return 401. Actual local 390px page visits returned 200 without overflow or script errors. All JavaScript passed Node syntax validation; Git whitespace and changed-source credential pattern checks passed. The untracked supplied logo PDF was preserved and excluded from the commit, along with credentials, local databases, test clusters, backups and browser artifacts.

## Remaining boundaries

No real provider, wallet, bank, QR Ph acceptance, network 3DS, actual mandate, real settlement or commercial certification is implemented or claimed. Bank debit and digital wallet families are unavailable. QR is an explicitly non-payable reference simulator. Transfer/virtual-account in-app refunds are intentionally unsupported. Pending inbox processing is durable and explicitly replayable; an automatically deployed inbox scheduler/worker and real provider adapters remain operational integration work. Legacy captures without attempt records are excluded from method success-rate denominators; legacy recurring token simulation remains unchanged unless explicitly opted into scoped consent.

Commercial activation requires verified provider/acquirer arrangements, an assessed Philippine legal/BSP operating model, PCI scope assessment, privacy controls, security testing, reconciliation and operational approval. Current official reference research and method-specific differences are in [STRIPE_REFERENCE_AND_VELTRA_MAPPING.md](STRIPE_REFERENCE_AND_VELTRA_MAPPING.md).


## Core Infrastructure Hardening - December 17, 2026

The six methods are preserved. Automatic pending-inbox recovery, leases, bounded retries, dead letters, audited replay, heartbeats, runtime source evidence, scoped operational diagnostics and a read-only financial integrity auditor are now implemented. The local CLI manages API/inbox lifecycle; PostgreSQL processing requires explicit tenant scopes and the restricted runtime login. Merchant lock hardening resolves a reproduced PostgreSQL concurrent-capture deadlock. Delayed checkout outcomes refresh automatically. The 54-table backup/restore drill now includes attempts, queue recovery, compensation, restricted RLS and encrypted-key dependencies. See [Inbox Worker Operations](INBOX_WORKER_OPERATIONS.md) and the December 17 entries in [Test Results](TEST_RESULTS.md) for current evidence. Earlier worker-deployment limitations are superseded only for the documented local launcher. External deployment, provider authorization and commercial gates remain open. Live processing is disabled.


### Current Verification And Delivery

| Area | Executed Result |
|---|---|
| Starting local/fetched commit | `d9b1ac7d9084caf521a59779851cfb5dbee3b8a1`; final pushed commit is supplied in the delivery message |
| Automatic processing | Existing persistent inbox with atomic claims, 60-second owned leases, five-attempt processing budget, backoff, dead letters, owner replay/history and scoped heartbeats |
| Local startup | SQLite backed up and preserved through migration 0020; start/stop/restart/status/doctor and simultaneous-start checks passed; actual API source digest verified |
| Methods | All six existing methods retained; full regression includes their seven-size Chromium matrix and restricted PostgreSQL journeys |
| Financial invariants | One capture, fee and allocation per successful payment; PHP 1,000 yields PHP 20/PHP 980; balanced ledger, refund reservations/compensation, terminal-event protections and read-only auditing verified |
| Concurrency/recovery | Two restricted workers per method; four-worker/twelve-event load; expired-token fencing; actual abrupt exits before/after financial commit; no duplicate financial effects |
| PostgreSQL | 68 checks passed with restricted API/inbox role and separately limited outbound role |
| Backup/restore | 54 table digests matched; restored inbox/attempt history, expired lease recovery, financial audit, RLS, migration head and MFA encryption-key dependency passed |
| CLI | `worker inbox once`, `run`, `status`, `retry`; existing outbound/automation commands preserved; managed local API/inbox startup and OS lifecycle locking |
| Monitoring | Queue state/age, pending payment age, 24-hour failures, dead letters, heartbeat/revision, last processing time, scoped integrity audit and admin-only operational report |
| Complete local suite | **479 passed, 0 failed, 0 skipped**, 654.88 seconds; two existing dependency warnings |
| New delayed browser coverage | **14 passed**, success/failure at all seven sizes; automatic refresh, receipt/retry guidance, no overflow or script errors |
| Additional local browser smoke | Payment Demo, Payment Methods and Payment Links at 390px returned 200 without script errors or overflow |
| GitHub/CI | Remote equality and exact Actions conclusion are supplied after the verified push in the delivery message |
| Live processing | **Disabled**; production activation rejected |

Operational limits: the CLI is a local development launcher, not an automatically rebooted deployment service. PostgreSQL tenant assignments require explicit trusted operator configuration; the inbox reuses the restricted runtime identity rather than a newly provisioned dedicated privilege group. Provider-specific test integrations, refund/reconciliation adapters, off-site recovery, managed key custody, independent alert transport, Philippine operating-model/legal/BSP review, PCI/privacy/security assessment, payment-partner arrangements and commercial release approval remain required. These synthetic results do not establish actual settlement or bank funds.

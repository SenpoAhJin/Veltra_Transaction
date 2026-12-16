# Synthetic payment-method delivery report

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

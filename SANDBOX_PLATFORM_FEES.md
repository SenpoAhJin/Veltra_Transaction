# Automatic Sandbox Platform Fees

Hosted checkout attempts created on this version reserve their single-use link and snapshot the server pricing policy before an outcome is recorded. The initial policy is PHP, merchant-paid, gross captured amount, 200 basis points, integer round-half-up: `(amount * bps + 5000) // 10000`. Configure future attempts with server environment variable `VELTRA_PLATFORM_FEE_BPS` (0–10000). The policy version embeds the rate. Existing attempts and immutable allocation records retain their original policy. Legacy direct payment-intent and billing workflows retain their existing manual Connect allocation behavior; they are not retrospectively repriced.

A successful eligible capture commits its charge, Connect allocation, balanced seller/fee ledger transactions, allocation event and receipt event in the same transaction. Processing, failed and action-required attempts earn no fee. Resolving a processing attempt or completing step-up uses the snapshotted policy. PostgreSQL checkout locking refreshes the ORM row after waiting, so competing requests recover the original payment. A reserved automatic payment rejects competing manual allocations. Capture identity restrictions remain enforced by the existing charge ledger boundary. Live processing remains disabled.

`Run Payment Demo` in navigation opens `/payment-demo`. Create a disposable merchant account or sign in, prepare Sample Product at 100000 centavos, open customer checkout and confirm the synthetic success token. Refresh evidence to see 2000 centavos for Veltra and 98000 for the merchant. Customer checkout requires no merchant session. Prepare Another Demo explicitly creates a separate scenario; existing records remain. Refresh and payment retries reuse the existing financial operation. The full-refund action requires confirmation and a stable refund key. Existing partial-refund, payout and cumulative compensation APIs remain available.

Merchant payment details and dashboard alerts show database-derived fees. The demo displays a timestamped journey and expandable accounting evidence. Product and price references are validated against the merchant. Product creation, link creation, submission, payment outcome, allocation and receipt records supply the timeline. Customer-open tracking is explicitly unsupported. Settlement is shown as simulated only when a matched synthetic settlement row exists; no settlement or payout is invented.

Reports:

- `GET /v1/fees/summary`: current merchant only.
- `GET /v1/fees/payments/{payment_id}`: merchant payment, allocation, receipt reference and journey.
- `GET /v1/checkout/{link_id}/receipt`: public capability-link receipt with safe payment fields only.
- `GET /v1/admin/fees`: platform administrator only, totals and revenue by merchant.
- `GET /v1/admin/fees/{merchant_id}`: authorized single-merchant detail.

Administration includes platform revenue, period breakdowns, policy versions, allocation references and refund compensation evidence. PostgreSQL uses existing session-authorized merchant discovery followed by explicit tenant context for each report. Ordinary merchants cannot choose another reporting tenant. Recorded platform fees represent sandbox gross fee revenue. They are not bank receipts or net profit. Provider costs, taxes and net earnings are unknown/unconfigured and are never subtracted as if they were zero. No provider reconciliation or live payment partner is configured.

Refunds reuse Connect cumulative compensation, including multiple partial refunds and refunds after simulated payouts. Compensation cannot exceed original allocations; a post-payout refund may expose a negative seller balance, with no real bank debit. Historical financial records are retained.

Apply `python -m alembic upgrade head` before starting this version (0016_platform_fees). Existing rows receive nullable pricing/reference columns without retrospective fees. Fresh schema creation and upgrades are supported. Do not commit local databases, credentials or browser profiles.

Verification artifacts are under ignored `.artifacts/payment-fees*`. Automated tests include integer limits/rounding, delayed capture, idempotency, policy stability, refund ceilings, ledger balance, tenant isolation, authorized platform reporting, restricted PostgreSQL concurrency, post-payout compensation, and actual Chromium demo flows at 390px and 1440px. The existing mobile checkout suite also runs at six mobile widths. Browser tests elevate synthetic administrators only through isolated test-database provisioning; no public role-elevation endpoint exists.

Optional separate cost schedules use VELTRA_PROVIDER_COST_BPS (basis: gross capture) and VELTRA_PLATFORM_FEE_TAX_BPS (basis: platform fee), each 0–10000 with its own version. Unset schedules remain unknown. These metadata schedules do not book actual charges, taxes or net earnings without financial evidence. New manual allocations are labeled manual-v1; historical null policy versions remain unchanged.


## Payment Links Management ? 2026-12-16

Payment Links now has merchant management at `/payment-links`. Existing checkout snapshots and the server 200-bps integer-half-up calculation remain authoritative. A disabled/expired unused link cannot capture; disabling a reserved or completed link preserves its existing attempt, allocation and public receipt. Refunds continue through immutable compensation records and the existing payment detail/reporting APIs. Ask Veltra reads the same tenant fee report and distinguishes simulated fees and net merchant allocation from bank settlement or profit.


## Synthetic Payment Methods - December 16, 2026

New attempts reuse existing snapshot_policy/apply_fee. Default 200 bps: PHP 1000 captured yields PHP 20 fee and PHP 980 merchant allocation, once. Authentication, authorization, decline, processing and unmatched transfers never post fees. Historical policy snapshots remain honored.

Refund limits reserve pending plus succeeded amounts. Only succeeded refunds enter cumulative seller/fee compensation; pending/failed records post no reversals. Existing post-payout compensation remains in use. Optional consent-bound recurring captures also use the shared fee service; legacy billing is unchanged. Costs, tax and net profit are not inferred.

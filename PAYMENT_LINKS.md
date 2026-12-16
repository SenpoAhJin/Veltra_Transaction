# Payment Links

The supplied extension was discovered at `veltra_payment_links_extension/`. All six source/test files and its README were inspected. The original installer dry run proposed five files, installation backed up the previous app/navigation under ignored `.artifacts/payment-links-backup-*`, and a second dry run returned zero changes. Four supplied installer tests passed. Subsequent management enhancements are deliberate changes to the installed assets: the original installer will correctly refuse to overwrite them. The reviewed canonical installer is `scripts/apply_payment_links_ui.py`; its dry run uses the current canonical UI and returns zero changes. Original bundles remain ignored.

## Merchant Workflow

Open `/payment-links`, sign in, enter pesos and a description, optionally set a device-local expiry, and create the link. Copy Link copies an actual same-origin customer checkout URL. Customer checkout needs no merchant sign-in. View Link shows metadata; View Payment opens existing payment details with receipt, gross payment, fee, allocation, refund history and ledger evidence. Synthetic settlement evidence is available through the existing payment journey/report, never inferred from capture.

The preview is illustrative. Server capture snapshots the existing PHP merchant-paid 200-bps gross policy: PHP 1,000.00 creates a PHP 20.00 fee and PHP 980.00 merchant allocation. Incomplete/failed attempts earn no fee. Fees, refunds, Connect, ledger and signed webhooks reuse existing services.

## API And Storage

- `POST /v1/payment_links`: existing payload plus optional timezone-aware `expires_at`; optional `Idempotency-Key` is recommended and used by the UI. Matching merchant/payload requests replay the same link; conflicts return 409. Keys are retained with the link. Omitting a key preserves historical independent-creation behavior.
- `GET /v1/payment_links`: retains an array response, now bounded to 200 by default. Clients with more records must paginate using `limit` (1–200) and `offset`; `q` searches literal description/ID and `status` filters before pagination. Stable ordering is newest creation then descending ID. Offset pagination can shift while links are concurrently inserted.
- `GET /v1/payment_links/{id}`: merchant-owned metadata, creation time, expiry, price/payment references and availability.
- `POST /v1/payment_links/{id}/disable`: repeat-safe merchant-authorized disable; records an event once. Re-enabling and editing are unsupported.
- Existing `/checkout/{id}`, payment submission, public receipt, merchant financial journey and administrative reports remain in use.

Migration `0017_payment_link_management` adds nullable `expires_at`, `creation_key`, and `creation_hash` to `payment_links`, plus unique `(merchant_id, creation_key)`. Historical links receive no expiry or key. Existing forced RLS covers these columns without a new tenant table. The persistent local sandbox was backed up under ignored `.artifacts/` and migrated through 0017 by `veltra start`; the API is running on loopback port 8000 with live processing disabled. Other deployments must run Alembic before using this schema.

## Lifecycle

An unused link is `active`, `disabled`, or `expired`. `inactive` is accepted as a filtering alias for disabled links. For a reserved attempt, the recorded payment outcome retains the existing API semantics: `paid`, `failed`, `processing`, or `requires_action` (and any existing `requires_payment_method`). `paid` is the existing completed label; no historical status is silently renamed. `available` is true only for active, unexpired, unreserved links.

Disabling is irreversible through this API. PostgreSQL locks serialize disabling against first checkout. Expiry is checked after the checkout lock. An already reserved attempt keeps its identity and can resolve through existing authorized payment operations; disable/expiry does not cancel an in-flight attempt or reverse captures. Subsequent public submissions replay that attempt, never create another. Captured transactions, receipts and refunds survive lifecycle changes. No background expiry event is fabricated: expiry is derived from time on reads/submission.

## Intelligence And Privacy

Ask Veltra supports authorized active/paid/disabled/expired link lists and explicit `payment_link` context. Fee questions use the existing financial report and include allocation evidence. These deterministic tools remain read-only and share no data externally. Link/fee summaries currently cover all time and reject explicitly requested unsupported relative periods; lists expose at most 50 evidence records. Link records are also discoverable through existing tenant-scoped search.

No customer-open analytics, conversion counts, email delivery, messaging provider, real money transfer, provider costs/tax evidence or profit calculation was introduced. Created/disabled events contain link IDs in the existing outbox; sandbox audit retention remains indefinite pending a production retention policy. The tab retains a per-merchant pending creation key/form signature to recover an ambiguous network failure across reloads. Changing the form begins a new operation; successful creation clears that retry record.

Actual evidence and commercial limitations are recorded in TEST_RESULTS.md, SECURITY.md and NEXT_ACTIONS.md. The standing `testing` request continues to mean an actual rendered mobile application view.


## Natural-Language Presentation Update - 2026-12-16

Payment Links now offers Never Expires, 24 hours, 7 days, 30 days, and a custom native date/time control shown only when requested. The current workspace has no persisted merchant timezone setting; this implementation explicitly supports Asia/Manila, with UTC ISO API values. Native local dates are validated by round-trip and must be in the future. Existing server timezone-awareness and future-expiry validation remain authoritative. No accounting behavior, schema, historical records, or live-payment settings changed.

A shared presentation utility formats PHP minor units, statuses, exact Philippine dates, times, and supplemental relative expiry labels. Offset-free UTC API timestamps are interpreted as UTC. Payment-link lists show description, amount, status, creation and expiration dates. Authenticated details retain exact identifiers in Technical Details. Creation shows the returned link immediately; interrupted retries preserve both the idempotency key and original preset timestamp and block edited retries.

Hosted checkout presents server-confirmed status without payment UUIDs. The expandable printable receipt uses persisted amount, status and transaction date plus the server-rendered merchant/product snapshot. It discloses test-only processing and offers no PDF download. Payment overview buttons use descriptions rather than truncated UUIDs; customer fallbacks and dispute/risk summary labels are readable. Existing developer evidence and authorized audit screens retain technical data.

Logo blocker: a recursive workspace search found no ZIP files or extracted production branding exports. The only candidates were `.artifacts/canva-logo-page-1.png` through `page-5.png`, existing presentation-board previews. Page 1 was visually inspected: navy/blue angular mark and Veltra wordmark on a corporate presentation board. These are not verified transparent production exports. The existing wordmark is preserved; approved logo and favicon installation remain pending. No archive scripts were executed and no replacement artwork was invented.

Browser evidence is local under `.artifacts/natural-ui/`: custom-expiration and receipt screenshots at all seven requested widths, plus live application expiration screens at 390 and 1440. These artifacts are ignored by Git. The existing `testing`/preview behavior is unchanged. Broader system-wide copy review, approved asset integration and arbitrary workspace/DST timezone support remain incomplete; this update is not completion of the full redesign brief.

Final local suite: 256 passed, 21 environment-dependent skips, zero failures (272.70 seconds). See TEST_RESULTS.md for the executed command and evidence.

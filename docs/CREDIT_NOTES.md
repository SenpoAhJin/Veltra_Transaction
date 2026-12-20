# Unpaid invoice credit notes

This is an internal commercial adjustment contract for the synthetic billing
engine. It is not a statutory tax credit note, a customer wallet, a refund request,
or approval of an external accounting policy. Live processing stays disabled.

## Supported accounting

Owner and finance memberships may issue positive integer-centavo PHP credits
against open/past-due unpaid invoices. Credits are invoice-level reductions;
they do not allocate tax or rewrite issued line items. One append-only
`credit_notes` table stores issuance, invoice/customer/actor ownership, amount,
currency, reason, issuance time, unique merchant reference and replay evidence.
There is no redundant line table: this contract does not support line-level
adjustments. The existing transactional outbox records the financial effect and
actor atomically with issuance. There are no ledger entries at issuance.

Original `subtotal`, `total`, invoice items, subscription reference, billing period
and historical payment attempts remain intact. While collectible, amount due is
original total minus issued credits. A void invoice has no collectible balance;
its original amounts and earlier credits remain visible. After payment, amount
due is zero and `captured_amount` records the actual gross successful capture,
independently of later refunds. Refunds do not reopen invoice debt.

A full unpaid credit sets invoice status to `credited`, leaves `paid_at` empty
and stops its retries. This is deliberately different from cash-paid. If it
clears the only unpaid subscription invoice, the past-due subscription becomes
active with its existing price and period, allowing the next normal renewal.
It never reactivates a canceled subscription and retains scheduled cancellation.
Historical price changes and already paid invoices are unchanged.

Each later payment attempt creates a new payment intent for the authoritative
remaining amount, under the existing merchant/subscription/invoice locks. A
previous failed intent is retained as evidence. Issuance rejects non-failed
linked intents (including uncertain or authorized states); it does not amend an
in-flight payment. Standalone method retries of any historical invoice intent
are rejected, including after the invoice points at a later attempt. Use Billing
for invoice retries. Existing terminal method-event handling still applies.

## Unsupported cases

Paid, credited, void/canceled and other non-open invoice states reject new
credits. Same-key valid replays still return their original immutable issuance.
Paid-invoice commercial credits require an approved ledger contract and are
unavailable. No refund liability, customer balance, bank movement, implicit
refund, tax allocation or proration is recorded. Credit reversals/voids are not
supported: issued notes cannot be edited or deleted. Future corrections require
a separately reviewed append-only contract.

Existing refunds remain separately authorized against the captured payment and
its method capabilities. The existing pending/succeeded/failed lifecycle,
idempotency, refundable amount checks, ledger entries and connected-account
compensation are retained. Saved-method captures apply the existing fee/seller
allocation to the reduced captured amount; standalone legacy billing retains
its existing no-checkout-fee behavior. Credit issuance never runs compensation.

## API

- `POST /v1/invoices/{invoice_id}/credit-notes`: owner/finance; required
  `Idempotency-Key` (1–255 characters); body `amount` (positive integer minor
  units), `currency` (`PHP`, default), `reason` (5–500 trimmed characters).
  Returns 201 with the immutable note, including on valid replay. Same merchant
  key with a different invoice/payload returns 409. Reasons are trimmed before
  hashing. Internal request keys/hashes and actor identifiers are excluded from
  ordinary note responses; the actor remains in stored audit evidence.
- `GET /v1/invoices/{invoice_id}/credit-notes`: newest 100, ordered by
  creation time and ID. This is bounded history, with cursor navigation still
  outstanding. Balance always sums all issued records, not just this page.
- `GET /v1/credit-notes/{credit_note_id}`: tenant-scoped issuance detail.
- `GET /v1/invoices/{invoice_id}/balance`: original amount, recorded credits,
  amount due, gross captured amount, currency and status.

Invoice list/detail/payment responses add these balance fields without changing
original total/line semantics. CSV retains its original columns and appends
credited, payable and captured minor-unit columns. Fully credited introduces the
explicit `credited` status; consumers should display it separately from `paid`.
Billing-scoped API keys cover the new routes under the existing owner contract.
Missing or foreign invoice/note returns 404; unauthorized writes 401/403;
invalid amount, currency or cumulative overcredit 422; ineligible state 409.

## Concurrency and storage

The API serializes merchant, subscription (where applicable), invoice and linked
payment in that order, matching existing clock/payment/cancellation decisions.
The merchant lock serializes the credit-key namespace across invoices. The
invoice is refreshed after acquiring locks before eligibility and balance reads.
Payment-first means issuance rejects the paid invoice. Credit-first means the
payment captures only its reduced balance. Two over-limit issuances cannot both
succeed; exact replay creates no second event or financial effect.

Migration `0023_credit_notes` follows `0022_subscription_changes`. Compound
foreign keys enforce invoice/customer/merchant and actor/merchant relationships;
candidate-key indexes are added to existing parent tables without rewriting
records. Positive amount, immutable status/effect, reason, unique merchant keys
and stable history indexes are enforced. PostgreSQL uses forced tenant RLS and
triggers for cumulative invoice limits and append-only records. SQLite migrations
install corresponding guards; production-style concurrency acceptance uses
restricted PostgreSQL. Runtime SELECT/INSERT/UPDATE grants follow the existing
role provisioning contract, while triggers reject updates and runtime has no
DELETE grant. The inbox worker gets no new privileges.

Fresh bootstrap defers the new table around legacy 0001's current-metadata
import, as for subscription changes. No applied historical migration is edited.
Fresh SQLite/PostgreSQL and populated 0022 upgrades are required checks.

## UI and rollback

Billing invoice details show original, credited, payable and captured amounts,
issued notes, reasons and Philippine Time. Authorized members review a PHP
adjustment and resulting balance before confirmation. Input uses the existing
decimal-to-integer centavo parser. UI uncertainty recovery keeps the request key;
deterministic rejection clears it so the merchant can correct the request.
The existing branding and responsive behavior are retained.

Do not roll back application code to a version that charges original totals
after notes have been issued. Stop invoice collection/clock advancement before
rollback and deploy a reviewed compatibility or forward fix. The migration
intentionally has no destructive downgrade. Preserve notes, invoice/payment
history, outbox and ledger evidence. A database restore needs a coordinated
financial recovery decision, not merely a code rollback.

This delivery is stacked on open PR #4, itself stacked on PR #2. Qualified
independent financial/security review is required. CI success does not authorize
merging, production deployment or enabling live payments. Billing remains
PARTIAL: paid-credit accounting, notifications, cursors, reporting and other
commercial gates remain open.

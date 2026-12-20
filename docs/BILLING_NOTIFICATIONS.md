# Synthetic billing notification contract (ENG-042)

Delivery is a local database mailbox, explicitly `synthetic`. No email, SMS,
push, SMTP, public delivery URL, customer portal or provider credentials exist
in this adapter. Live processing remains disabled. Existing Veltra Billing
styles, PHP formatting and Philippine Time display are retained. Templates are
English `en-v1`; translated templates are not claimed.

## Events and transaction boundary

`backend.app.event` retains the existing `outbox_events.id`, payload envelope
and merchant webhook contract. For supported events it snapshots an allowlist
of customer-readable values and references into `billing_notifications` inside
the same business transaction. No independent business event or second outbox
is created. Original envelope `payload.id` and the durable outbox primary key
are historically distinct; delivery uses the primary key, as webhooks do.

Supported source events: `invoice.created`, `invoice.paid`,
`invoice.payment_failed`, `invoice.voided`, `credit_note.issued`, and
`customer.subscription.canceled`. Full credit produces `credit_note.issued`
and `invoice.fully_credited` delivery projections of the SAME credit event.
There is no existing subscription-renewed event; renewal uses its existing
invoice-created and paid/failed events. No fabricated renewal transition is
added. Successful payment is derived from committed payment state, including
the authoritative net amount after credits. No financial event is duplicated.

The recipient is the owning customer ID, checked against the scoped business
object; a compound source-event FK, invoice/customer FK and credit ownership FK
also protect persisted associations. No customer email, name, credit reason,
authentication token, provider details or raw payload is copied. Amounts,
invoice/credit references and a shortened synthetic payment reference are
snapshotted at event time. Later payments or edits cannot rewrite earlier
messages. Source rollback rolls back both projections and financial mutation.
There is intentionally no automatic backfill of legacy events: their payloads
lack immutable recipient/amount snapshots. Events created after upgrade are
durable even when committed before worker startup.

## Delivery, retries and crash recovery

The existing outbound webhook worker polls customer notifications independently
of webhook jobs. No webhook endpoint, secret, URL or recipient is reused. The
inbound provider inbox and its grants are unchanged. `delivered_at` on the
original outbox remains webhook-specific and is not set by customer delivery.

Each source/type/customer has one unique logical delivery. Row-lock/conditional
claim plus a random fencing token establishes a 60-second recoverable lease.
The local mailbox message IS the delivery row; setting delivered status,
publishing that message, appending an attempt and acknowledging work are one
commit. Previewing pending content is explicitly a preview, not successful
publication. A crash before commit leaves no published message; a crash after
commit leaves exactly one. Reprocessing a delivered row does nothing.

Failures have sanitized fixed text, five attempts with exponential delay capped
at 300 seconds, then dead-letter. Owner/finance may replay only dead-letter rows;
each replay permits five further attempts without clearing the monotonic history.
Delivered rows cannot be replayed. Attempts and message snapshots have database
immutability guards. No exception detail or customer contact appears in logs.

Preferences default to enabled for this synthetic-only adapter. Owner/finance
can disable delivery; new events are suppressed and pending events are suppressed
when next polled. Re-enabling does not resurrect suppressed history. In-flight
transactions may finish before a disable commits. Preferences and replay changes
have transactional governance audit entries.

## API and UI

Five routes under `/v1/billing/notifications`: GET history, GET/POST preferences,
GET `/{id}` preview/attempts, POST `/{id}/replay`. Reads use authenticated merchant
scope; writes require owner/finance. Existing billing API-key scopes apply.
Responses use no-store. History supports a tenant-checked composite timestamp/ID
cursor, newest first, with page size 1?100. Invoice filtering is available.

Billing provides history, status, preview, attempt details, related invoice and
credit note links, delivery preference and authorized replay. No raw JSON or
manual outbox IDs are needed. A pending preview is never labeled delivered.
The operator still runs the existing outbound service; no send button bypasses it.

## Migration, roles and rollback

`0024_billing_notifications` follows `0023_credit_notes`, adding three tables:
preferences, delivery/message projections and attempts. There is one financial
outbox. Candidate-key indexes provide compound ownership; no historical invoice,
credit, payment or ledger value/column is rewritten. Fresh bootstrap defers these
new models around legacy 0001 metadata import in `migrations/env.py`; applied
historical migrations are unchanged. Fresh SQLite/PostgreSQL and a populated 0023
upgrade are acceptance boundaries.

All three tables use forced PostgreSQL RLS, tenant policies and no PUBLIC grants.
Run the existing `scripts/postgres_roles.sql` after migrating: runtime retains
its existing provisioning contract; outbound gets notification SELECT/UPDATE,
attempt SELECT/INSERT and preference SELECT. It cannot read customer tables or
insert recipient jobs. No new inbox grants. Existing migration/runtime/worker
identity separation remains required.

Rollback: stop outbound processing, retain these tables/history and preferences,
and deploy a reviewed forward correction. Downgrade refuses destructive history
removal. Older application code will not enqueue these projections; do not claim
notification coverage during that interval. No business-state rollback is implied.
No automatic deletion or retention duration is invented. Ordinary privacy exports
remain explicitly allowlisted; notifications contain customer IDs, not copied
contact data. Commercial retention and actual communication integration require
separate decisions.

## Acceptance and remaining scope

Tests cover all templates, exact PHP/net-credit amount, correct source/recipient,
rollback, idempotent source consumption, preferences, role restrictions,
tenant reads/writes/cursors, bounded retry/dead-letter/replay, concurrency and
real worker death after claim, before publication commit and after commit.
Actual Chromium runs at 390?844 and 1440?900. See the delivery report for measured
results; overlapping totals are never summed.

External delivery, customer authentication/access, paid-credit accounting,
line/tax allocation, proration, broader financial reports, provider test access
and commercial operations remain separate. ENG-024 remains PARTIAL and fixed
inventories remain 35/38 and 45/48. Next feasible engineering milestone:
financial reporting of gross, credited, captured and outstanding invoice amounts,
with explicit reconciliation and bounded navigation; no provider access needed.

# Next-cycle subscription changes

Billing can schedule a subscription to use another active PHP monthly or yearly
catalog price at its next period boundary. A different product represents a plan
change; another price on the same product represents a price change. Create the
target catalog price first. Prices and historical invoice line snapshots are not
rewritten. No proration, credit note, refund or immediate payment occurs.

## API contract

All routes require existing authenticated merchant scope and billing permissions.
Owner/finance mutations retain the existing role rules; viewers can inspect.

| Route | Behavior |
| --- | --- |
| `POST /v1/subscriptions/{id}/changes` | Required `Idempotency-Key`; body `{"price_id":"target-price-id"}`; 201 persisted change |
| `GET /v1/subscriptions/{id}/changes` | Latest 100 records ordered by creation time and ID descending |
| `POST /v1/subscriptions/{id}/changes/cancel` | Cancels the pending change, preserving its history; repeated calls are harmless |
| `GET /v1/subscriptions/{id}/renewal-preview` | Read-only amount/interval/boundary estimate and pending change; no payment |

Only one change may be scheduled at a time. Cancel it before replacing it.
An unchanged creation key returns the same resource, including its current applied
or canceled status after resolution. Reusing a key for a different request returns
409. This follows existing billing idempotency semantics rather than replaying a
frozen response. History is bounded; full cursor navigation is a later milestone.

Canceled or ending subscriptions reject new changes. Scheduling is allowed while
past due, before the stored boundary; existing debt must still be collected using
the original invoice amount. An overdue boundary must be processed first. The
change applies only when the subscription actually renews. A clock advance that
collects arrears retains existing behavior: renewal can require a later advance.
Preview reports past-due/canceled/unavailable-price blockers and is an estimate,
not an authorization, guarantee, invoice, or settlement statement.

At renewal, the new price determines the next interval and integer minor-unit
invoice amount. Further crossed boundaries use that price normally. If the target
price/product becomes inactive, the change is canceled with
`target_price_unavailable` and renewal uses the existing price if available.
Preview shows that fallback and warning. Subscription cancellation discards the
pending change immediately, including scheduled period-end cancellation. Explicit
payment of old debt stays independent; a declined explicit attempt must never
reactivate a canceled subscription.

## Persistence and operations

Migration `0022_subscription_changes` adds change history with forced tenant RLS,
an indexed history query and a partial unique index for a pending subscription
change. Runtime grants follow `scripts/postgres_roles.sql`; the inbox worker gains
no table grant. Rerun the documented role provisioning after migrations if default
runtime privileges were not established by the migration owner. Financial inventory
classifies the new history as retained financial data; automatic deletion remains off.

Merchant and subscription locks serialize scheduling with renewal, cancellation and
invoice payment. Change resolution, invoice creation, ledger effects and existing
transactional outbox events commit together. Scheduled, applied and canceled change
events use `customer.subscription.change_*`; actor and old/new price references
are retained. No balance posting occurs just from scheduling or canceling a change.

Fresh bootstrap defers this table in `migrations/env.py` because historical revision
0001 imports current metadata and otherwise attempts its foreign keys before
billing tables exist. Applied historical migration files are unchanged. Revision
0022 creates the table directly. Upgrading a populated 0021 database adds this
table without altering invoices or subscription columns.

Rollback is forward-only for financial history. Older application code can use
the additive schema but does not honor pending changes; drain/cancel pending changes
under review before an application rollback. Do not automatically downgrade or
delete change history. Both PR #2 and the dependent feature require human review.

Use `/billing` to schedule/cancel a change and open Renewal Preview And Change
History. The list displays prices in PHP and effective dates in Philippine Time.
The simulator is preserved. Live processing remains disabled; no provider account,
provider test access or commercial authorization is established by these routes.

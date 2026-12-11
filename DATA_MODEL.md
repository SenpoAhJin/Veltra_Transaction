# Implemented data model

The diagram shows the current implemented schema only; it is not the full commercial platform ERD. PostgreSQL migrations 0004 through 0008 enable forced row-level policies on all tenant-owned tables, including billing catalog, invoices, subscriptions, billing idempotency, sandbox clocks, dispute evidence, settlement imports, versioned risk, graph links and forecast snapshots.

```mermaid
erDiagram
  MERCHANT ||--o{ USER : employs
  USER ||--o{ SESSION : authenticates
  MERCHANT ||--o{ CUSTOMER : owns
  MERCHANT ||--o{ PAYMENT_INTENT : processes
  CUSTOMER o|--o{ PAYMENT_INTENT : requests
  MERCHANT ||--o{ PAYMENT_LINK : publishes
  PAYMENT_INTENT o|--o{ PAYMENT_LINK : completes
  MERCHANT ||--o{ IDEMPOTENCY_RECORD : scopes
  MERCHANT ||--o{ LEDGER_TRANSACTION : records
  LEDGER_TRANSACTION ||--|{ LEDGER_ENTRY : contains
  MERCHANT ||--o{ REFUND : issues
  PAYMENT_INTENT ||--o{ REFUND : refunds
  MERCHANT ||--o{ OUTBOX_EVENT : emits
  OUTBOX_EVENT ||--o{ WEBHOOK_DELIVERY_JOB : schedules
  WEBHOOK_DELIVERY_JOB ||--o{ WEBHOOK_DELIVERY : attempts
  MERCHANT ||--o{ WEBHOOK_ENDPOINT : configures
  WEBHOOK_ENDPOINT ||--o{ WEBHOOK_DELIVERY : receives
```

## Financial invariants in the current slice

- Payment/refund amount is an integer count of PHP centavos and must be positive.
- The simulator accepts only `tok_success`, `tok_declined`, `tok_timeout`, and `tok_requires_action`.
- Successful simulated captures create a debit to `provider_clearing` and a credit to `merchant_payable`.
- Refunds create the reverse pair and cannot exceed captured amount minus prior refunds.
- Ledger transactions are unique by merchant, source reference and transaction kind.
- A repeated idempotency key with the same request returns the original resource; a changed request conflicts.
- Payment state, ledger rows and outbox event are added in the same SQLAlchemy transaction.

## Data dictionary (summary)

| Entity | Important fields | Classification |
|---|---|---|
| merchants | id, name, created_at | Confidential business data |
| users | merchant_id, email, password_hash, role | Confidential account data |
| sessions | token_hash, user_id, expires_at | Confidential authentication data |
| customers | merchant_id, email, name | Confidential personal data; use synthetic values only |
| payment_intents | merchant_id, customer_id, amount, currency, status, livemode | Confidential financial data |
| payment_links | merchant_id, amount, currency, description, active, payment_intent_id | Confidential merchant/payment data |
| idempotency_records | merchant_id, key, request_hash, resource_id | Internal reliability data |
| ledger_transactions | merchant_id, reference_id, kind | Confidential financial data |
| ledger_entries | transaction_id, account, side, amount, currency | Confidential financial data |
| refunds | merchant_id, payment_intent_id, amount, status | Confidential financial data |
| outbox_events | merchant_id, event_type, payload, delivery timestamp | Confidential event data |
| webhook_endpoints | merchant_id, URL, secret, enabled | Restricted integration secret |
| webhook_delivery_jobs | event_id, endpoint_id, status, attempts, next retry, lease, last error | Internal operational data |
| webhook_deliveries | event_id, endpoint_id, attempt, status, response code, attempted_at | Internal operational data |

Retention and deletion policy is not implemented; see the launch gate register.

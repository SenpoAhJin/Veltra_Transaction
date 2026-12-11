# Architecture (implemented sandbox slice)

```mermaid
flowchart LR
  Merchant[Merchant browser] --> API[FastAPI application]
  API --> Auth[Session authentication and merchant scoping]
  API --> Payments[Payment intent and simulator]
  Payments --> DB[(SQLite local / PostgreSQL configured)]
  Payments --> Ledger[Balanced ledger posting]
  Payments --> Outbox[Transactional outbox records]
  Outbox --> Worker[Durable webhook worker]
  Worker --> Hook[HTTP loopback receiver; signed, retried]
  API --> Metrics[Database-derived dashboard metrics]
```

Alembic migrations define merchant, user, session, customer, payment intent, idempotency record, ledger, refund, outbox, webhook endpoint, attempt history and durable webhook delivery jobs. Payment updates, ledger rows and outbox records share a database transaction. A separate worker discovers undelivered event/endpoint pairs, leases jobs, signs bounded HTTP requests, records each attempt and schedules exponential backoff through five attempts before dead-lettering. Delivery is at-least-once; stable event IDs let receivers deduplicate after retries or a worker crash. The simulator and all user-visible results are explicitly marked as simulated.

Migration 0002 adds one-time payment links; migration 0003 adds durable webhook delivery scheduling and indexes; migration 0004 enables forced PostgreSQL tenant policies; migration 0005 adds merchant billing catalog, invoices, subscriptions and sandbox clocks; migration 0006 adds dispute/evidence and settlement reconciliation records. Migration 0007 adds immutable risk rule versions, assessment snapshots and a human review queue; migration 0008 adds evidence-backed graph links and insight snapshots. The public checkout path uses unguessable IDs and the same local simulator; it accepts only published test tokens. It handles no card information.

Migrations 0004 through 0008 enable and force PostgreSQL RLS on tenant-owned tables. The application role uses transaction-local merchant/session context and has no BYPASSRLS, superuser, database-create or role-create privileges. The separate NOLOGIN webhook worker role has BYPASSRLS to claim cross-merchant jobs, with table grants limited to the delivery queue. Restricted-role API, cross-tenant read/write for payment, billing, dispute, settlement, risk, graph and insight records, checkout, role attributes and pooled-context reset were exercised against PostgreSQL 18. Production still requires independent review, operational controls and concurrency testing.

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

Migration 0002 adds one-time payment links; migration 0003 adds durable webhook delivery scheduling and indexes. The public checkout path uses unguessable IDs and the same local simulator; it accepts only published test tokens. It handles no card information.

PostgreSQL 18 migrations and API smoke flows were verified previously on a disposable local cluster. PostgreSQL row-level security and restricted application roles are not implemented; application queries currently enforce merchant scoping. That is a security gap before any production use.

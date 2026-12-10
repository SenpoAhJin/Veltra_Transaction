# Architecture (implemented sandbox slice)

```mermaid
flowchart LR
  Merchant[Merchant browser] --> API[FastAPI application]
  API --> Auth[Session authentication and merchant scoping]
  API --> Payments[Payment intent and simulator]
  Payments --> DB[(SQLite local / PostgreSQL configured)]
  Payments --> Ledger[Balanced ledger posting]
  Payments --> Outbox[Transactional outbox records]
  Outbox --> Hook[Localhost webhook receiver only]
  API --> Metrics[Database-derived dashboard metrics]
```

The SQLAlchemy models and first Alembic migration define merchant, user, session, customer, payment intent, idempotency record, ledger, refund, outbox, webhook endpoint and delivery tables. Payment updates, ledger rows and outbox records share a database transaction. The simulator and all user-visible results are explicitly marked as simulated.

Migration 0002 adds one-time payment links. The public checkout path uses unguessable IDs and the same local simulator; it accepts only published test tokens. It handles no card information.

PostgreSQL is supported through `DATABASE_URL` and Compose. It has not been run in this environment because Docker was unavailable and no PostgreSQL server was found. PostgreSQL row-level security is not implemented; application queries enforce merchant scoping. That is a known security gap before any production use.

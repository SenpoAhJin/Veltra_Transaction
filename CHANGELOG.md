# Changelog

## 0.1.0 — Initial sandbox slice

- Added FastAPI modular-monolith foundation and SQLAlchemy data model.
- Added two forward-only Alembic migrations for merchant/payment core and hosted sandbox payment links.
- Added merchant registration/login, tenant-scoped customers and payments, idempotency, deterministic simulator, capture/refund ledger records, and outbox events.
- Added one-time hosted sandbox checkout, PHP-only dashboard summary, localhost-only webhook configuration, and browser merchant console.
- Added a read-only financial assistant that computes merchant-scoped totals from fixed queries and returns data provenance.
- Added source and requirements traceability, startup/security notes, automated tests and an implementation status record.

# 2026-12-13

- Added synthetic verification lifecycle, purpose-scoped platform decisions, merchant/reviewer interface, capture restrictions, immutable audit history and PostgreSQL RLS migration 0009.
- Fixed browser-only sign-out with server-side session revocation and bounded login credentials.
- Added executed Python, JavaScript, TypeScript and PowerShell standalone clients and real-HTTP integration tests.
- Fixed progress reporting to validate and count the complete fixed inventory.
- Updated GitHub Actions runtimes and explicit Node 24 client coverage.

# Changelog

## Unreleased

- Applied inspected Figma Overview, Payments and mobile checkout designs to real sandbox routes without changing frontend frameworks.
- Added payment details/refund history, real risk counts, filters, export, recovery controls and replay-safe browser behavior.
- Added Chromium mobile preview commands and browser acceptance at six phone sizes plus desktop.
- Fixed restricted PostgreSQL duplicate-payment rollback recovery and forced the conflicting insert in the concurrency regression test.

- Added sandbox product and price catalog, invoice snapshots and payment retries, monthly/yearly subscriptions, cancellation, merchant billing clocks and a billing console.
- Added migration 0005 and forced PostgreSQL tenant policies for billing records; verified clean PostgreSQL 18 migration and restricted-role tenant tests.
- Limited webhook worker table grants to delivery queue tables and added billing lifecycle and balance tests.
- Added merchant-scoped dispute evidence workflows and synthetic settlement reconciliation for matched, missing, duplicate and mismatched payment rows.
- Added versioned deterministic risk rules and reviews, evidence-backed graph relationships and persisted forecast snapshots with uncertainty ranges.

- Added migrations 0006 through 0008 for disputes, settlement imports, risk, graph links and insights, with forced tenant policies and immutable history triggers.

## 0.1.0 — Initial sandbox slice

- Added FastAPI modular-monolith foundation and SQLAlchemy data model.
- Added forward-only Alembic migrations for merchant/payment core and hosted sandbox payment links.
- Added merchant registration/login, tenant-scoped customers and payments, idempotency, deterministic simulator, capture/refund ledger records, and outbox events.
- Added one-time hosted sandbox checkout, PHP-only dashboard summary, localhost-only webhook configuration, and browser merchant console.
- Added a read-only financial assistant that computes merchant-scoped totals from fixed queries and returns data provenance.
- Added source and requirements traceability, startup/security notes, automated tests and an implementation status record.

## 0.2.0 - Durable sandbox webhooks

- Added a forward-only migration for durable webhook delivery jobs and retry scheduling.
- Added a separate worker with signed loopback delivery, backoff, leases, attempt history, dead-letter handling and authenticated event replay.
- Added API history and replay endpoints and local HTTP receiver tests for failure, recovery, signature validation, tenant isolation and worker restart recovery.

## 0.3.0 - PostgreSQL tenant enforcement

- Added migration 0004 with forced RLS policies for merchant-owned tables, nested webhook records, sessions, login lookup and hosted public checkout.
- Added transaction-local session and merchant context, including registration, login and anonymous hosted checkout paths.
- Added separate NOLOGIN runtime and worker role groups and PostgreSQL-specific tests against restricted login roles.

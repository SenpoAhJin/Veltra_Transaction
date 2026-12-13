## Current integration limitations — 2026-12-13

- Figma Starter tool limit prevents remaining high-fidelity translations. All supported navigation destinations have real API workflows; visual completeness is not claimed.
- Automate permits only owner-approved scenario generation on captured-payment/refund events. No automated financial mutations exist. A scan processes up to 1000 unprocessed events per current policy; subsequent polls continue discovery. Rules and audit are immutable; execution state is mutable and leased.
- Connect supports one full seller/platform split per captured payment before its first refund. A refund after a simulated payout records negative seller availability; it never fabricates returned funds. No bank or seller-document integration exists.
- Memberships are within one merchant. Owners cannot provision platform roles. Administrative tools expose bounded oversight/investigations; identity decisions require the separate reviewer role. Lists are bounded and are not an enterprise analytics/administration platform.
- MFA key custody is local sandbox configuration, using an ignored key file or operator environment variable. Back up that key separately. Enterprise KMS, encryption-key rotation/recovery drills and identity-provider integration remain unverified.
- Rate limits persist per email/credential across processes. They do not replace edge/IP abuse controls; expired counter cleanup still needs an operational retention mechanism.
- Privacy supports an allowlisted export and synthetic customer contact anonymization. Approved retention schedules, comprehensive erasure/export and legal bases remain incomplete; financial/audit history is retained.
- Recovery was drilled only with newly created local PostgreSQL databases. No live database was overwritten. Off-site durability, production RPO/RTO and actual incident operations are unverified.
- Live processing, real identity documents and commercial/regulatory launch approvals remain unavailable.


# Known limitations

- Prototype only; no processor, live funds, acquiring, provider settlement or payout transfer.
- PostgreSQL 18 migrations through revision 0009, restricted application-role API flows, tenant read/write isolation for payments, billing, disputes, settlement, risk, graph and insight data, checkout and pooled-context reset were verified on a disposable local cluster. The standard suite uses in-memory SQLite; PostgreSQL payment/refund and identity races pass; backup/recovery, worker leases and broader billing/Connect races remain unverified.
- PostgreSQL RLS is implemented and tested for the current schema; deployment-specific login provisioning and review remain required. MFA, rate limiting, CSRF policy, webhook secret rotation and complete audit logging are not implemented.
- Authentication uses bearer sessions; server-side logout is connected to the sign-out UI, but there is no session-management screen, refresh token or email verification.
- Ledger entries are balanced by application code and checked in tests. PostgreSQL immutable-history triggers are verified; stronger database-level cross-row balance enforcement and broader currency controls remain open.
- Concurrent payment creation, capture and refund-limit enforcement are tested on PostgreSQL; invoice, subscription and worker race coverage remains incomplete.
- Sandbox `processing` outcomes have an explicit final-outcome resolution route; real provider events and provider reconciliation are not implemented.
- Webhooks run in a separate at-least-once worker, with HMAC signatures, 2/4/8/16-second retry delays, five-attempt dead-lettering, history and authenticated replay. Destinations are HTTP loopback only. There is no endpoint editing/deletion UI, secret rotation API or external HTTPS support. Receivers must deduplicate stable event IDs; exactly-once delivery is not claimed.
- Billing is a deterministic sandbox model: it supports catalog, PHP invoices, test-token payment attempts, monthly/yearly renewals, fixed retry schedule, cancellation and a manually advanced merchant clock. It has no external payment method, proration, tax, credit note, dunning communications, live scheduler or provider billing integration. Settlement import accepts synthetic JSON rows only; it has no real processor file format or payout transfer. Dispute cases use a sandbox outcome instead of a provider response. Risk rules are explicit amount/velocity thresholds and are not automatically enforced on payment authorization. Graph links are limited to evidenced customer-payment relationships. Forecasts simply repeat trailing net activity with a broad scenario range; they are not calibrated predictions. Synthetic identity and purpose-scoped reviewer decisions are partially implemented with PostgreSQL RLS and immutable history. A review queue, detailed case interface and full browser acceptance remain missing. Connect, Automate and broader administration remain future work. The assistant is still a narrow read-only payment/refund query surface.
- Hosted checkout uses synthetic test tokens only; it does not collect payment credentials, support 3DS, or invoke a processor.
- Synthetic records are not seeded automatically; use the explicit sandbox seed command or register a local merchant.
- Regulatory details and source research are not independently verified; counsel and partner decisions remain outstanding.
- The ignored `.pgtest/` cluster is retained as local test data. Do not publish or delete it as part of normal development.

# Human-Readable UI Audit - December 16, 2026

Scope: fetched `origin/main` at `7f1f2a6`; the untracked approved logo source PDF is excluded from this change. Live payments remain disabled.

## Discovery And Classification

Programmatic discovery found 20 HTML route patterns: `/`, `/payments`, `/ask`, `/payment-links`, `/payment-demo`, `/checkout/{link_id}`, `/access`, `/billing`, `/identity`, `/customers`, `/disputes`, `/reconcile`, `/risk`, `/insights`, `/developers`, `/connect`, `/automate`, `/administration`, `/privacy`, `/security`. Receipts are rendered inside hosted checkout; graph exploration is part of Risk; registration, sign-in, MFA and recovery are states of Access.

Automated inventory read 130 source files across backend, UI, migrations, CLI, examples, scripts and tests, parsing Python ASTs and indexing JSON/date renderers. Full inventory: ignored `.artifacts/human-readable-source-inventory.json`. Reviewed the shared UI renderers, route registration, fee journey/receipt builders, billing download, risk evidence, state transitions and existing financial/security/browser tests. Read the requested current project documents. Automated inventory is not a claim of exhaustive manual review of every line.

- Merchant defects: mixed payment accounting list, missing date, awkward missing-customer label, raw dotted event names, ambiguous settlement label, UUID in demo summary, centavo amounts in assistant supporting evidence, raw errors, invoice download HTTP status, title-cased paragraphs and payment-link search empty state.
- Customer defects: receipts lacked a support-reference copy action. Existing product, merchant, recorded amount/date, result guidance and approved receipt logo are retained.
- Authorized technical information: payment IDs, captured policy versions, original events, ledger references, audit data, API scopes, developer payloads and administration evidence remain accessible through existing authorized endpoints/disclosures.
- Intentionally machine-readable: APIs, invoice CSV minor-unit columns, webhook contracts, source enums, reconciliation JSON input and developer examples remain unchanged.
- Security-sensitive: no credential, secret, database, private backup or browser profile was added to Git. Expandable UI grants no extra API permissions.

## Implemented Presentation

`presentation.js` extends the existing VeltraUI contract with fee labels, refund/settlement summaries, customer fallback, original-reference preservation, event descriptions/chronology and safer errors. Currency formatting preserves integer centavos through BigInt, including the maximum safe integer and negative sub-peso amounts. Dates remain explicit Philippine Time; authoritative timestamps are unchanged.

Payment Details groups Payment Summary and Financial Breakdown, then optional Payment History, Refund History and collapsed Technical Details. Exact reference copying is separate from primary information. Saved fee basis points supply the percentage; missing rates produce no invented percentage. Missing allocations and settlements are stated explicitly. Secondary fee-service failure leaves the payment summary and actions available. Request generations prevent an older response replacing a newer selection.

The demo shares fee/event/settlement formatting and removes its primary UUID paragraph; original evidence stays in its technical disclosure. Operations and Access share error formatting. Billing download failure omits the HTTP code. Dispute evidence labels are readable; reconciliation import feedback omits the raw batch ID. Assistant evidence formats monetary values and timestamps without changing source answers or machine classifications. Long static explanatory sentences retain natural sentence capitalization while headings/buttons retain Title Case. Payment Links distinguishes a search miss from an empty account. Receipts can copy their recorded reference without showing it as a heading.

## Browser And Financial Evidence

Tests use disposable synthetic records and temporary SQLite browser databases. Existing PostgreSQL tests use the separate synthetic `payment_links` database on loopback port 55442 and restricted API/worker roles. No persistent user database reset or live processor operation is part of this work.

New browser coverage: seven viewports (320x720, 360x800, 375x812, 390x844, 414x896, 430x932, 1440x900), actual capture, PHP 1,000 / PHP 20 / PHP 980 saved split, no fabricated settlement/customer, partial/full refunds, hidden technical UUID with exact disclosure, safe untrusted text, native modal keyboard containment/Escape/focus restoration, overflow and cross-merchant denial. Existing suite covers checkout/receipt, balanced ledger/reversal, platform-report authorization, simulated settlement matching, remaining modules, branding and MFA.

Screenshots: ignored `.artifacts/human-readable/payment-{width}.png`; representative baseline screenshots use actual Chromium with the four original presentation assets from `7f1f2a6` intercepted in a disposable browser session (`before-payment-390.png`, `before-payment-1440.png`). No generated mockups are used. Existing route/brand/browser suites capture other screens in their established artifact folders.

## Limits And Boundaries

Unknown payment event types use a neutral activity label with their exact code retained in technical evidence; no financial stage is inferred. No short reference is generated. No new technical permissions, accounting logic, backend state, migrations, database policy, approved logo assets or external integration settings are changed. Native dialog checks do not establish full accessibility certification. Developer/admin evidence intentionally retains code and JSON. Exhaustive populated-state coverage of every role/module combination remains beyond the browser suite; route and named workflow coverage must not be mistaken for that claim.

Verification totals and GitHub synchronization are recorded in TEST_RESULTS.md after execution.

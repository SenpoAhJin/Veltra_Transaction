## Merchant Acceptance Update - December 18, 2026

The continuing engineering delivery is documented in [VELTRA_MERCHANT_ACCEPTANCE_DELIVERY_REPORT.md](VELTRA_MERCHANT_ACCEPTANCE_DELIVERY_REPORT.md) and its [explicit role/state matrix](VELTRA_MERCHANT_ACCEPTANCE_MATRIX.json). It adds recoverable synthetic identity steps, atomic initial-evidence dispute creation, generated/disclosed seller and automation references, recorded risk explanations, nine-route English/Tagalog/Taglish decision guidance, dialog focus wrapping and measured text-contrast fixes. Billing and Connect decisions have additional serialization; one-time unpaid invoice cancellation is compatible with the existing API. PostgreSQL settlement import responses restore tenant scope after commit.

An optional dedicated inbox login uses operator merchant assignments and restrictive RLS with narrow grants; existing runtime fallback remains compatible. Six-method fee/allocation, financial races and privilege denials are exercised by new restricted PostgreSQL tests. Exact final test totals and CI evidence are in TEST_RESULTS.md and the delivery report. This checkpoint does not claim exhaustive route/role/state coverage, full localization, actual browser zoom/screen-reader acceptance, independent certification or external approval. VLT-035 and VLT-038 remain PARTIAL. Live processing stays disabled. Earlier entries below retain historical evidence.

# Veltra Full UI Audit

December 18, 2026. Starting commit `94aaae0`. The registered-route inventory is reproduced by `python scripts/audit_business_ui.py` in [VELTRA_FULL_UI_AUDIT.json](VELTRA_FULL_UI_AUDIT.json). It records each UI route, role boundary, source layout, literal API paths, field labels, financial consequences, evidence pattern, priority and remaining acceptance. Static discovery is not equivalent to completed visual or state acceptance.

## Shared Findings And Changes

The established navy shell, approved brand assets, responsive navigation, native dialogs, status regions, text-only untrusted rendering and financial services are preserved. Ordinary PHP entry uses the shared exact parser. Manual record-reference assistance is collapsed, with contextual Ask Veltra links on supported detail dialogs. Backend permissions remain authoritative. Read-only financial memberships are not promoted by navigation or disclosure.

Reconciliation previously demanded a source key, JSON rows, payment IDs and integer centavos. It now offers a bounded CSV/mapping/preview/confirmation workflow and generated test scenarios. JSON remains under Developer JSON Import; owner/finance can import, developer can inspect the disabled tool, viewer/privacy memberships do not receive guided financial import controls. Counts cover latest-100 imported evidence, and no-import state explicitly says nothing has been reconciled. Differences use saved expected amounts; captured remainder accounts for refunds. Generation is labeled derivative, not independent verification.

Payments previously combined amount-in-centavos entry and fixed outcome simulation under generic creation. Amount entry is PHP, fixed outcomes are explicitly **Run Sandbox Simulation**, and **Create Customer Payment** leads to hosted Payment Links. Existing session-stored idempotency and uncertain-response recovery remain intact. Payment Links and Payment Demo reuse the same parser.

Identity previously exposed three `syn_*` inputs. Controlled example choices now generate valid references internally. Confirmation explains capture restriction. Capability copy distinguishes legacy access, current restriction and synthetic review from real KYC. Current requirements and historical reasons remain backed by the original APIs. This is a compact guided submission, not a new production onboarding provider.

Disputes hide the processor reference, filter captured records by actual successful card attempts (retaining supported legacy card simulations), use PHP and reason choices, and explain refunds versus disputes versus transfer mismatches. Existing evidence history remains append-only. Billing prices, Connect fee/payout entry and automation thresholds also use PHP.

## Route Review

| Route | Business Task / Existing Layout | APIs And Inputs / Findings | Evidence And Remaining Acceptance |
|---|---|---|---|
| `/` | Recorded overview, metrics, chart and attention cards | Dashboard, fee summary and latest-100 payments; no invented settlement metric | Existing responsive suite; fuller no-data KPI language review remains |
| `/payments` | Search/list, financial details and actions | Payment intents, confirm/resolve, refunds; PHP simulation; separate collection link | Existing mutation/idempotency/financial-detail suite; before/after capture |
| `/access` | Sign-in, account creation and orientation | Auth, MFA, onboarding; no real identity collection | Existing account-access suite; recovery/delivery production policy remains |
| `/ask` | Tenant-scoped search and explanations | Read-only intelligence; educational answers explicitly have no record lookup | Existing search/security suites plus new EN/Tagalog/Taglish education regression; broad language acceptance open |
| `/customers` | Contact form/list/detail | Synthetic name/email, merchant-scoped customer APIs | Operations layout/XSS/isolation tests; contextual explanation link |
| `/reconcile` | Evidence preparation, overview, batches and investigation | Settlement list/detail/import and captured payment APIs; CSV/controlled generator; JSON disclosure | New populated preview/import/scenario/role tests; independent evidence remains unavailable |
| `/identity` | Controlled examples, requirements, capture explanation and history | Identity state/submit/history, purpose-scoped reviewer API | Submission/restriction browser tests; all review-state visuals remain incomplete |
| `/disputes` | Eligible payment, reason/PHP amount, case/evidence history | Dispute CRUD/evidence, payment attempts; synthetic reference generated | Mutation/isolation tests; multi-step evidence-before-create wizard remains a gap |
| `/billing` | Catalog, subscriptions, invoices, creation forms and clock | Product/price/invoice/subscription APIs; PHP price | Existing real billing workflow acceptance; full failed-renewal/role-state visual matrix open |
| `/connect` | Sellers, allocation history and simulated payout forms | Existing verified test sellers, captured payments, allocations, payouts and audit | Existing allocation/refund/payout invariants; seller reference remains technical |
| `/risk` | Review queue, rule results and relationships | Rule, assessment, review and graph APIs; recorded reasons | Rule flag is not confirmed fraud; all time-window/context presentation remains open |
| `/insights` | Evidence-bound scenarios | Forecast generation/inspection; no calibrated prediction claim | Existing scenario tests; comprehensive usability review remains |
| `/automate` | Rules, approvals, worker records and stop controls | Nonfinancial scenario rules; PHP minimum threshold | Existing lease/approval/kill-switch tests; rule keys remain technical |
| `/security` | MFA, recovery codes, scoped keys, sessions and team | Existing security API; destructive/sensitive actions retain proof and audit | Existing MFA/scope/negative suites; manual screen-reader and full sensitive-action UX review open |
| `/privacy` | Inventory, exports, requests, retention and holds | Existing authorized privacy APIs; no financial/audit deletion | Existing hold/authorization tests; legal policy approval and full state visuals open |
| `/administration` | Authorized cross-merchant oversight | Platform-admin APIs and purpose checks | Owner-denied screen captured; existing authorized API/browser coverage is separate, not all states |
| `/developers` | Webhook/event delivery inspection and docs | Existing endpoints/events/outbox; exact technical evidence retained | Existing delivery/secret-redaction tests; no ordinary merchant financial mutation granted |
| `/payment-demo` | Hosted demo creation, receipt and next actions | Existing links, method attempts, reporting; shared PHP parser | Existing demo/method tests; illustrative fee clearly separated from records |
| `/payment-links` | Create, share, filter and inspect links | Existing management/idempotency API; shared PHP parser | Existing link/checkout compatibility tests; full assistive-technology review open |
| `/payment-methods` | Simulator eligibility/configuration | Existing registry/configuration/report | Six synthetic methods preserved; no real provider availability implied |
| `/checkout/{link_id}` | Customer method selection, progress and receipt | Link-scoped checkout/attempt/action API | Existing six-size success/decline/method/replay tests; no new customer financial permission |
| `/checkout/{link_id}/test-bank` | Test bank approval | Existing synthetic redirect/approval actions | Existing method browser tests; no actual bank acceptance |
| `/docs` | Interactive developer API schema | OpenAPI, technical requests and integer contract | Developer utility, not ordinary merchant form |
| `/redoc` | Read-only developer API reference | OpenAPI | Utility; full visual audit not claimed |
| `/docs/oauth2-redirect` | Documentation framework redirect | Framework utility, no merchant financial workflow | Static discovery only |

## Evidence Limits

`tests/test_operations_browser.py` checks 13 shared operations screens at 320×720, 360×800, 375×812, 390×844, 414×896, 430×932 and 1440×900. It exercises mutations separately from empty layout checks. `tests/test_business_workflows.py` adds actual CSV/scenario/identity and finance/viewer/developer/privacy role cases. Before/after browser evidence replays baseline **source assets**, uses the same real isolated backend and synthetic records, and captures 17 sections at 390/1440. This is a source comparison harness, not a historical production screenshot or static screenshot substitution. Final counts are in TEST_RESULTS.md.

Native labels, details, dialogs, status/error regions and keyboard navigation are retained. Automated overflow checks do not certify WCAG conformance. Color-contrast measurements, complete zoom/reflow/touch and screen-reader acceptance, every role/state permutation and independent design approval remain open. VLT-035 remains PARTIAL.

Figma top-level and Product UI metadata were read. Reconciliation/Identity screenshot requests then hit the Starter-plan MCP limit. Frame names, shared shell structure and design rationale were available; current full-fidelity screenshot/design-context comparison was not. No inaccessible frame rendering or pixel parity is asserted.

This audit identifies scope beyond the delivered workflows. It does not claim every discovered issue has been fixed or every active module fully reviewed line by line. The original task's comprehensive acceptance remains incomplete where explicitly noted.

## Business Workflow Update — December 18, 2026

Current scope and evidence are in [the business workflow delivery report](VELTRA_BUSINESS_WORKFLOW_DELIVERY_REPORT.md), [the UI audit](VELTRA_FULL_UI_AUDIT.md), [the financial language standard](VELTRA_FINANCIAL_LANGUAGE_STANDARD.md), [the merchant workflow guide](VELTRA_MERCHANT_WORKFLOW_GUIDE.md) and [the official Stripe/BSP reference](STRIPE_BUSINESS_WORKFLOW_REFERENCE.md). Registered UI routes are also inventoried in VELTRA_FULL_UI_AUDIT.json using `python scripts/audit_business_ui.py` without database-row access.

Implemented: guided derivative test-settlement generation, bounded CSV parsing/column mapping/preview/confirmation, actual comparison summaries and investigation differences; collapsed compatible JSON import; shared exact PHP conversion across payments, links/demo, disputes, billing, Connect and automation; separate hosted customer collection and fixed-outcome simulation; controlled synthetic verification examples/capture explanations; method-filtered disputes with internal references; educational read-only English/Tagalog/Taglish answers; contextual assistance and progressive disclosure. No payment infrastructure, migration, ledger policy, live-payment setting or real identity collection was introduced.

Restricted PostgreSQL verification passed 70 tests on a disposable PostgreSQL 18 cluster. Final full-suite, browser, GitHub and screenshot evidence are recorded in the delivery report and TEST_RESULTS.md; dated historical counts elsewhere are not this run's result. Figma metadata was accessible, but new screenshots hit the Starter-plan tool limit. VLT-035 remains PARTIAL. Complete role/state visual coverage, independent accessibility/design acceptance, remaining technical seller/rule workflows and broader language coverage remain open. Commercial release and real rails remain disabled.

2026-12-14: Intelligent workspace reuses the established shell/tokens and the supplied patch. Seven-viewport Chromium evidence is under ignored `.artifacts/intelligence-browser/`. No additional Figma frame inspection or complete design/accessibility conformance is claimed. Dedicated Ask Veltra, grouped navigation and progressive disclosure are functional UI changes; see INTELLIGENT_WORKSPACE.md.

## Latest integration evidence — 2026-12-13

High-fidelity design context and screenshots were obtained for Billing `2:233`, Identity `2:354`, Connect `3:2` and Automate `3:80`. Their native HTML/CSS/JavaScript implementations reuse the existing navy sidebar, blue actions, financial cards and responsive shell; API responses replace all design sample records. There were no supplied bitmap/SVG assets in these four responses.

Actual desktop/mobile screenshots were captured and inspected under ignored `.artifacts/operations-browser/`. Seven viewport checks cover 320/360/375/390/414/430 pixels and 1440-pixel desktop, with actual supported actions tested separately. This establishes responsive behavior, not pixel-perfect fidelity or accessibility certification.

The Figma tool returned its Starter-plan call-limit error for Administration `3:182`. Administration/Security therefore use the established shared shell without claiming those frames were translated. Remaining Risk/Graph, Reconciliation, Disputes, Developers and Security refinements require renewed design access. VLT-035 remains PARTIAL. The prior table below describes the earlier checkpoint.


# Figma implementation evidence

Reference: https://www.figma.com/design/zZN9oA8TVOcm9udfh7BsOo

The authorized Figma integration successfully returned page metadata, generated design context and screenshots on 2026-12-13. Implemented screens use those high-fidelity responses, adapted to FastAPI's existing HTML/JavaScript stack without introducing a frontend framework. The inspected implementation frames contain text and native shapes, with no image or SVG downloads supplied or required. System font fallback remains when Inter is not installed; no font fidelity or WCAG certification is claimed.

| Frame | Node | Application route | Evidence/status |
|---|---|---|---|
| Merchant Overview | `2:2` | `/` | Design context and screenshot inspected; reusable navy shell, metrics, chart, attention panel and recent payments implemented. Authenticated database data replaces Figma sample amounts. |
| Payments | `2:123` | `/payments` | Design context and screenshot inspected; filters, date selection, CSV, pagination, details, creation and outcome recovery use actual APIs. |
| Hosted checkout | `3:270` | `/checkout/{link_id}` | Design context and screenshot inspected; merchant/amount from actual link, synthetic success/decline, loading/error, receipt and replay protection. |
| Billing | `2:233` | `/billing` | Existing API-backed console preserved; Figma translation pending. |
| Identity | `2:354` | `/identity` | Existing partial synthetic console preserved; Figma translation and review workflow completion pending. |
| Risk & graph | `2:435` | No product UI | Metadata inspected; Figma translation pending. |
| Connect | `3:2` | Unavailable | Metadata inspected; backend and UI pending. |
| Automate | `3:80` | Unavailable | Metadata inspected; governed backend and UI pending. |
| Administration | `3:182` | Unavailable | Metadata inspected; role-separated workflow and UI pending. |
| Reconciliation | `4:2` | No product UI | Metadata inspected; Figma translation pending. |
| Disputes | `4:90` | No product UI | Metadata inspected; Figma translation pending. |
| Developers | `4:162` | `/docs` provides API docs | Metadata inspected; designed developer console pending. |
| Security settings | `4:232` | Unavailable | Metadata inspected; security controls and UI pending. |
| HCI rationale | `4:302` | Design reference | Metadata inspected; complete board text inspection pending. |

Overview metrics cover all merchant payment records. The chart, search and export deliberately identify their latest-100-record limit. Pending settlement is unavailable because scheduled payouts are not implemented. Open risk reviews count persisted pending reviews. Risk and processing notices show real counts; settlement/webhook alerts from Figma are not copied as invented records. No calibration or real payout claim is made.

The sidebar distinguishes existing routes and unavailable interfaces. Missing features do not become TESTED through a visual implementation. Merchant-scoped payment details include refund history and totals; cross-tenant IDs return 404. Creation keeps an idempotency key after a lost response. Outcome recovery uses the existing locked confirm/resolve services. Hosted checkout stores an attempt key across reloads, disables repeated submissions and keeps a successful link single-use. Public checkout step-up completion and unknown-outcome resolution remain merchant-mediated; no unsupported customer action is exposed.

Browser acceptance starts a separate migrated SQLite sandbox, creates synthetic merchants and uses actual Chromium with mobile/touch emulation. Overview/Payments run at 320×720, 360×800, 375×812, 390×844, 414×896, 430×932 and 1440×900. Hosted checkout tests success and decline at all six phone sizes. Assertions cover page overflow, navigation, real payment creation/recovery, XSS-safe text, filters, export, loading/error recovery, lost-response replay and checkout reload behavior. Tables intentionally scroll within a labeled keyboard-focusable region. Dialogs use native focus containment; forms have labels, status/error feedback and visible focus styles. Manual assistive-technology and comprehensive accessibility audits remain pending.

`veltra preview mobile`, `desktop` and `responsive` open the real local application with Playwright Chromium. `veltra test mobile` executes browser acceptance. Install Chromium before either command; `CLI_GUIDE.md` documents setup and the developer-tools fallback. The coding-agent `testing` command remains a request for an actual rendered mobile view, separate from automated test results.


## Canva Account Access Reference - 2026-12-14

The connected Canva account supplied `DAHdskY08jk`, **Veltra Access Blueprint**
(11 pages). Its full text includes current/target flows, registration decisions,
conditional-MFA states, session/recovery, wireframes, ERD, sequence diagrams,
pseudocode/error matrix, acceptance matrix, and handoff order. Implemented in
`backend/ui/access.html`, `access.css`, `access.js`, and the existing backend.
Desktop uses a navy brand panel beside focused forms; mobile uses a single
column. The accessible Veltra wordmark remains because no approved production
logo export was supplied. Functional mapping is in AUTHENTICATION_FLOW.md.

No Figma write or new Figma inspection was performed in this milestone. No pixel
parity or accessibility certification is claimed. Blueprint terms/password-reset
placeholders were omitted because approved documents/delivery are unavailable;
existing backend MFA and identity policies take precedence over illustrative
diagrams. The standing `testing` command includes real mobile sign-in and
registration screenshots in `.artifacts/access-browser/`.


## Guided Payment Demo UI - 2026-12-15

Inspected the referenced Figma file `zZN9oA8TVOcm9udfh7BsOo` through its connected metadata reader (Product UI canvas, existing desktop/mobile financial screens and HCI guidance). The supplied payment-demo patch supplies the new three-stage composition; this is not a claim of pixel parity or a Figma file update. Retained navy #0D1930, cobalt #376BF1, white and #F5F7FB surfaces, text Veltra branding, static title-case labels and natural explanations. No invented logo or unapproved Canva export was installed. Scoped keyboard/status and seven-width browser checks are recorded in TEST_RESULTS.md; no accessibility certification is claimed.


## Payment Links Management ? 2026-12-16

The supplied Payment Links HTML/CSS/JS was integrated using navy navigation, cobalt actions and neutral financial cards. Mobile navigation stays accessible. Static labels follow the established title-case convention. Actual rendered seven-width evidence is under `.artifacts/payment-links/`; no new Figma inspection, write, pixel parity or accessibility certification is claimed.


## Natural-Language Presentation Update - 2026-12-16

Payment-link expiration presets, Philippine Time formatting, immediate creation feedback, readable checkout receipts and selected workspace labels are implemented. Exact IDs remain available in authorized details; accounting and live-payment settings are unchanged. See [PAYMENT_LINKS.md](PAYMENT_LINKS.md) for behavior, verification evidence and limitations. Approved logo/favicon integration is blocked: no ZIP or production export was found in the recursive workspace search; existing Canva board previews are unsuitable. The current wordmark remains. Broader copy review and full branding acceptance remain pending.


Follow-up review (2026-12-16): repeated the hidden/nested asset search and inspected all five 596 x 336 Canva board previews. No production logo export or archive exists locally; approved logo/favicon installation remains blocked. Development continued with readable Billing, Connect, Automation, Security, Privacy and risk summaries, explicit technical disclosures, date-boundary fixes and pending-checkout guidance. See PAYMENT_LINKS.md for exact asset evidence and remaining limits, and TEST_RESULTS.md for executed verification. Live processing remains disabled.


Original Canva PDF integration (2026-12-16) supersedes the earlier logo blocker: the subsequently supplied `Veltra Logo Design Board.pdf` identifies approved Canva design `DAHdqwy3ht0` and contains original transparent monograms plus native wordmark glyphs. Those objects now provide the shared light/dark application logos, receipt branding, app icon and favicon. No preview crop, tracing, replacement font or bitmap upscaling was used. See PAYMENT_LINKS.md and `backend/ui/brand/manifest.json` for provenance, UI coverage, extraction method and source-resolution limits. Live processing remains disabled.


## Human-Readable Financial UI - December 16, 2026

Payment Details now groups summary and financial facts, uses optional histories and collapsed technical evidence, and stacks at phone widths. This is a source/UI refinement, not a new Figma design import or a claim of pixel-perfect Figma acceptance. Existing approved Canva light/dark/receipt/favicon assets are preserved. Real Chromium screenshots and accessibility checks are described in [HUMAN_READABLE_UI_AUDIT.md](HUMAN_READABLE_UI_AUDIT.md).

## Password-Authenticated Acceptance Follow-Up

The dedicated-worker fixture now provisions an ephemeral generated password for each disposable login and carries it into that login's connection URL. Six dedicated-worker cases passed again in 7.63 seconds with `scram-sha-256` required for the inbox role group on the disposable loopback server. This corrects portability from local trust authentication to CI password authentication without weakening RLS or committing credential values. It overlaps the 546-test regression and is not an additional unique-test total.

# Veltra Merchant Acceptance Delivery Report

December 18, 2026, Asia/Manila. Baseline `b39ac44`; fetched `origin/main` matched the local branch. The five original untracked user items are preserved. Live processing remains disabled. This report describes verified engineering slices, with remaining acceptance stated explicitly.

## Delivered Behavior

Identity now guides the owner through purpose, controlled business, representative and ownership examples, review, submission consequences and recorded review tracking. Native fieldsets, announced progress, Back/Next validation and account-scoped session drafts support interruption recovery. Generated references remain stable until confirmed submission. A reload after a lost submission response reads the recorded case instead of submitting again. The original backend review state machine, requirements, capture restrictions and legacy-access policy remain authoritative. Real names, IDs and documents are not collected.

Disputes guide eligible captured test card selection, payment review, reason, exact PHP amount, controlled synthetic evidence and final confirmation. Optional initial `evidence` extends the existing API compatibly; case, evidence and outbox events commit together. Merchant serialization protects reference retries. Replays compare the original amount/reason/evidence before current refund eligibility, so later refunds do not turn a committed creation into a failed replay. Blank/invalid evidence creates no case. Later evidence remains append-only. Read-only memberships receive inspection without creation/evidence forms. These are synthetic cases, not bank/card-network disputes.

Connect generates seller references and retains exact references in a disclosure. Copy explains gross, fees, allocations, refund compensation, debt and simulated payouts. Account restrictions share merchant serialization with automatic allocations. Risk records show observed values, historical thresholds, policy versions and time context; review dialogs expose recorded causes and distinguish flags from confirmed fraud. Automation offers policy selection, trigger, amount condition, scenario action, horizon, approval requirement and status. Exact keys remain in technical disclosures. Existing approval enforcement, nonfinancial action boundary and stop control remain intact.

Nine priority routes offer fixed workflow guidance in English, Tagalog and Taglish, including payment/refund guidance. Business names, immutable evidence, identifiers and payloads are untouched. This does not claim complete localization of every contextual message or independent native-language review.

Shared operations refreshes now render serially; a regression triggers overlapping real backend reads and verifies one subscription card. Billing serializes payment, subscription and clock decisions before idempotency/state reads. A compatible cancellation endpoint and UI control void unpaid one-time invoices with a reason and audit event; paid invoices require refunds, and recurring invoices use subscription cancellation. A payment/cancellation race yields either one paid invoice or one void invoice without capture. PostgreSQL settlement responses now restore tenant scope after commit before reading saved rows.

## Inbox Privileges

`scripts/postgres_inbox_role.sql` provisions a separate NOLOGIN privilege group and operator-owned login-to-merchant assignment table. It keeps forced tenant RLS and adds restrictive assignment policies. The inbox cannot use changed tenant GUCs to select unassigned merchants. Session/password/MFA/API-secret tables receive no grants. Verification reads are limited to merchant/state/expiry columns; capture and review serialize on the merchant row. Ledger history receives necessary capture INSERT/SELECT grants, with no UPDATE/DELETE grants. Worker financial insertion remains a trusted backend operation within the assigned tenant, not a SQL-client authorization mechanism for arbitrary financial actions.

`INBOX_DATABASE_URL` selects a dedicated, cached connection pool in both inbox launchers. Startup refuses runtime/outbound memberships when this option is used. Private staging accepts a separate `VELTRA_INBOX_ENV_FILE`, retaining the previous runtime-file fallback. The dedicated process should receive only its own connection credentials. Existing local runtime fallback is preserved for compatibility; deploying the narrow role requires explicit operator provisioning and assignments. No existing user database or deployed login was altered by this acceptance run.

## Executed Evidence

Final local regression: **546 passed, 0 failed, 0 skipped**, 795.10 seconds, one upstream Starlette/AnyIO deprecation warning. Command: `.venv312/Scripts/python.exe -m pytest -q --junitxml=.artifacts/merchant-verified.xml`, with disposable PostgreSQL 18 restricted API/outbound logins and the disposable owner URL for dedicated-role provisioning tests. Marked subsets overlap: 85 PostgreSQL, 104 financial, 98 security and 112 e2e..

The fetched baseline also had a successful [GitHub Actions run 50155333254](https://github.com/SenpoAhJin/Veltra_Transaction/actions/runs/50155333254).

The initial interim regression passed 513 tests with no failures or skips in 678.58 seconds. It preceded the final acceptance additions and is not the final-tree count. Focused runs overlap the full regression and must not be added together. A second interim run overlapped edits and reported 543 passed, two browser failures and no skips in 793.39 seconds. One failure used the superseded automation title assertion; the other exposed overlapping page refreshes rendering a single persisted subscription twice. The render queue and regression address that defect. A focused billing check passed afterward. The final run below supersedes these interim results. Final detailed evidence is recorded in TEST_RESULTS.md.

The full run began before the last UI/test refinements. Final focused verification additionally passed the overlapping-refresh billing regression (1 test), eligible-dispute/operations workflows (2 tests), explicit seven-size wizard keyboard/recovery checks (7 tests), and populated baseline/current screenshot comparison (2 tests). These overlap and are not additional unique totals. Fresh-checkout GitHub CI verifies the exact pushed tree.

128 retained Chromium PNGs and the accessibility observations are under ignored `.artifacts/merchant-acceptance/`. Before/after source comparisons under `.artifacts/business-workflows/` now replay `b39ac44` source assets against the same isolated real backend and synthetic records. The comparison contains 68 PNGs across 17 sections at 390 and 1440 pixels, with synthetic cases, fees/allocations, rule results, policies, invoices and review status populated. These are source comparisons, not historical production screenshots or pixel-parity evidence. The 22-route observation captured zero findings from its limited solid-surface text contrast algorithm, no observed layout overflow at the two reflow widths, and 68 small-target observations requiring context/manual assessment. It excludes gradient/image contrast. The explicit role/state/viewport map is [the acceptance matrix](VELTRA_MERCHANT_ACCEPTANCE_MATRIX.json).

## Remaining Acceptance And Dependencies

The eight-role subset and eight recorded identity states do not establish every route/role/state permutation. Existing suites separately exercise payment processing/success/failure, expiration, permission/validation errors, worker crashes and methods. Manual screen-reader assessment, actual browser 200/400 percent zoom, all populated tables/states, complex-background contrast and independent visual review remain open. Reflow observations at equivalent layout widths are not actual browser zoom acceptance. Target-size observations need contextual evaluation for inline links, native controls and surrounding labels.

The language guidance catalog is bounded and needs independent product/native-language review; full dynamic message-state localization remains open. Broader deterministic financial interleavings and sustained mixed-operation load remain engineering work. Dedicated worker provisioning and grant drift require deployment ownership and independent review. Provider access, legal/commercial approval, actual KYC, bank evidence, durable key custody and off-site operational acceptance remain external gates. VLT-035 and VLT-038 remain PARTIAL. No automated test result is accessibility certification, security approval or authorization to enable live rails.

## Git Delivery

Code and documentation use normal commits and a non-force push to `main`. Exact commit, remote HEAD and GitHub Actions results are recorded after delivery verification; no successful push or CI result is anticipated here.

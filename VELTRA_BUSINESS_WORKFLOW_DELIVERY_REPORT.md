## Merchant Acceptance Update - December 18, 2026

The continuing engineering delivery is documented in [VELTRA_MERCHANT_ACCEPTANCE_DELIVERY_REPORT.md](VELTRA_MERCHANT_ACCEPTANCE_DELIVERY_REPORT.md) and its [explicit role/state matrix](VELTRA_MERCHANT_ACCEPTANCE_MATRIX.json). It adds recoverable synthetic identity steps, atomic initial-evidence dispute creation, generated/disclosed seller and automation references, recorded risk explanations, nine-route English/Tagalog/Taglish decision guidance, dialog focus wrapping and measured text-contrast fixes. Billing and Connect decisions have additional serialization; one-time unpaid invoice cancellation is compatible with the existing API. PostgreSQL settlement import responses restore tenant scope after commit.

An optional dedicated inbox login uses operator merchant assignments and restrictive RLS with narrow grants; existing runtime fallback remains compatible. Six-method fee/allocation, financial races and privilege denials are exercised by new restricted PostgreSQL tests. Exact final test totals and CI evidence are in TEST_RESULTS.md and the delivery report. This checkpoint does not claim exhaustive route/role/state coverage, full localization, actual browser zoom/screen-reader acceptance, independent certification or external approval. VLT-035 and VLT-038 remain PARTIAL. Live processing stays disabled. Earlier entries below retain historical evidence.

# Veltra Business Workflow Delivery Report

December 18, 2026, Asia/Manila. This delivers the implemented workflow changes described below; it is not a claim that the entire requested overhaul or independent certification is complete.

| Delivery Item | Evidence |
|---|---|
| Starting Commit | `94aaae0c8c28f8c7c6d1d40cb08f1ea3804b46c4`, branch `main`; baseline GitHub run `50054238046` succeeded |
| Final Code Commit | `2a49cb9b7ca1365012d8c5a5b9f67b892ecc9708`; a subsequent documentation commit records this evidence. Exact delivered remote HEAD is reported in the delivery response. |
| Routes Audited | 25 registered UI/documentation routes in `VELTRA_FULL_UI_AUDIT.json`; source-derived discovery, not a complete role/state acceptance claim |
| Roles Exercised | New Chromium reconciliation checks: owner, finance, viewer, developer, privacy_officer. Existing Chromium operations tests also exercise platform_reviewer and platform_admin; not every role on every screen. |
| Changed Pages | Reconciliation, Payments, Identity, Disputes, Billing, Connect, Automate, Payment Links, Payment Demo, Ask Veltra; shared navigation/disclosures and explanatory copy also affect the operations shell |
| Technical Inputs | Source key/JSON moved to collapsed import tools; payment/dispute/price/fee/payout/threshold centavos replaced with PHP; identity and dispute references generated internally; manual explanation reference progressively disclosed |
| Guided Workflows | Test settlement scenarios; CSV selection/mapping/preview/confirmation; controlled synthetic verification submission; separate hosted collection and fixed outcome simulation; supported-method dispute selection |
| Backend Contracts | Existing structured JSON settlement and integer-money APIs preserved. Ask Veltra adds explicit educational response classification. No schema migration or financial service rewrite. |
| Migration Head | `0020_inbox_worker` |
| Financial Boundaries | Recorded fee snapshots, refund limits, balanced ledger, existing source/hash/idempotency, tenant isolation, worker recovery and method capabilities retained; final regression evidence below |
| PostgreSQL | 70 passed, 435 deselected, 0 skipped, 273.05 seconds in the restricted-only run. Disposable PostgreSQL 18, separately provisioned non-superuser/non-BYPASSRLS API and worker logins, original grant script and migrations. |
| Focused Tests | 42 passed in browser/mobile/branding/new-workflow run; 16 passed in operations mutation/branding follow-up; 16 passed in shared parser/link/demo regression; 19 passed in intelligence/workflow regression. These overlap and must not be added together. |
| Full Suite | 512 passed, 0 failed, 0 skipped, 930.02 seconds against disposable restricted PostgreSQL. Categories overlap: 180 Chromium tests, 70 PostgreSQL-marked, 89 financial-marked, 92 security-marked. |
| Browser Evidence | Actual Playwright Chromium, isolated migrated synthetic APIs. Seven requested viewport sizes covered by existing operations/payment tests. New CSV/scenario/identity/repeated-click and membership tests exercise actual responses. |
| Screenshots | 68 before/after PNGs across 17 sections at 390/1440 in ignored `.artifacts/business-workflows/`; additional populated reconciliation/identity captures and existing seven-width operations/checkout evidence. Assets are local evidence and are not committed. |
| Before Comparison | Baseline source assets from `94aaae0` replayed in Chromium against the same actual isolated backend and synthetic records. Other section assets remain current where unchanged. This is not historical production evidence. |
| Accessibility | Native labels/dialogs/details, status/error announcements, existing keyboard navigation and overflow assertions. No independent WCAG, full contrast, zoom/reflow or screen-reader certification. |
| Figma | Product UI metadata inspected, including shared desktop shell and HCI frames. New Reconciliation/Identity screenshot calls blocked by Starter-plan tool limit. No new rendered-frame comparison or pixel parity claim; VLT-035 PARTIAL. |
| GitHub CI | Baseline success independently verified. The exact post-push run URL and conclusion are recorded in the delivery response; [workflow history](https://github.com/SenpoAhJin/Veltra_Transaction/actions/workflows/ci.yml) is authoritative for later changes. |
| Live Processing | Disabled. No Stripe credentials/account, provider transaction, real identity collection, bank transfer or settlement assertion introduced. |

## Implementation And Verification Notes

The PHP parser validates decimal text and uses BigInt before conversion to safe integer minor units. Rendering retains exact integer formatting, and invalid or missing values do not become zero. Existing payment/link idempotency survives uncertain creation outcomes. Settlement preview writes nothing. Confirmation uses a stable SHA-256 source fingerprint of the validated, normalized rows and the immutable server request-hash contract, with repeated clicks disabled. Identical mapped evidence retains its source across reload/reselection; this fingerprint is not the original file-byte hash or independent verification. Files are limited to 1 MB, 1,000 records and 20 columns; values are rendered as text. Server classification and tenant rules remain authoritative.

Generated settlement scenarios are derivative examples, clearly labeled, with matching, mismatch, duplicate and unknown-payment cases. Refund-adjusted remaining captures are used for generation. Imported totals/counts are bounded to current API results and do not claim full missing-payment detection. An entirely empty import history explicitly says no comparison occurred.

Synthetic verification uses controlled examples and generated references only. It preserves backend enrollment/restriction and reviewer decisions. Legacy simulator access is explicitly not verification. Review history and due requirements come from recorded responses. No actual KYC, charge or payout eligibility is implied.

The dispute UI inspects actual successful method attempts, permits supported cards/legacy simulations, hides the generated processor reference and retains it for retries. The server still enforces method and refund-adjusted limits. Existing case evidence is appended through the original API. A complete pre-submission evidence wizard remains unfinished.

Educational answers have `EDUCATIONAL` presentation, no facts, no summary and a no-record-lookup source. They remain local and read-only. Exact capture-capability questions separately inspect the current merchant's verification state and distinguish absent-case legacy access from enrolled restrictions; recorded cases retain evidence links. Contextual record links are limited to verified customer/dispute/invoice mappings, avoiding confusion between risk review IDs and risk assessment IDs. Final focused checks passed 18 intelligence/capability tests and 17 operation/intelligence tests, plus the guided workflow's supported-card/bank-rejection check. These overlap the full suite and are not additional unique-test totals.

## Remaining Limitations

The complete requested role/state acceptance matrix, every populated screen variant, full active-code line-by-line review, full visual/design acceptance and independent accessibility assessment are not established. Some seller references, automation rule keys, reviewer/admin identifiers and advanced operations remain technical. The compact identity form is not a full multi-page wizard. Dispute evidence is appended after case creation rather than collected in a complete guided pre-submission flow. The global language review is incomplete. No new authoritative bank/payout data source exists.

Additional independent work remains for provider/legal eligibility, actual operating-model approval, real KYC requirements, bank reconciliation, off-site operational readiness and commercial release. Existing application data and the user's five untracked workspace items are preserved. Test databases and generated screenshots remain outside commits.

## Final Verification

The combined local command was `.venv312/Scripts/python.exe -m pytest -q --junitxml=.artifacts/business-full.xml` with disposable PostgreSQL API/worker URLs configured privately. All 512 tests passed, with one dependency deprecation warning. This includes 180 tests that launch Chromium or use the real browser fixture, all 70 PostgreSQL tests and the financial/security marked subsets above; categories overlap.

Final narrow changes were also exercised separately: 25 guided-workflow/operations tests passed in 124.09 seconds; 18 intelligence/capability tests passed; the final investigation-link mutation test passed in 13.09 seconds. The full run and narrow refinements overlapped, so the post-push CI run is the fresh-checkout verification of the exact final tree. Source validation passed for 139 Python modules and 16 JavaScript files, Git whitespace and credential patterns. No acceptance test was removed or skipped to obtain these results.

The first unconfigured run overlapped UI edits and reported 428 passed, 5 obsolete-locator failures and 70 PostgreSQL skips. Those locators and their PHP-value fixtures were updated without removing their financial assertions; the configured combined run above supersedes it. The separate restricted-only run passed all 70 PostgreSQL tests. This is not a claim that the historical reported 503-test baseline was independently re-run unchanged.

Source and documentation are delivered through normal commits and a normal push, preserving history and the five original untracked items. Exact remote HEAD and the post-push Actions conclusion are reported in the delivery response after those operations, rather than anticipated here. Generated databases, logs, JUnit and screenshots are ignored local artifacts.

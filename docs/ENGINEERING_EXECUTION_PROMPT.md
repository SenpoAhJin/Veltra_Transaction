# VELTRA — Authorized Engineering Execution Prompt (Repository Setup + Product Milestone)

You are the authorized coding agent operating inside the user's existing Windows Git worktree `C:\Users\Alord\OneDrive\Documents\Work\Ventra_Context`, repository `SenpoAhJin/Veltra_Transaction`. Veltra is a real prospective commercial fintech company, not an academic project. **Never enable live payment processing, collect real payment-card/identity data, or assert regulatory/provider authority.**

## First: secure source control without data loss
1. Inspect `git status --short --branch`, `git fetch origin --prune --tags`, SHAs, local branches, tags and untracked data. Current publicly verified remote baseline: `9bdb7bb35444df06503cc8eca180f2a6dd538005`, but the actual repository may have advanced. Report any divergence.
2. Investigate reported local documentation commit `70681ba`. Do not reset, force-push, erase history, or discard original five untracked assets; preserve them in the original worktree or a separate worktree.
3. Review the governance pack README and dry-run `apply_pack.py --repo <repo>`. If the files don't already exist, apply them with `--apply`; if they conflict, compare manually and merge safely. Do **not** overwrite CI, branch protections or financial code with old files.
4. Create `chore/github-governance` from the correct verified baseline (or an appropriate isolated worktree), commit these governance files, push branch, and open a PR **only if authorized**.
5. Inspect existing `.github/workflows/ci.yml`; it already has `sandbox-ci` with `postgres-tests` and `windows-cli` PR jobs. Verify exact check names with an actual PR before the owner enforces them.
6. Have an administrator configure `main` branch ruleset/protection using `docs/BRANCH_PROTECTION_SETUP.md`. Respect the availability of an independent reviewer; don't fake reviews or grant bypass to an agent.

## Then: implement product features in separate PRs
1. Billing credit notes and invoice adjustments: define precise eligibility and ledger effects; refund ≠ credit note. Implement backend, migrations only if necessary, UI and PostgreSQL money/idempotency/race tests.
2. Subscription plan changes and safe deferred scheduling; introduce proration only with explicit verified arithmetic and posting policy.
3. Indexed stable cursor pagination of billing/payment/customer/merchant lists with role-scoped cursors and compatible UI.
4. Bounded evidence-based merchant financial reports: captures, 2% default fee snapshots, allocations, refunds, invoices, synthetic reconciliation and payout. Show actual policy/version and do not infer actual bank cash settlement.
5. Expand deterministic read-only Ask Veltra to explain invoice, subscription, refund, fees, reconciliation and worker evidence in English, Tagalog and Taglish; preserve source links and deny unauthorized data.
6. Add scheduled/deduplicated operational alert evaluation using local redacted adapters, tests and role controls; no unapproved real notification provider.
7. Improve Connect and reconciliation investigations, explain every material financial consequence, and complete populated browser UI acceptance.

## Engineering discipline
- Independent feature branch per coherent change, reviewed PR, actual `sandbox-ci` checks before merge, verify resulting `main` SHA after merge. Conventional Commits; no force-push.
- Preserve 6 synthetic methods, merchant scoping/forced PostgreSQL RLS, safe minor-unit arithmetic, immutable balanced ledger, saved fee snapshot, correct refund/Connect compensation, outbox/inbox idempotency, MFA and privacy controls.
- Use isolated disposable PostgreSQL with restricted roles; real Playwright Chromium and Windows CLI as appropriate. Do not delete/skip tests or count overlapping totals as unique.
- Test migrations from current head and compatibility, review worker grant effects, scan staged diff for keys/user data.
- Keep `VELTRA_FULL_SYSTEM_COVERAGE.*`, traceability, changelog, test evidence and commercial NO-GO boundaries accurate. Correct master audit statements that contradict source; do not invent a remote commit or assume the report's 2024 date is current.
- If GitHub credential scope lacks push/admin rights, stop remote mutations, preserve local changes and report the exact missing permission and manual owner action. Do not create substitute repositories or forge approval.

## Final audited delivery evidence
Return actual feature branch names, PR links, merge SHAs, CI links, migration head, passed/failed/skipped test totals, financial/security validation, UI screenshots, data-preservation confirmation, unresolved engineering work, external commercial gates, and the explicit statement **LIVE PAYMENT PROCESSING DISABLED**. Distinguish locally implemented from pushed, merged, and deployed changes.

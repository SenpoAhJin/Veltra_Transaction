# GitHub Branch Ruleset Setup — Administrator Action Required

**Observed baseline (December 19, 2026):** `main` at `9bdb7bb35444df06503cc8eca180f2a6dd538005`, branch protection false, rulesets list empty, `sandbox-ci` active with `postgres-tests` and `windows-cli` jobs. This pack DOES NOT configure GitHub settings.

1. Confirm repository visibility/plan and review ownership in GitHub Settings.
2. Open **Settings → Rules → Rulesets → New branch ruleset** (or Branches → Add branch protection rule).
3. Target default branch `main`; require pull request before merge, block force pushes and deletion, and require conversation resolution.
4. Require status checks for `postgres-tests` and `windows-cli` using the exact names/IDs GitHub displays **after a PR run**. Avoid enabling enforcement before verifying these checks are reported on PRs.
5. Require at least one **independent** human approval only if such a reviewer is available; a sole developer cannot approve their own PR as independent review. Establish an explicitly documented transitional review process otherwise.
6. Consider dismissing stale approvals and requiring the latest push to be approved when reviewer capacity exists.
7. Use limited bypass access and keep branch rules in active enforcement after a successful dry-run/test PR.
8. If adopting a merge queue, add `merge_group` trigger to applicable required workflows before enforcing it.
9. Require an approved release process and migration/financial review before commercial deployment; no automatic production deployment from a green PR.
10. Verify the ruleset with a real test PR, then record its URL, ruleset ID, check names and effective behavior.

Do not disable tests or require nonexistent checks to force a result. Administrator rights are necessary; read-only connectors cannot enact rules.

Official docs:
- https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/creating-rulesets-for-a-repository
- https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches

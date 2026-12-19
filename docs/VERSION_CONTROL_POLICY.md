# Veltra Version Control Policy

**Scope:** `SenpoAhJin/Veltra_Transaction`, `main` default, sandbox-only commercial platform.

## Principles
- Preserve existing Git history and all five originally untracked user items (where present).
- Verify local and remote SHA and worktree before any edit. Investigate the reported local-only `70681ba` audit commit; do not claim it exists remotely without proof.
- Use short-lived `feature/`, `fix/`, `security/`, `docs/`, `test/`, or `chore/` branches from current `origin/main`; use separate worktrees for concurrent agents.
- Prefer small, reviewable PRs. Do not push feature code straight to `main` as routine practice.
- Follow Conventional Commits, e.g. `feat(billing): add invoice credit notes`.
- Never force-push `main`, destroy local-only commits, or rewrite published ledger history.
- Review staged changes; never commit user DBs, secrets, MFA keys, backups, browser artifacts, or private CI logs.
- Add a migration revision only when needed; do not edit an already-applied migration.

## Start of session (inspect only)
```bash
git status --short --branch
git remote -v
git fetch origin --prune --tags
git rev-parse HEAD
git rev-parse origin/main
git log --oneline --decorate -15
git diff --check
git ls-files --others --exclude-standard
```
If dirty or diverged, investigate. Use a new worktree rather than resetting.

## Feature lifecycle
1. Open a scoped GitHub issue (optional for trivial fixes, required for consequential finance/security changes).
2. Branch from verified `origin/main`, after preserving all local work.
3. Implement API, services, migrations and tests together; respect forced RLS and simulated-only payment processing.
4. Run targeted and full restricted PostgreSQL tests as appropriate. Record actual execution, not historical counts.
5. Check `git diff --check`; stage files explicitly and inspect `git diff --cached`.
6. Push feature branch, open PR using `.github/PULL_REQUEST_TEMPLATE.md`.
7. Ensure `sandbox-ci / postgres-tests` and `sandbox-ci / windows-cli` (verify exact check names from a recent PR) complete on the PR SHA.
8. Obtain a qualified human reviewer when available; never simulate an independent approval.
9. Merge using approved repository policy; verify the resulting `main` SHA and its own CI success.
10. Create a pre-release tag only for an intentionally versioned, verified milestone; no tag implies production clearance.

## Release boundary
Live processing, real identity verification, external funds movement and regulatory approvals are separate gates. A green CI result or tag does not authorize them.

## Hotfix and recovery
For published code, use a reviewed `hotfix/` PR or `git revert` as applicable. Code revert is not an Alembic downgrade and does not reverse completed financial postings. Consult migration and recovery runbooks before rollout.

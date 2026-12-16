## Integration commands

- `veltra security init`: initialize ignored local MFA key once; preserve existing key.
- `veltra worker automate once <merchant-uuid>` or `veltra worker automate run <merchant-uuid>`: tenant-scoped approval worker; use the restricted API database connection. Webhook worker commands remain unchanged.
- `veltra doctor`: live API/frontend probes plus actual database connectivity, current migration head and PostgreSQL role/RLS observations. It reports worker liveness as unobserved unless independently established.
- `veltra preview mobile|desktop|responsive` and `veltra test mobile` remain supported. The chat command `testing` requests the actual latest mobile rendering.


# Veltra CLI guide

The Windows current-user install is available through the `veltra` command. Start in a new terminal after installing. The command discovers the configured workspace or accepts `--project <path>`.

| Command | Purpose |
|---|---|
| `veltra status`, `veltra doctor` | Inspect workspace and sandbox API health.
| `veltra start`, `stop`, `restart`, `open`, `logs --follow` | Manage the loopback API and inspect logs.
| `veltra preview mobile` | Check/start the local API and open the actual application in Chromium at 390 × 844 with touch/device emulation. Close the browser to return to the terminal.
| `veltra preview desktop`, `veltra preview responsive` | Open 1440 × 900, or separate 360/390/768/1440 contexts. Each context has an independent sign-in session.
| `veltra db migrate`, `db status` | Apply migrations and inspect Alembic revision.
| `veltra db backup` | Create a verified SQLite backup under `backups/`.
| `veltra db restore <backup> --confirm RESTORE` | Restore a workspace backup after stopping services.
| `veltra db reset --confirm RESET` | Back up then recreate the local SQLite schema.
| `veltra sandbox seed` | Create repeatable synthetic merchant, customer and payment data.
| `veltra worker once` | Enqueue pending outbox events and attempt one due webhook delivery.
| `veltra worker run` | Run the sandbox webhook worker until interrupted.
| `veltra test [unit|integration|e2e|security|financial|mobile]` | Run the selected marked pytest suite. `test mobile` runs actual headless Chromium workflows; it is separate from preview.
| `veltra modules`, `veltra progress` | Report implementation inventory and status.
| `veltra git status`, `git log`, `git fetch`, `git doctor` | Inspect local/remote history, synchronization and GitHub authorization.
| `veltra git push` | Push committed changes only to the authorized Veltra repository; checks destination, tree state, history for common secret patterns and remote fast-forward status, then verifies the remote commit.

Webhook destinations must resolve to loopback. Deliveries are at-least-once; receiver code should validate `Veltra-Signature` and deduplicate on `Veltra-Event-Id`.

Install browser tooling with `.venv312/Scripts/python.exe -m pip install -r requirements-dev.txt`, then `.venv312/Scripts/python.exe -m playwright install chromium`. If browser rendering is unavailable, open the printed local URL, use browser developer tools and enable device emulation at 390 × 844 or 360 × 800. The CLI reports this fallback without claiming it applied emulation. Startup uses the existing managed API and migration command; PostgreSQL migrations require the owner identity, with the API subsequently running as its restricted role.

In the coding-agent session, `testing` means show the actual latest mobile UI at 390 × 844, with a 360 × 800 check; `testing checkout`, `testing payments`, `testing billing`, `testing identity`, `testing desktop`, and `testing responsive` select the real route/viewport. Use an actual merchant-created payment link for checkout. Missing screens must remain labeled unavailable. `run tests` means automated tests instead. Capture real browser screenshots when an interactive preview cannot be shared.

`git doctor` reports the active GitHub CLI identity and repository write permission when `gh` is installed. `git push` will not bypass a read-only account or repository rules. After a successful fetch or push, the CLI records the synchronization check time in the current user's Veltra config.


For the account-access milestone, `testing` also shows the real Sign In and
Create Account screens at 390 x 844, with 360 x 800 verification. Automated
Chromium captures are under `.artifacts/access-browser/`; these are actual
renderings, not terminal-test substitutes. Existing preview commands remain.

## Startup Recovery - 2026-12-16

`veltra open` now starts the registered local application when needed, waits for the existing sandbox health verification, and opens the dashboard only after readiness. The interactive command center includes **Start Veltra And Open Dashboard**. Both dashboard menu actions use the same checked startup path. Browser launch failure prints the usable URL and returns failure.

Startup readiness uses a 15-second monotonic deadline (an in-flight probe may take up to two additional seconds). On timeout the managed PID is retained for inspection and safe stopping; use `veltra logs`, `veltra doctor`, then `veltra stop` before retrying. An unexpected service on port 8000 is left untouched. Startup is on demand; it does not install an operating-system login service or an automatic restart loop.

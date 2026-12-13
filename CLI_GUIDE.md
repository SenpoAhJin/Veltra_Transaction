# Veltra CLI guide

The Windows current-user install is available through the `veltra` command. Start in a new terminal after installing. The command discovers the configured workspace or accepts `--project <path>`.

| Command | Purpose |
|---|---|
| `veltra status`, `veltra doctor` | Inspect workspace and sandbox API health.
| `veltra start`, `stop`, `restart`, `open`, `logs --follow` | Manage the loopback API and inspect logs.
| `veltra db migrate`, `db status` | Apply migrations and inspect Alembic revision.
| `veltra db backup` | Create a verified SQLite backup under `backups/`.
| `veltra db restore <backup> --confirm RESTORE` | Restore a workspace backup after stopping services.
| `veltra db reset --confirm RESET` | Back up then recreate the local SQLite schema.
| `veltra sandbox seed` | Create repeatable synthetic merchant, customer and payment data.
| `veltra worker once` | Enqueue pending outbox events and attempt one due webhook delivery.
| `veltra worker run` | Run the sandbox webhook worker until interrupted.
| `veltra test [unit|integration|e2e|security|financial]` | Run the selected marked pytest suite.
| `veltra modules`, `veltra progress` | Report implementation inventory and status.
| `veltra git status`, `git log`, `git fetch`, `git doctor` | Inspect local/remote history, synchronization and GitHub authorization.
| `veltra git push` | Push committed changes only to the authorized Veltra repository; checks destination, tree state, history for common secret patterns and remote fast-forward status, then verifies the remote commit.

Webhook destinations must resolve to loopback. Deliveries are at-least-once; receiver code should validate `Veltra-Signature` and deduplicate on `Veltra-Event-Id`.

`git doctor` reports the active GitHub CLI identity and repository write permission when `gh` is installed. `git push` will not bypass a read-only account or repository rules. After a successful fetch or push, the CLI records the synchronization check time in the current user's Veltra config.

# Veltra sandbox prototype

Veltra is an original financial infrastructure prototype. This repository is a sandbox implementation only: it does not connect to a payment processor, hold funds, or perform live financial operations.

## Run locally

1. Create and activate a virtual environment with Python 3.11 or 3.12.
2. Install dependencies: `python -m pip install -r requirements-dev.txt`.
3. Apply the database migration: `python -m alembic upgrade head`.
4. Start the API: `python -m uvicorn backend.app:app --reload`.
5. Open `http://127.0.0.1:8000/` for the local merchant console and `/docs` for OpenAPI.

The local default is SQLite so the prototype can run without PostgreSQL or Docker. For PostgreSQL, start `docker compose up -d db`, set `DATABASE_URL=postgresql+psycopg://veltra_app:local_only_change_me@localhost:5432/veltra`, then run the migration. The migration chain and a sandbox API flow were verified on a disposable local PostgreSQL 18 cluster; this is not production database hardening. `requirements.lock.txt` captures the verified dependency set.

Do not use synthetic records or SQLite for deployment. Live mode is intentionally unavailable.

## Veltra CLI on Windows

From PowerShell, install the current workspace for the current user:

```powershell
.\scripts\install-veltra.ps1
```

Open a new PowerShell or Command Prompt window, then run `veltra --help`. The command is available from any directory, discovers this workspace from user configuration, and is case-insensitive on Windows. The installer changes only the current user's PATH and `%LOCALAPPDATA%\Veltra\config.json`; it does not require administrator rights or change the PowerShell execution policy. It uses text launchers because application control blocked the generated Python executable in the current environment.

Useful commands include `veltra`, `veltra status`, `veltra doctor`, `veltra start`, `veltra stop`, `veltra open`, `veltra logs`, `veltra db migrate`, `veltra test`, `veltra worker once`, `veltra worker run`, `veltra modules`, and `veltra progress`. `veltra config set-project <path>` registers another workspace. The default project is sandbox-only and binds the API to loopback.

SQLite database backup/restore/reset and synthetic seeding are available with safeguards. Billing and most future product commands remain unavailable. `veltra git push` is guarded and currently reports that the connected GitHub account lacks write access to the authorized repository. On Linux and macOS use the lowercase command name; executable lookup is case-sensitive there.

## Included slice

- Merchant registration and password login with bearer sessions.
- Merchant scoped customers and payment intents.
- Reusable merchant-created, single-use hosted sandbox payment links.
- Deterministic payment simulator, idempotent creation/confirmation, and captured/declined outcomes.
- Balanced ledger posting on simulated capture (append-only at the API layer; database enforcement remains unfinished).
- Transactional outbox with a separate durable webhook worker, HMAC-signed requests, retry scheduling, delivery history, dead-letter state and authorized replay. Delivery is at-least-once; receivers should deduplicate on the stable `Veltra-Event-Id`.
- Partial refunds with refundable-balance checks and balancing ledger entries.
- Database-derived dashboard totals and a simple responsive merchant console.
- Read-only, merchant-scoped financial assistant with query provenance (no LLM or generated SQL).

Run `veltra db migrate` before `veltra worker run`. Use `veltra worker once` for a single poll/attempt. Webhook destinations are limited to HTTP loopback addresses; redirects are disabled. See `IMPLEMENTATION_STATUS.md`, `REQUIREMENTS_TRACEABILITY.md`, and `KNOWN_LIMITATIONS.md` for verified scope and gaps.

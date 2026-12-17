# Private synthetic deployment and supervision

This configuration extends the existing API and workers. Live processing remains unavailable. It does not install a Windows service, publish a payment service, provision a cloud account, or claim reboot recovery.

## Process and credential boundaries

`python -m backend.service_supervisor --port 8000` runs a foreground loopback API and three owned worker children. It requires a migrated database, `DATABASE_URL`, a separate `WORKER_DATABASE_URL`, explicit comma-separated `VELTRA_SERVICE_MERCHANT_IDS` UUIDs, and a private `VELTRA_SERVICE_STATE_DIR`. The existing `veltra start` remains the development launcher; use one launcher on a port at a time. No machine service is installed. A supervisor must itself be started by an authorized operator or approved operating-system service for reboot recovery.

The supervisor restarts exited children with bounded exponential backoff (2–60 seconds), stops accepting API work first on shutdown, requests worker shutdown, then forcibly stops an owned child after 25 seconds. Signals are handled between completed polling transactions; an interrupted transaction relies on existing rollback and lease recovery. Windows console control delivery depends on the hosting console; forced termination remains the fallback. Operating-system file locks prevent two workers of the same kind sharing a state directory. Locks release after crashes. Independent replicas need separate state directories and retain the database's existing lease/idempotency protections.

Worker startup and each poll check migration head. Inbox and automation reject superuser, BYPASSRLS, database/role creation privileges and ownership of financial tables. Tenant assignment comes only from the trusted operator environment. The outbound worker continues to use its separate delivery-only role; its additional `SELECT` permission on `alembic_version` provides schema compatibility checks without migration rights. Reapply `scripts/postgres_roles.sql` as the owner after upgrade. This does not create a dedicated narrower inbox privilege group: that remains an engineering gap.

## Liveness and readiness

`/health` retains its existing liveness contract. `/health/runtime` retains its existing import-time revision/digest diagnostic. New `/health/ready` returns HTTP 200 only when the migration revision is current and inbox, outbound and automation have completed successful polls within 30 seconds, with matching import-time revision and backend source digest. Otherwise it returns 503 with `status=degraded` and `sandbox_processing_available=false`. Its public response contains no worker IDs, merchant IDs, paths, database details, errors, queues or credentials. This conservative readiness gate will stay degraded under the legacy API/inbox-only launcher.

Private heartbeat files contain PID, instance, version, status and timestamp; only a completed poll writes `ready`. Failed polls write `failed` and exit so the supervisor can restart. A dead worker can remain fresh for at most the heartbeat window. A long poll becomes degraded until it finishes; readiness does not prove queue freshness, external delivery or financial settlement. Queue and integrity investigation remain owner/admin scoped through existing operational APIs. Keep the state directory writable only by trusted service identities; it is an operational trust boundary, not cryptographically attested health.

## Container deployment

`compose.staging.yml` runs API, inbox, outbound, automation and a one-shot migration against separately provisioned PostgreSQL. The original database-only `docker-compose.yml` is preserved. The image runs as UID 10001 with a read-only root, dropped capabilities and private shared heartbeat volume. API binding is `127.0.0.1:8000`; no reverse proxy, TLS or public ingress is supplied. Containers restart with `unless-stopped`; health failure alone does not trigger a Docker restart, whereas worker poll failures exit. Pin an approved immutable image tag/digest for any retained staging deployment.

Supply three private ignored env files using `VELTRA_MIGRATION_ENV_FILE`, `VELTRA_RUNTIME_ENV_FILE` and `VELTRA_OUTBOUND_ENV_FILE`:

| File | Required configuration | Boundary |
|---|---|---|
| Migration | `DATABASE_URL` for the migration owner | Not mounted into API/workers |
| Runtime | Restricted `DATABASE_URL`; explicit `VELTRA_SERVICE_MERCHANT_IDS`; approved MFA key configuration if MFA is needed | API, inbox and nonfinancial automation only |
| Outbound | Delivery-only `DATABASE_URL` and the same delivery-only `WORKER_DATABASE_URL` | No runtime or migration owner credentials |

URLs must point to a reachable provisioned PostgreSQL database. Configure bounded database connection timeouts in the URL and appropriate database/network timeouts. Never print `docker compose config` when actual secret env files are selected. Env-file secrets remain visible to an authorized Docker administrator; this is not managed secret custody. `host.docker.internal` is mapped for local disposable CI connectivity; staging may use a private database DNS name. PostgreSQL roles and grants must already exist. The migration container does not reset or downgrade databases.

Run `docker compose -f compose.staging.yml up --build -d` after setting those file-path variables. Stop with `docker compose -f compose.staging.yml down`; preserve the external database and approved MFA key backups. A rollback requires the prior reviewed image and schema compatibility check. These financial migrations are forward-only: never run a destructive downgrade or restore over an existing financial database. If the previous image cannot read the current schema, stop processing and perform an approved forward fix or restore into a new database, verify its records/security, and authorize a controlled connection cutover.

## Verification boundaries

`tests/test_service_runtime.py` exercises missing/stale/wrong-version/invalid heartbeats, schema mismatch, public response redaction, real crashed-child restart and OS lock release. `tests/test_service_postgres.py` exercises restricted-role background capture, duplicate rejection, process restart without duplicate capture, integrity audit and refusal to use the outbound identity for inbox processing. `scripts/deployment_smoke.py` creates synthetic CI data, starts private containers, checks readiness, kills the inbox process, verifies a new worker instance and checks restored readiness. Its env files are removed afterward; it removes only the named disposable Compose volume, never the PostgreSQL database.

The smoke script requires `VELTRA_DEPLOYMENT_SMOKE_DISPOSABLE=1`, validates loopback/same-database URLs and distinct migration/runtime/outbound identities before any synthetic registration, and checks the restricted runtime role. It uses a unique Compose project, so cleanup cannot remove another smoke run's volume. CI supplies this explicit disposable authorization.

Docker Desktop's engine was unavailable locally. Actual image build, private API readiness and killed-worker container restart passed in [Actions run 50035478137](https://github.com/SenpoAhJin/Veltra_Transaction/actions/runs/50035478137) at implementation commit `ed5a215`; later guard changes have their exact CI result in the delivery report. No machine reboot or independent SRE assessment has been performed. The image omits Git metadata; container `revision` is `unknown` and workers/API compare the backend source digest. Immutable image-tag/digest provenance remains an operator release responsibility.

```mermaid
flowchart LR
  O[Trusted operator] --> M[One-shot migration identity]
  M --> DB[(PostgreSQL)]
  A[Loopback API / restricted runtime] --> DB
  I[Scoped inbox / restricted runtime] --> DB
  N[Scoped nonfinancial automation / restricted runtime] --> DB
  W[Delivery-only outbound role] --> DB
  I --> H[Private versioned heartbeat files]
  N --> H
  W --> H
  H --> R[API aggregate readiness]
  DB --> R
  S[Foreground supervisor or Compose restart policy] --> A
  S --> I
  S --> N
  S --> W
```

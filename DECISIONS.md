# Decisions

| ID | Decision | Reason / source |
|---|---|---|
| ADR-001 | Use a modular monolith with FastAPI, SQLAlchemy and Alembic. | Matches the blueprint's modular-monolith-first direction and empty workspace. |
| ADR-002 | SQLite is the local fallback; PostgreSQL is the deployment database option. | The environment has no active Docker or discovered PostgreSQL server. SQLite enables execution without claiming PostgreSQL validation. |
| ADR-003 | Simulated mode is fixed in the current domain; no live adapter or activation route exists. | Blueprint requires live disabled by default and commercial/legal gates before activation. |
| ADR-004 | Payment amounts use integer minor units; no PAN/CVV input exists. | Financial correctness and data minimization. |
| ADR-005 | Sandbox webhook endpoints only accept localhost. | Avoid arbitrary outbound requests/SSRF in this unreviewed prototype. |
| ADR-006 | Legal, partner and market assumptions stay unresolved. | Blueprint pp. 3, 10 require counsel, partner agreements and authorized release evidence. |

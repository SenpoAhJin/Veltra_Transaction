# Veltra Repository Topology and Future Split Criteria

## Now: retain one authoritative modular monolith
`SenpoAhJin/Veltra_Transaction` contains application APIs, frontend UI, PostgreSQL migrations, workers, CLI, automated tests and internal engineering docs. Financial code and RLS rules are tightly coupled; splitting immediately would increase release drift and break transaction boundaries.

## Possible future repositories (do not create until criteria met)
| Proposed name | Scope | When to split |
|---|---|---|
| `Veltra_Documentation` | Public API integration manuals, changelogs, versioned guides | Reviewed public API contract and separate documentation release cadence |
| `Veltra_SDKs` | Public language SDKs, versioned samples | Stable versioned API and independently testable SDK CI |
| `Veltra_Infrastructure` | Approved infrastructure-as-code and runbooks (no secrets) | Separate authorized ops owners and deployment environment governance |

Keep internal security architecture, confidential business/incident details and private runbooks under appropriate access. Public repo creation is an explicit business and data-classification decision.

A future repository split must establish ownership, cross-repository version compatibility, CI, dependency pinning, provenance, secrets and release rules. Never split financial ledger into microservices solely for organizational tidiness.

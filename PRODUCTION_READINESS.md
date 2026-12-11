# Production readiness gates

All gates below remain open. The sandbox prototype must not be treated as authorization to process live payments.

| Gate | Evidence required | Status |
|---|---|---|
| Legal entity, brand and operating model | Registration/trademark review and written Philippine counsel assessment of exact money flow | OPEN |
| Regulatory obligations | Qualified review of BSP/payment-system perimeter, AML/CFT, consumer, privacy, tax and cross-border obligations | OPEN |
| Payment partners | Executed agreements and approved method/capability matrix; clear settlement, disputes, loss and support owners | OPEN |
| Security architecture | Prototype PostgreSQL RLS/restricted roles are implemented and locally tested; MFA, rate limits, managed secrets, audit coverage and independent penetration test remain required | OPEN |
| Financial correctness | PostgreSQL concurrency, idempotency, unknown-outcome, reversals, ledger invariant, settlement and reconciliation tests | OPEN |
| Privacy and PCI scope | Data inventory, controller/processor roles, retention/deletion, DPIA decision and qualified PCI scope assessment | OPEN |
| Reliability | Backups and restore drills, recovery objectives, load results, monitoring, incident response and rollback evidence | OPEN |
| Operations | Support staffing, partner escalation, risk/dispute workflows, runbooks, on-call and customer communications | OPEN |
| Commercial validation | Merchant interviews, willingness-to-pay evidence, verified cost inputs and unit economics | OPEN |
| Release authority | Named accountable owners, approval record, pilot limits and explicit stop conditions | OPEN |

Sources: Commercial blueprint pp. 3–10 and preserved Philippine, identity/privacy, business and reliability reports. The source research itself says it is not independently verified; these entries are decision questions, not legal advice.


## Webhook worker status

The sandbox has a separate at-least-once worker with HMAC signing, loopback-only destinations, retry scheduling, attempt history, dead-lettering and authenticated replay. This is prototype behavior, not a production delivery service: endpoint secrets are not encrypted at rest, TLS delivery is not supported, horizontal worker contention has not been tested on PostgreSQL, and receiver deduplication remains the integrator's responsibility.

# Commercial release review package — not approved for production

Prepared December 17, 2026, Philippine Time. VLT-038 remains open. There is no documented commercial/legal/partner/security launch approval. All named approval slots below are unassigned; no officer, license, provider agreement or regulatory conclusion is invented.

## Proposed operating model for review

The current system is a synthetic software platform with tenant-scoped merchant accounts, payment simulation, ledger, fees, connected-account allocations and simulated payouts. It processes no live money. A candidate future model is a technology platform using an authorized Philippine payment provider/acquirer with hosted payment collection. The owner and qualified Philippine counsel must decide whether Veltra's actual contracts, onboarding, control of acceptance, movement/holding of funds, fee collection, settlement and sub-merchant relationships place it within any regulated role. This is an unresolved proposal, not an approved business model.

The BSP's [Circular 1198](https://www.bsp.gov.ph/Regulations/Issuances/2024/1198.pdf) addresses merchant payment acceptance activities. Use the actual intended fund/control flows and current applicable rules in qualified review. Do not treat an engineering simulator or this checklist as a legal determination.

| Review question / responsibility | Proposed review owner slot | Evidence required / current state |
|---|---|---|
| Philippine entity and permitted operating model | Company owner + qualified Philippine counsel — UNASSIGNED | Written role analysis; entity documents; regulatory advice — absent |
| BSP registration/licensing/oversight applicability | Qualified regulatory counsel — UNASSIGNED | Applicable obligations and regulator/partner evidence — unresolved |
| Partner/acquirer and payment-facilitator eligibility | Commercial owner + provider approver — UNASSIGNED | Signed agreement, permitted merchant model, enabled methods — absent |
| AML/CFT, sanctions and suspicious activity responsibilities | Compliance owner + partner — UNASSIGNED | RACI for identification, screening, monitoring, reporting and escalation — absent |
| Merchant onboarding and ongoing restrictions | Compliance/operations owner — UNASSIGNED | Approved real-world verification, monitoring and review policy; existing identity is synthetic |
| Card/PCI scope | Qualified assessor + acquiring partner — UNASSIGNED | Hosted collection design, scope determination, applicable attestation — absent; no card collection built |
| Privacy and controller/processor allocation | Privacy owner + qualified adviser — UNASSIGNED | Lawful bases, notices, processing/transfer agreements, retention/holds and response policy — unresolved |
| Financial liability, reserves and negative balances | Finance owner + counsel + partner — UNASSIGNED | Contractual loss/chargeback/fee/refund ownership; synthetic debt is not a liability agreement |
| Refunds and disputes | Operations + finance + partner — UNASSIGNED | Authority, deadlines, customer communications, reserves and finality rules — absent |
| Settlement and bank payouts | Finance + partner — UNASSIGNED | Fund custody/control, settlement account ownership, cutoffs, reports and bank reconciliation — absent |
| Incident response | Security and operations owners — UNASSIGNED | Named on-call coverage, severity policy, partner/consumer/regulatory notifications, tabletop evidence — absent |
| Consumer disclosures | Product owner + counsel — UNASSIGNED | Merchant/provider identity, fees, status, refund rights, support, complaints and privacy notices — unapproved |
| SLO and capacity | Operations/product owners — UNASSIGNED | Measured workload and approved targets; synthetic test timing is not a production SLO |
| Backup RPO/RTO and off-site storage | Operations/security owners — UNASSIGNED | Approved destinations/keys/objectives, restore authority, measured off-site recovery — absent |
| Production access governance | Security owner — UNASSIGNED | Named approvers, least privilege, MFA, break-glass, custody/rotation and periodic review — absent |
| Deployment architecture | Engineering + security + operations approvers — UNASSIGNED | Private staging evidence, hardened session/edge transport, secrets, monitoring, recovery and independent review |
| Release and rollback authority | Release owner — UNASSIGNED | Versioned release evidence, compatibility plan, go/no-go record and named incident commander |

## Go/no-go record

| Gate | Classification | Decision |
|---|---|---|
| Existing six-method synthetic accounting and local recovery | Engineering evidence available | Consult executed regression/recovery results; no real funds claim |
| Runtime, adapter and privacy additions | Engineering implemented with scoped tests | Consult delivery report; container execution is only verified by a successful smoke run |
| Remaining session/key/retention/UI/performance work | Engineering incomplete | NOT GO for commercial release |
| Authorized provider test integration | Externally blocked | No authorized test configuration/evidence |
| Legal/regulatory/AML/PCI/privacy decisions | Requires qualified review | No approval evidence |
| Commercial agreements and liability model | Requires owner decision and partner approval | No approval evidence |
| Public live launch | Externally blocked | **NO-GO; live activation remains rejected in code** |

Release review must reference the exact commit/image and current schema, successful required CI jobs, synthetic user-journey evidence, financial integrity audit, approved data/secret custody and restore proof. Migration credentials stay outside runtime processes. Rollback uses the prior approved compatible image; migrations remain forward-only. A restore requires a new isolated database, verification, approval and controlled cutover; never overwrite immutable financial history to make a release pass. See `DEPLOYMENT_RELIABILITY.md`, `PROVIDER_TEST_READINESS.md`, `PRIVACY_ENGINEERING.md`, `PRODUCTION_READINESS.md`, `SECURITY.md`, `OPERATIONAL_RUNBOOKS.md` and the coverage tracker.

Approval record template: scope; accountable person's actual name and role; decision; date/time; exact revision; evidence links; conditions; expiry/review trigger; signature or durable approval reference. All approval slots remain unassigned until actual evidence is provided. Preparation of this package does not complete VLT-038.

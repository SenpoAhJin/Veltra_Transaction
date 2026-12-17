# Authorized provider test integration readiness

Research reviewed December 17, 2026, Philippine Time. No authorized provider account/test credential or enablement evidence was supplied through the active approved configuration. No credential directory was searched for usable secret values. Current configuration deliberately refuses external provider activation. `adapter_for()` still accepts only `synthetic` / `veltra_simulator`; neither provider-test nor production selection is reachable. External SDKs, wallet links, payable QR instructions and raw card collection were not added.

| Candidate | Official evidence and engineering implication | Open account-specific dependencies |
|---|---|---|
| PayMongo | Official [testing guide](https://docs.paymongo.com/docs/payment-acceptance-testing) documents test API keys, wallet simulation and manual card capture. It specifically warns that test QR images must not be paid; use simulated test actions. Veltra must not display provider QR payloads under its current non-payable simulator boundary. [Refund documentation](https://docs.paymongo.com/docs/payment-acceptance-refunds) describes method-specific refund support. | Authorized test merchant, enabled methods, approved hosted card flow/PCI scope, webhook destination and signing configuration; no test calls executed |
| Xendit | [Pre-integration checklist](https://docs.xendit.co/docs/payments-integration-setup) describes test-channel setup and refund webhooks. [Available methods](https://docs.xendit.co/docs/available-payment-methods) distinguish supported currencies and refund capabilities. [Philippine QR channel](https://www.xendit.co/en-ph/payment-channel/qrph/) identifies PHP support. | Authorized Philippine merchant/test account, enabled channels, agreement and account-specific capability confirmation; no test calls executed |

Prioritization is an engineering inference: evaluate PayMongo's documented Philippine merchant/test flows first, with Xendit as a second candidate. This is not a recommendation to contract or spend funds. [Merchant eligibility](https://docs.paymongo.com/docs/account-settings-doing-business-in-the-philippines) and [verification requirements](https://docs.paymongo.com/docs/account-settings-verification-requirements) must be checked against Veltra's actual proposed business model. No eligibility conclusion is established by the simulator.

| Evaluation area | Required evidence before a provider-specific adapter |
|---|---|
| Eligibility / authorization | Account owner authorization, merchant entity and payment-facilitation/acquirer approval where applicable |
| Authentication | Approved test secret-store reference; least-privilege access; no credentials in chat, Git or logs |
| Cards / wallets / QR / banks | Account-specific enabled method matrix, hosted card boundary and safe synthetic-only test routes |
| Refunds / partial refunds / disputes | Per-method lifecycle, reservation, finality, reversal and supported-query contracts |
| Events | Official signature/timestamp verification, test/live marker rejection, stable event identity and durable mapping |
| Rate limits | Account/version-specific quotas and retry guidance; classify 429, preserve operation keys and reconcile uncertain outcomes |
| Reconciliation | Documented settlement/report API or file schema, import identity/hash semantics, time zone and fees |
| Fees | Signed account-specific commercial schedule; provider cost remains unknown in Veltra reports |
| Residency / privacy | Actual processing locations, subprocessors, transfer mechanism and controller/processor terms reviewed by qualified owner |
| Sandbox quality | Recorded authorized test runs covering success, failure, timeout, duplicate, refund and signed event recovery |

No numeric fees, account quotas, data-residency guarantees or commercial approvals are inferred from generic documentation. PayMongo's [best-practices guidance](https://docs.paymongo.com/docs/developer-tools-best-practices-1) identifies rate limiting, and its [event reference](https://docs.paymongo.com/docs/developer-tools-webhooks-events) lists payment/refund/dispute events. These references are inputs to a future pinned adapter, not evidence of integration.

The implemented neutral protocol now includes manual authorization, capture/cancel, method-specific capabilities, partial/full refund requests, refund status query, strict synthetic event mapping, settlement import/query, dispute mapping/import and sanitized error classification. The concrete synthetic adapter delegates to the existing persisted accounting implementation. Fake capability restrictions are exercised by tests; they cannot enable live processing. Retryable provider errors mean query/reconcile with the original operation identity before retrying a write; they do not authorize another payment. Legacy and unsupported methods preserve their existing restrictions.

Acceptance evidence: `tests/test_provider_contracts.py`, `tests/test_inbox_worker.py`, existing method/financial/PostgreSQL suites. Remaining external dependency: an authorized, securely configured provider test account plus a reviewed method/API version and test plan. Production remains separately blocked regardless of future test-account availability.

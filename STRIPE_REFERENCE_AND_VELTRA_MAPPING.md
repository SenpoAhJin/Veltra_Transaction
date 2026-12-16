# Public reference research and original Veltra mapping

Reviewed December 16, 2026. Only public documentation was used; no private Stripe internals or proprietary code are inferred. These references inform architecture, not a Stripe integration. Provider availability and commercial authorization remain separate from simulator capabilities.

| Official reference inspected | Confirmed public concept | Original Veltra mapping / difference |
|---|---|---|
| [Payment Intents](https://docs.stripe.com/payments/payment-intents) | Intent tracks a transaction and changing state; reuse helps retries | Existing intent retained, multiple explicit local attempts, shared single-capture invariant |
| [Lifecycle](https://docs.stripe.com/payments/paymentintents/lifecycle) | Authentication, processing and capture readiness are distinct | Independent authentication, authorization and capture fields; local expiry/canceled/unconfirmed outcomes |
| [Checkout](https://docs.stripe.com/payments/checkout) | Hosted/embedded checkout orchestrates customer collection | Existing original Veltra hosted link UI; no Stripe UI/assets copied |
| [Checkout Sessions quickstart](https://docs.stripe.com/payments/quickstart-checkout-sessions) | Sessions coordinate checkout; referenced URL currently redirects to quickstart | Existing PaymentLink owns Veltra checkout reservation; no claim of implementing Stripe Sessions API |
| [Method categories](https://docs.stripe.com/payments/payment-methods/overview) | Families have different user experiences and capabilities | Server registry with six local method engines and two unavailable families |
| [Support matrix](https://docs.stripe.com/payments/payment-methods/payment-method-support) | Currency, country and product choices affect availability | PH/PHP eligibility is only Veltra simulator policy; provider availability always false |
| [Integration options](https://docs.stripe.com/payments/payment-methods/integration-options) | Integration paths and method support vary | Existing monolith extended; no unnecessary service split |
| [3DS](https://docs.stripe.com/payments/3d-secure) | Customer authentication can be required for card transactions | Explicitly synthetic challenge, never genuine network 3DS or a liability-shift claim |
| [Authorization/capture](https://docs.stripe.com/payments/place-a-hold-on-a-payment-method) | Authorization can precede capture; validity depends on payment circumstances | Local 900-second authorization rule and manual capture; no actual issuer hold |
| [Idempotency](https://docs.stripe.com/api/idempotent_requests) | Reusing a key safely recovers operations; parameter conflicts matter | Existing idempotency plus attempt key/hash and unique capture/allocation records; no Stripe retention guarantee copied |
| [Webhooks](https://docs.stripe.com/webhooks) | Verify signatures, handle duplicates and asynchronous delivery | Separate local inbound inbox, exact-byte HMAC/timestamp/schema/mapping checks; existing outbound webhooks retained |
| [Refunds](https://docs.stripe.com/api/refunds) | Refunds are separate records with outcomes | Method eligibility, pending reservation, failed/succeeded states and existing compensation |
| [Disputes](https://docs.stripe.com/disputes) | Disputes are a separate process involving evidence | Existing reviewer/evidence service, restricted to new captured card attempts |
| [Connect money flows](https://docs.stripe.com/connect/charges) | Charge models affect funds movement and platform responsibility | Existing synthetic Connect allocations and compensation; no Stripe Connect account or real transfer |
| [Marketplace](https://docs.stripe.com/connect/marketplace) | Marketplace participant/funds arrangements matter | Platform fee and merchant allocation remain recorded sandbox obligations |
| [Balance reconciliation](https://docs.stripe.com/reports/balance) | Categorized balance evidence supports reconciliation | Shared ledger, explicit synthetic imports and existing payout evidence; no invented bank settlement |
| [Bank transfers](https://docs.stripe.com/payments/bank-transfers) | Push transfers need instructions and reconciliation handling | Non-payable references and exact incoming matching; unmatched notifications preserved |
| [Subscriptions](https://docs.stripe.com/billing/subscriptions/overview) | Subscription, invoice and payment lifecycles interact | Existing invoice snapshots/renewals/dunning preserved; optional card-only synthetic consent binding |
| [Integration security](https://docs.stripe.com/security/guide) | Collection design affects PCI responsibilities | No card PAN/CVV/PIN collection; a future authorized provider must control real credential collection |
| [Global availability](https://stripe.com/global) | Business availability is jurisdiction dependent | Philippine Veltra business eligibility has not been established; no assumption of an eligible Stripe account |

## Philippine operating model and privacy

The [BSP Circular 1198 FAQ](https://www.bsp.gov.ph/Regulations/Issuances/2024/1198%20-%20FAQ.pdf) distinguishes merchant acquisition, including handling merchant funds, from other payment acceptance activities. Its discussion of prior authority and registration means a commercial operating model must be assessed before activation. Veltra has not established that it is licensed, registered or exempt. The [BSP payments portal](https://www.bsp.gov.ph/SitePages/PaymentsAndSettlements/PaymentsAndSettlements.aspx) publishes current OPS/MAL application resources; provider keys do not establish legal authority.

[BSP Memorandum M-2023-005](https://www.bsp.gov.ph/Regulations/Issuances/2023/M-2023-005.pdf) addresses adoption of the national QR standard in applicable QR payment services. A made-up local reference is not QR Ph participation or interoperability. Real QR generation and acceptance require an authorized arrangement and assessed compliance.

The [NPC Data Privacy Act IRR](https://privacy.gov.ph/implementing-rules-regulations-data-privacy-act-%202012/) addresses lawful processing, transparency, proportionality and organizational/physical/technical safeguards. Veltra must establish purpose, lawful basis, retention, access/security controls and accountable privacy operations for real personal data. Synthetic consent records here are not proof of a complete privacy program or an actual payment mandate.

The [PCI SSC document library](https://www.pcisecuritystandards.org/document_library/) is the source for current PCI standards and scope assessment. [PCI SSC FAQ 1319](https://www.pcisecuritystandards.org/faqs/1319/) prohibits retaining card verification values after authorization, even encrypted. [FAQ 1280](https://www.pcisecuritystandards.org/faqs/1280/) addresses the same limitation for recurring/card-on-file usage. This implementation collects none of those values. Provider-hosted collection can affect scope but never by itself establishes PCI certification or removes all obligations.

## Prospective Philippines-compatible provider research

PayMongo was reviewed as a prospective partner, without using keys or making API calls. Its [testing guide](https://docs.paymongo.com/docs/payment-acceptance-testing) describes synthetic card outcomes, test authorization pages and QR behavior. Notably, its documentation says QR Ph test mode generates real QR codes. Veltra therefore does not invoke that API for this local simulator and generates only clearly non-payable references.

Its [webhook concepts](https://docs.paymongo.com/docs/developer-tools-webhooks-key-concepts), [webhook testing](https://docs.paymongo.com/docs/webhook-testing) and [event catalog](https://docs.paymongo.com/docs/developer-tools-webhooks-events) distinguish mode and event identity, including signed test deliveries. A genuine adapter must implement the partner's exact documented signature, event schema, mode verification, ownership mapping and reconciliation contract; Veltra's local HMAC protocol is not represented as PayMongo-compatible. Commercial onboarding, supported methods, account eligibility, pricing, refunds and recurring permissions must be verified with the chosen partner before any integration is enabled.

No research here establishes legal advice, provider approval, PCI certification, real-world wallet/bank support or permission to process money. The implementation remains independently designed and entirely synthetic.

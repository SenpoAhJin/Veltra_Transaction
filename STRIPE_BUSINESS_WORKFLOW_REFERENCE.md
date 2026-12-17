# Stripe Business Workflow Reference

Reviewed December 18, 2026 using official public documentation. Stripe documentation is rolling; no Stripe API version is installed or upgraded by this work. Several Connect pages now require an Accounts v1/v2 choice. Accounts v1 capability and API-verification variants were read. Markdown query variants were inaccessible through the research tool; regular HTML variants worked for those two topics. Hosted-onboarding variant access remained limited to its public index and identity-verification overview. No Stripe account, keys, payments or identity flow was created.

| Official Source | Verified Distinction And Veltra Application |
|---|---|
| [Checkout](https://docs.stripe.com/payments/checkout) | Hosted customer collection has a separate lifecycle from merchant simulation. Veltra retains its own hosted synthetic checkout. |
| [Payment Intents](https://docs.stripe.com/payments/payment-intents) | Payment state changes through a lifecycle; creation is not successful capture. Keep existing Veltra intents and idempotency. |
| [Payment Methods](https://docs.stripe.com/payments/payment-methods/overview) | Method support and eligibility vary. Veltra uses its recorded simulator registry rather than assuming provider support. |
| [Connect Charges](https://docs.stripe.com/connect/charges) | Charge models determine account, fee and liability relationships. No inference that Veltra's internal allocations are Stripe transfers. |
| [Capabilities, Accounts v1](https://docs.stripe.com/connect/account-capabilities?accounts-namespace=v1) | Capabilities permit specific functionality and can require verification. Sandbox behavior is not proof of live eligibility. |
| [Identity Verification](https://docs.stripe.com/connect/identity-verification) | Requirements depend on country, business and capabilities. Current Veltra synthetic requirements are not real KYC. |
| [Hosted Onboarding Index](https://docs.stripe.com/connect/hosted-onboarding) | Stripe hosts a provider onboarding flow. Future provider/legal requirements must be discovered rather than copied into synthetic forms. Detailed variant access limitation noted above. |
| [API Verification, Accounts v1](https://docs.stripe.com/connect/handling-api-verification?accounts-namespace=v1) | Currently due, past due and pending verification have different meanings. Track actual review requirements and status. |
| [Balance Report](https://docs.stripe.com/reports/balance) | Balance activity includes more than gross charges. Do not fabricate net earnings from gross revenue. |
| [Payout Reconciliation](https://docs.stripe.com/reports/payout-reconciliation) | Associates payouts with transactions; availability depends on payout arrangements. It is different from bank confirmation. |
| [Bank Reconciliation](https://docs.stripe.com/bank-reconciliation) | Public documentation restricts this product to direct US-based accounts on automated payouts, excluding Connect accounts, non-US users and manual/instant payouts. No Philippine availability is inferred. |
| [Webhooks](https://docs.stripe.com/webhooks) | Verify incoming signatures and handle asynchronous events and retries. Existing Veltra inbox/outbox controls are preserved. |
| [Disputes](https://docs.stripe.com/disputes), [Lifecycle](https://docs.stripe.com/disputes/how-disputes-work) | Issuer disputes/chargebacks differ from merchant refunds. Veltra filters to supported simulated card cases. |
| [Billing](https://docs.stripe.com/billing) | Products, prices, subscriptions and invoices serve different tasks. No Stripe tax/proration capabilities are implied by Veltra billing. |
| [Dashboard Search](https://docs.stripe.com/dashboard/search) | Search supports finding business records. Veltra retains tenant-scoped read-only search and evidence. |

Philippine context: [BSP Circular 1055](https://www.bsp.gov.ph/Regulations/Issuances/2019/c1055.pdf) establishes the national QR standard. [BSP M-2023-005](https://www.bsp.gov.ph/Regulations/Issuances/2023/M-2023-005.pdf) addresses QR Ph adoption, merchant guidance and compliance. A synthetic QR reference does not demonstrate QR Ph certification, participation in InstaPay or authority to operate a payment system. These primary sources inform operating-model questions; qualified current legal/partner review remains required before any production integration.

The resulting Veltra workflows are original changes to its existing application. Stripe artwork, branding, proprietary layouts and code were not copied. Actual operating-model approvals, provider eligibility and independent settlement evidence remain external gates.

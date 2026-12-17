# Veltra Financial Language Standard

December 18, 2026. Applies to the commercial product's current synthetic environment. This is product terminology, not authorization for live financial services.

Static headings and labels use Title Case. Explanations use natural sentences. Stored content, technical payloads and references are never translated or rewritten. Use one persistent test-mode indicator and contextual warnings for settlement, verification and payout decisions.

| Concept | Merchant Meaning And Boundary |
|---|---|
| Payment Intent | A payment request with an amount and changing status; creation alone does not collect money. |
| Charge | A payment charge record. Authorization and capture remain distinct. |
| Authorization | Permission to capture an amount; it is not capture or settlement. |
| Capture | Recording the authorized payment as collected in the simulator. No real funds move. |
| Refund | A recorded return against a captured amount, subject to remaining limits. It is distinct from a card dispute. |
| Dispute | A cardholder challenge through the card issuer in real processing. Veltra creates synthetic cases only for supported methods. |
| Balance Transaction | An entry affecting a processor balance. Veltra ledger entries must not be presented as Stripe balance transactions. |
| Platform Fee | Veltra's recorded share under the saved policy at capture. Display the actual snapshot, including reversals. |
| Application Fee | Stripe's platform fee mechanism for applicable Connect charge models. Veltra's internal fee is not automatically a Stripe application fee. |
| Connected Account | A separately represented seller account. Veltra accounts are synthetic and do not establish bank or provider eligibility. |
| Merchant Allocation | The recorded share assigned to a merchant or seller; it is not a deposit, profit or settled cash. |
| Adjustment | A recorded correction or compensation with an audit trail, not an invented expense. |
| Settlement | External financial completion supported by independent evidence. Generated Veltra evidence cannot prove this occurred. |
| Payout | Transfer to an external account in real processing. A Veltra simulated payout is an accounting record only. |
| Reconciliation | Comparing recorded financial activity with separately supplied evidence and investigating differences. |
| Payout Reconciliation | Associating a payout with its underlying transactions. It does not alone confirm bank receipt. |
| Bank Reconciliation | Comparing payouts with actual bank activity. Veltra does not provide bank acceptance evidence. |
| Merchant Verification | Reviewing the business and its required information. Veltra's synthetic approval is not real KYC. |
| Business Representative | The person authorized to represent the business. Current UI uses a controlled synthetic example. |
| Beneficial Owner | A person who owns or controls a business under applicable requirements. No real owner information is collected here. |
| Account Capability | Specific permitted functionality. Test capture availability does not establish real charge or payout eligibility. |
| Currently Due Requirements | Actual information currently requested by the authorized review/provider flow. Do not invent requirements or deadlines. |
| Payment Method Eligibility | Availability under the recorded method, merchant, currency and workflow capabilities. Simulator availability is not provider availability. |
| Webhook Event | A recorded change delivered asynchronously. Delivery success does not prove the receiver completed its own action. |
| Pending Invoice | An unpaid obligation. Display paid only when the authoritative invoice records payment. |
| Rule Flag | A deterministic policy result requiring examination; it is not confirmed fraud or a calibrated probability. |

Ordinary amounts use `Payment Amount (PHP)` and decimal notation. `900.00` becomes `90000` integer minor units through `VeltraUI.phpInput`, using BigInt before safe conversion. Reject exponents, negative values, grouping separators and more than two fractional digits. The existing API still accepts strict integer minor units. Format missing amounts as unavailable, never as zero.

For a recorded 2% policy, PHP 1,000.00 gross allocates PHP 20.00 fee and PHP 980.00 merchant share; PHP 900.00 allocates PHP 18.00 and PHP 882.00. These examples do not override historical or future saved policy snapshots. Preview values remain illustrative until capture.

Empty reconciliation means nothing has been compared. Matching generated evidence is a simulator result, not independent confirmation. Counts must state their bounds: the UI currently reads the latest 100 imports/payments. Unmatched imported references do not enumerate payments omitted from a file.

Ask Veltra labels educational answers separately from authenticated record evidence. Supported educational wording includes English, Tagalog and Taglish; broader language coverage and human review remain open. No assistant answer performs captures, refunds or payouts.

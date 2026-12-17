# Veltra Merchant Workflow Guide

December 18, 2026. Every workflow below uses synthetic records. No real payment processing, KYC collection or bank transfer is enabled.

## Collect A Customer Test Payment

Choose **Create Customer Payment** in Payments to open Payment Links. Enter a PHP amount, description and expiration, then create the link once. Share its hosted test checkout with the test customer. Checkout offers eligible simulated methods. Follow the recorded attempt outcome and receipt. Pending outcomes require investigation of the existing attempt, not a new payment.

Use **Run Sandbox Simulation** separately to test a fixed success, decline, pending or step-up outcome. Amounts are PHP decimals; the existing idempotency key survives uncertain creation responses. Details display saved fee and allocation evidence, not the illustrative preview as a booked fee.

## Compare Test Settlement Evidence

Open Reconciliation. No imports means no completed comparison. **Generate A Test Settlement** uses an eligible captured payment, accounting for recorded refunds, to prepare a matching, amount-difference, duplicate or unknown-reference example. Its source is visibly generated test evidence. It does not independently verify the payment database.

For file import, choose a synthetic CSV under 1 MB with at most 1,000 records. Example:

```csv
record,payment,amount_php
test-row-1,REPLACE_WITH_YOUR_TEST_PAYMENT_REFERENCE,900.00
```

Map the record, payment and PHP amount columns. The parser supports quoted fields, escaped quotes, BOM and CRLF; invalid quoting, inconsistent widths, duplicate headers and oversized inputs are rejected. Review the count, total and reference warnings. Preview does not write records. Confirm once to invoke the unchanged structured JSON import API. A SHA-256 fingerprint of the validated, normalized rows keeps the source stable during uncertain responses and identical reimports after reload. It is not a hash of the original file bytes or independent evidence verification.

Comparison results classify imported rows as matched, missing, duplicate or mismatch. Inspect captured remainder, imported amount, difference and recorded reason, then follow the payment link. A zero difference is meaningful only for a compared row. A payment omitted from the input file is not automatically reported as missing. Developer JSON import remains in a collapsed disclosure for authorized roles; developer memberships cannot submit financial imports.

## Submit Synthetic Verification

Open Identity Verification. Review the controlled example business, representative and owner. No real names, IDs, addresses or documents are requested. Confirm submission; generated references are created internally. Submission enrolls the workspace and restricts new captures until an authorized synthetic decision permits them.

Current state, outstanding test requirements and review history explain what happens next. A workspace with no case may retain legacy simulation access; it is not described as verified. No decision time or real charge/payout eligibility is promised.

## Handle A Test Dispute

Select a supported captured test card payment or legacy card simulation, choose a reason and enter an amount in PHP. The technical processor reference is generated internally and retained for retries. Review the case and append synthetic evidence. Existing refund-adjusted amount limits and method restrictions remain authoritative. A bank-transfer mismatch belongs in reconciliation; a merchant refund uses the payment's refund action.

## Billing, Connect And Policies

Billing prices, Connect fees/payouts and automation amount thresholds accept PHP decimals. Pending invoices are unpaid. Taxes, proration and credit notes remain unavailable. Connect allocations and refund adjustments are synthetic accounting, not deposits or profit. Automation still generates approved nonfinancial scenarios only.

Protect sessions and team access in Security Settings. Privacy requests respect holds and retention restrictions. Administration and review APIs enforce their existing separate roles. The interface does not grant permissions.

## Get An Explanation

Ask “What does reconciliation mean?”, “Ano ang reconciliation?”, “Paano mag reconcile?”, or “How can I create a test payment?”. Educational answers explicitly say no records were evaluated. “Why can't I capture test payments?” separately checks the workspace's recorded verification state, including legacy access when no case exists. Use **Ask Veltra About This Record** where available to explain a real authorized customer, dispute or invoice. Manual reference entry is progressively disclosed. Broad free-form language understanding remains incomplete.

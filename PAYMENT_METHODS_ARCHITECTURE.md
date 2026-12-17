## Business Workflow Update — December 18, 2026

Current scope and evidence are in [the business workflow delivery report](VELTRA_BUSINESS_WORKFLOW_DELIVERY_REPORT.md), [the UI audit](VELTRA_FULL_UI_AUDIT.md), [the financial language standard](VELTRA_FINANCIAL_LANGUAGE_STANDARD.md), [the merchant workflow guide](VELTRA_MERCHANT_WORKFLOW_GUIDE.md) and [the official Stripe/BSP reference](STRIPE_BUSINESS_WORKFLOW_REFERENCE.md). Registered UI routes are also inventoried in VELTRA_FULL_UI_AUDIT.json using `python scripts/audit_business_ui.py` without database-row access.

Implemented: guided derivative test-settlement generation, bounded CSV parsing/column mapping/preview/confirmation, actual comparison summaries and investigation differences; collapsed compatible JSON import; shared exact PHP conversion across payments, links/demo, disputes, billing, Connect and automation; separate hosted customer collection and fixed-outcome simulation; controlled synthetic verification examples/capture explanations; method-filtered disputes with internal references; educational read-only English/Tagalog/Taglish answers; contextual assistance and progressive disclosure. No payment infrastructure, migration, ledger policy, live-payment setting or real identity collection was introduced.

Restricted PostgreSQL verification passed 70 tests on a disposable PostgreSQL 18 cluster. Final full-suite, browser, GitHub and screenshot evidence are recorded in the delivery report and TEST_RESULTS.md; dated historical counts elsewhere are not this run's result. Figma metadata was accessible, but new screenshots hit the Starter-plan tool limit. VLT-035 remains PARTIAL. Complete role/state visual coverage, independent accessibility/design acceptance, remaining technical seller/rule workflows and broader language coverage remain open. Commercial release and real rails remain disabled.

# Veltra synthetic payment methods

Implementation inventory, December 16, 2026. This inventory is separate from the original fixed capability inventories. It describes `backend/payment_methods.py`, the existing financial services it calls, and the accompanying API, PostgreSQL and Chromium tests. No provider SDK, live rail, payable QR, card credential collection or genuine 3DS is implemented.

## Repository findings and preserved contracts

Starting local/fetched remote HEAD: `1703d67`. Existing SQLAlchemy models live in `backend/app.py`; there is no separate `models.py`. The application already owns PaymentIntent, PaymentLink, idempotency, ledger, refunds, billing, disputes, settlement rows, risk and graph records. Connect owns allocations, compensation and payouts. Platform fees snapshot policy versions and issue receipts. Identity gates charge posting. Outbox/webhook workers send signed merchant notifications. Security supplies sessions, roles, API scopes and PostgreSQL tenant context. The CLI, preview command, original brand assets, natural presentation, operational runbooks and fixed inventories are retained.

Existing `POST /v1/payment_intents`, `/confirm`, `/resolve`, legacy checkout token requests, payment links, refunds, billing, Connect and receipts retain their response contracts. The old confirm/resolve routes reject intents managed by the new attempt engine, preventing authentication/capture bypass. Existing captured records are never backfilled or rewritten. New method attempts snapshot the current fee policy if the intent has none.

## Independent capabilities and availability

The server registry is authoritative; merchant settings can disable implemented simulators only. All provider availability flags are false. Country/currency eligibility means Veltra's **local PH/PHP simulator rules**, not provider acceptance or legal permission. Sandbox amounts: 1 through 10,000,000,000 centavos. Expiry is a local 900-second simulation rule, not a network authorization guarantee.

| Method | Authentication / confirmation | Capture | Refunds / partial | Saved / recurring | Card dispute |
|---|---|---|---|---|---|
| card | Optional synthetic challenge, then separate authorization | Automatic or merchant manual | Yes / yes | Synthetic consent references / opt-in billing binding | Yes, existing dispute workflow |
| ewallet | Synthetic approve, decline or cancel; internal authoritative event | After confirmation | Yes / yes | No / no | No |
| qr | Non-payable synthetic reference, then simulated notification | After confirmation | Yes / yes (local capability) | No / no | No |
| bank_transfer | Non-payable instructions/reference; exact amount/currency/reference matching | After matching | No / no | No / no | No |
| virtual_account | Non-payable account reference; exact matching and duplicate handling | After matching | No / no | No / no | No |
| bank_redirect | Local test-bank page; navigation does not establish success | After server confirmation | Yes / yes | No / no | No |
| bank_debit, digital_wallet | Unimplemented registry families | Unavailable | Unavailable | Unavailable | Unavailable |

Each registry entry also declares regions, amount limits, authentication behavior, redirect behavior, asynchronous behavior, settlement model, expiry, simulator availability, provider availability and merchant eligibility. These are original Veltra simulator capabilities and must not be advertised as a real provider's feature matrix.

## Data and transactional boundaries

Migration `0018_payment_methods` adds merchant method configuration, PaymentAttempt, ProviderEventInbox and PaymentMethodConsent. Migration `0019_synthetic_recurring_consent` adds SubscriptionMethodBinding. All new tables have forced PostgreSQL RLS using transaction-local merchant context, foreign keys and applicable indexes. Attempts have tenant/intent/operation-key uniqueness and a partial unique index allowing one successful attempt per intent. Check constraints restrict methods, statuses and capture modes. The existing ledger reference uniqueness remains the posting backstop.

Payment locks serialize attempt creation, capture, expiry and refund actions on PostgreSQL. Merchant locks serialize inbox event-key claims across payments and method-setting upserts. After committing a durable inbox receipt, processing reacquires the payment lock, restores transaction-local tenant context and refreshes attempt/inbox rows. Receipt persistence and financial processing are separate transactions: a crash leaves a pending inbox row for authorized replay. This explicit inbox is separate from outbound merchant webhook deliveries.

No SQLite concurrency equivalence is claimed. SQLite is a local fallback; concurrency verification uses restricted PostgreSQL roles.

| Record | State / evidence ownership |
|---|---|
| PaymentIntent | Customer transaction; one eligible capture across attempts |
| PaymentAttempt | Method, scenario, operation key, outcome, expiry, safe reference |
| Authentication | Attempt authentication status plus immutable outbox transition evidence |
| Authorization | Separate attempt authorization status; no charge posting |
| Capture | Separate capture status, shared charge ledger transaction and fee allocation |
| Refund | Pending, failed or succeeded; pending reserves headroom, success posts compensation |
| Dispute | Existing distinct dispute/evidence/reviewer records; card capability required |
| Settlement | Existing imported/matched synthetic settlement evidence only |
| Payout | Existing connected-account payout records; not inferred from capture or allocation |
| Connected allocation | Existing versioned fee/seller split; recorded allocation is not delivered funds |

## New API contracts

All authenticated APIs use the existing merchant session/role enforcement. Configuration writes require the merchant owner. Viewer/developer/privacy roles retain existing financial-write restrictions. New simulator paths use session authorization; scoped developer keys do not automatically gain inbox privileges.

| Route | Contract |
|---|---|
| `GET /v1/payment_methods` | Registry capabilities and merchant enabled state |
| `PUT /v1/payment_methods/{method}` | Owner-only `{enabled: boolean}`; audited, no live switch |
| `POST /v1/payment_intents/{id}/attempts` | Idempotency-Key; `{method_id, scenario, capture_mode}`; returns attempt |
| `GET /v1/payment_intents/{id}/attempts` | Authorized method attempt history |
| `POST /v1/payment_intents/{id}/attempts/{attempt}/actions` | `{action: approve|fail|cancel|expire|capture|recover}`; transition validation |
| `POST /v1/checkout/{link}/pay` | Optional new method_id/scenario/capture_mode; existing payment response; omission preserves legacy token flow |
| `GET /v1/checkout/{link}/methods` | Only eligible enabled implemented methods |
| `GET /v1/checkout/{link}/state` | Public safe state; omits tenant IDs, operation keys and event payloads |
| `POST /v1/checkout/{link}/actions` | Local synthetic actions; capture forbidden; unavailable links blocked |
| `GET /checkout/{link}/test-bank` | Local bank approval simulator, fixed checkout return destination |
| `POST /v1/simulator/events` | Authenticated, HMAC-verified synthetic inbound event; durable inbox result |
| `POST /v1/simulator/events/{inbox}/retry` | Authorized replay of pending processing; no signature bypass for inserting events |
| `GET /v1/payment_methods/report` | Method attempts/success rates, captured/authorized/pending amounts, fees, allocations, refunds, disputes, settlement evidence, inbox counts and account payout evidence |
| `POST /v1/payment_method_consents` | Explicit true consent, authorized customer, card only, scoped synthetic reference; actual_mandate=false |
| `POST /v1/subscriptions` | Optional saved_method_reference; matching recurring consent required; new bound renewals use method engine |
| `POST /v1/payment_intents/{id}/refunds` | Optional scenario success/pending/failure; default preserves immediate synthetic refund |
| `POST /v1/payment_intents/{id}/refunds/{refund}/resolve` | Finalize pending synthetic refund once; outcome success/failure |

Method settings are available at `/payment-methods`. Checkout remains `/checkout/{link}`. Merchant payment detail controls use attempt actions, including manual capture. Technical evidence stays in authorized details. Ask Veltra explains recorded method states and failure causes, transfer mismatches and observed attempt success rates; it performs no actions and requests a selected payment when evidence is missing.

### Signed simulator envelope

`X-Veltra-Timestamp` is epoch seconds, within 300 seconds of server time. `X-Veltra-Signature` is hex HMAC-SHA256 over `timestamp + '.' + exact_raw_body`, using deployment-provided `VELTRA_SIMULATOR_EVENT_SECRET`. Missing configuration returns 503. Authorization is checked separately. Never use a real provider signing secret here.

Body: `{provider:"veltra_simulator",event_key,attempt_id,outcome,amount,currency:"PHP",reference}`. Amount is a strict positive integer; outcome is success/failed/canceled/expired/unknown. Extra fields and unknown providers are rejected. Maximum body size is 4096 bytes. Mapping must resolve an authorized tenant attempt. Mismatched amount/reference persists as unmatched and posts nothing. Repeated event keys with matching content increment duplicate evidence; conflicting content returns 409. Terminal outcomes ignore late conflicting events. A signed success cannot bypass a pending card challenge. Browser approval is an explicitly local sandbox control which creates internal simulator evidence; it is not a real provider callback endpoint.

## State diagrams matching the implementation

### Unified checkout
```mermaid
flowchart TD
  Link[Resolve checkout link] --> Eligible[Server filters enabled methods]
  Eligible --> Start[Lock intent and create or recover attempt]
  Start --> Method{Selected method}
  Method --> Card[Card authorization or challenge]
  Method --> Approval[Wallet or test bank approval]
  Method --> Incoming[QR or transfer confirmation]
  Card --> Capture[Eligible authoritative capture]
  Approval --> Inbox[Internal simulator inbox]
  Incoming --> Inbox
  Inbox --> Capture
  Capture --> Ledger[Shared ledger and fee allocation]
  Ledger --> Receipt[Receipt and outbound event]
```

### Synthetic card authentication
```mermaid
flowchart LR
  Pending[Challenge pending] --> Decision{Synthetic response}
  Decision --> Approved[Authentication approved]
  Decision --> Failed[Authentication failed]
  Pending --> Expired[Challenge expired]
  Approved --> Auth[Separate issuer authorization]
  Auth --> Hold[Authorized]
  Hold --> Mode{Capture mode}
  Mode --> Automatic[Capture automatically]
  Mode --> Manual[Await merchant capture]
```

### Authorization and capture
```mermaid
stateDiagram-v2
  [*] --> requires_payment_method
  requires_payment_method --> requires_action
  requires_payment_method --> requires_capture
  requires_payment_method --> processing
  requires_payment_method --> failed
  requires_action --> requires_capture
  requires_action --> failed
  requires_capture --> succeeded: capture
  requires_capture --> failed: capture failure
  requires_capture --> expired
  requires_capture --> canceled
  processing --> unconfirmed
  unconfirmed --> requires_capture: card recovery
  processing --> succeeded: matched noncard event
  failed --> requires_payment_method: new attempt on same intent
```
The retry arrow represents a new attempt; terminal attempts never change outcome. The intent goes directly to the new attempt's effective state during creation. Expiry/cancellation can also terminate pending actions or processing.

### Wallet approval
```mermaid
flowchart LR
  Wallet[Wallet attempt] --> Pending[Approval pending]
  Pending --> Response{Approve or decline}
  Response --> Inbox[Authoritative local event]
  Inbox --> Verified{Validate and deduplicate}
  Verified --> Captured[Capture on success]
  Verified --> Failed[Failure without posting]
```

### QR reference
```mermaid
flowchart LR
  QR[Nonpayable synthetic reference] --> Pending[Await confirmation]
  Pending --> Inbox[Simulated incoming event]
  Inbox --> Match{Amount and reference match}
  Match -->|Yes| Capture[Capture]
  Match -->|No| Unmatched[Record unmatched evidence]
  Pending --> Expiry[Expiry without posting]
```

### Bank transfer and virtual account
```mermaid
flowchart TD
  Reference[Nonpayable instructions or account reference] --> Incoming[Incoming synthetic notification]
  Incoming --> Match{Exact amount currency and reference}
  Match -->|No| Investigate[Unmatched evidence and no capture]
  Match -->|Yes| Dedup{New event and active attempt}
  Dedup -->|Yes| Capture[Shared capture]
  Dedup -->|No| Ignore[Duplicate or terminal evidence]
```

### Provider event processing
```mermaid
flowchart TD
  Request[Merchant authorized simulator event] --> Verify[HMAC timestamp schema identity]
  Verify --> Map[Resolve tenant and payment mapping]
  Map --> Lock[Lock payment and merchant event namespace]
  Lock --> Dedup[Deduplicate event key and hash]
  Dedup --> Durable[Commit inbox receipt]
  Durable --> Restore[Restore tenant context and reacquire payment lock]
  Restore --> Process[Refresh records and validate transition]
  Process --> Commit[Commit outcome ledger allocations and outbox]
  Durable --> Retry[Pending row survives interruption]
  Retry --> Restore
```

### Payment attempt ERD
```mermaid
erDiagram
  MERCHANT ||--o{ PAYMENT_INTENT : owns
  PAYMENT_INTENT ||--o{ PAYMENT_ATTEMPT : records
  PAYMENT_ATTEMPT ||--o{ PROVIDER_EVENT_INBOX : receives
  MERCHANT ||--o{ MERCHANT_METHOD_CONFIGURATION : configures
  CUSTOMER ||--o{ PAYMENT_METHOD_CONSENT : authorizes_synthetic_use
  PAYMENT_METHOD_CONSENT ||--o{ SUBSCRIPTION_METHOD_BINDING : scopes
  SUBSCRIPTION ||--o| SUBSCRIPTION_METHOD_BINDING : opts_in
  PAYMENT_INTENT ||--o{ REFUND : compensates
  PAYMENT_INTENT ||--o{ LEDGER_TRANSACTION : references
```
Ledger references are polymorphic existing reference IDs; that diagram edge is a logical relationship rather than a newly added SQL foreign key.

### Refund state machine
```mermaid
stateDiagram-v2
  [*] --> pending: simulated pending request
  [*] --> succeeded: default immediate success
  [*] --> failed: simulated failure
  pending --> succeeded: authoritative local resolution
  pending --> failed: failed local resolution
  succeeded --> [*]: ledger and allocation compensation once
  failed --> [*]: no posting and release reservation
```

### Platform fee posting
```mermaid
flowchart LR
  Capture[Capture PHP 100000 minor units] --> Gross[Debit clearing and credit merchant payable]
  Gross --> Policy[Historical policy snapshot at 200 bps]
  Policy --> Fee[Debit merchant payable and credit fee 2000]
  Policy --> Seller[Debit merchant payable and credit seller 98000]
  Fee --> Balance[Every transaction balanced]
  Seller --> Balance
```

### Settlement reconciliation
```mermaid
flowchart LR
  Capture[Recorded capture] --> Import[Existing synthetic settlement import]
  Import --> Compare{Net captured less succeeded refunds matches}
  Compare --> Matched[Matched settlement evidence]
  Compare --> Mismatch[Existing reconciliation exception]
  Matched --> Report[Evidence only in reporting]
  Payout[Separate connected account payout] --> Report
```

### Method eligibility
```mermaid
flowchart LR
  Registry[Implemented simulator] --> Enabled[Merchant enabled]
  Enabled --> Currency[PHP and local PH scope]
  Currency --> Amount[Amount within limits]
  Amount --> Options[Applicable scenario and capture mode]
  Options --> Checkout[Offer and validate again at start]
```

## Service pseudocode

```text
create_intent(request, tenant, operation_key):
    validate integer PHP amount and customer ownership
    reuse existing intent if original idempotency hash matches
    otherwise persist intent plus creation event using existing service

select_eligible_methods(intent, tenant):
    intersect implemented registry, merchant enabled flags, currency and amount limits
    keep live provider availability false

start_attempt(intent, options, operation_key):
    lock tenant intent; reject live records
    return same-key same-hash attempt; reject conflicting hash
    expire prior overdue attempt; reject existing capture or unresolved active attempt
    validate current server method eligibility and method-specific options
    snapshot fee policy only if absent
    persist attempt; advance method-specific authentication/processing/authorization

handle_authentication(attempt, response):
    expire if due; terminal attempts return recorded outcome
    pending card challenge accepts synthetic approve or fail
    record authentication evidence
    approved challenge calls separate authorize; never writes a charge itself

record_authorization(attempt):
    record authorization status and synthetic expiry
    set requires_capture; auto capture only if selected capture mode permits

capture_payment(attempt):
    hold intent lock; validate eligible authorization or matched noncard confirmation
    fail documented capture-failure scenario without ledger posting
    mark captured and succeeded; post shared idempotent balanced charge
    apply historical fee snapshot and unique Connect allocation; emit receipt/outbox

handle_incoming_event(raw, signature, tenant):
    authenticate session and signature over exact bytes; enforce timestamp and schema
    reject unknown provider and unauthorized attempt mapping
    lock payment then merchant event namespace
    deduplicate_event(event_key, payload_hash)
    persist inbox and commit receipt
    restore tenant RLS; reacquire payment lock and refresh attempt/inbox
    verify exact amount/currency/reference and legal state transition
    ignore terminal late events; reject pending-card-authentication bypass
    apply outcome, financial records and processed evidence transactionally

deduplicate_event(key, hash):
    same key and hash increments duplicate evidence and resumes pending work if needed
    same key with different content conflicts; never recapture

recover_unconfirmed_outcome(attempt):
    inspect current attempt rather than create another charge
    replay pending inbox or use explicit synthetic confirmation action
    apply state-machine and ledger uniqueness checks again

reverse_refund_allocations(refund):
    lock intent; capability-check; reserve pending plus succeeded refund headroom
    failed/pending refund does not post compensation
    on success sum succeeded refunds only, derive cumulative seller/fee deltas
    append existing shared compensation, including negative seller balance after payout

verify_ledger_balance(transactions):
    for each transaction: sum(debits) == sum(credits), all integer minor units
    assert unique charge and unique allocation per eligible capture
    assert cumulative succeeded plus reserved pending refunds <= captured amount
```

## Limits and operational follow-up

Synthetic QR uses a labeled non-payable reference, not a QR Ph payload. There are no real bank accounts, wallets, network mandates or provider acceptance claims. Transfer/virtual-account in-app refunds are intentionally unavailable; mismatch investigation is separate from card disputes. Pending inbox work is replayable via the authorized retry endpoint; automatic scheduling/worker deployment and a genuine provider-specific adapter remain future operational work. Reporting includes recorded settlement/payout evidence only, and account payouts cannot be attributed to a payment method without a separate allocation model. Legacy captures without method attempts stay outside method success-rate denominators. Legacy billing remains its existing token simulator unless explicitly bound to a new recurring consent reference.

Commercial activation requires provider/acquirer agreements, an assessed Philippine operating model and applicable BSP authority/registration, privacy controls, PCI scope determination, security review, reconciliation and operational approval. Nothing in these synthetic tests grants certification or authorization.


## Core Infrastructure Hardening - December 17, 2026

Migration `0020_inbox_worker` extends the existing inbox with owned leases, retry scheduling, dead letters, processing history and forced-RLS heartbeats. It reuses `process_event`, the payment lock, capture/fee/ledger transaction and terminal-event protections. Capture and inbox completion commit together. Claims never post money. PostgreSQL claims use `SKIP LOCKED` and conditional ownership; processing uses payment-before-inbox lock order. Merchant serialization now uses `FOR NO KEY UPDATE`, resolving the reproduced cross-payment foreign-key upgrade deadlock. Synchronous ingestion remains compatible; `VELTRA_INBOX_DEFER_PROCESSING=1` schedules signed events automatically. Owner pending retries retain compatibility; dead-letter replay is audited. The local CLI starts a separate worker; PostgreSQL scopes must be configured explicitly. New contracts: owner `GET /v1/operations/inbox`, owner `GET /v1/operations/integrity`, platform-admin `GET /v1/admin/operations/{merchant}`, public non-secret `/health/runtime`. The provider-neutral adapter delegates to existing simulator services and signature verification; unsupported provider modes fail closed. [Operations](INBOX_WORKER_OPERATIONS.md) documents exact states, security boundaries and limitations. This supersedes the earlier automatic-worker gap.

## Security And Recovery Update - December 18, 2026

Current bounded delivery and remaining acceptance are in [VELTRA_SECURITY_AND_RECOVERY_DELIVERY_REPORT.md](VELTRA_SECURITY_AND_RECOVERY_DELIVERY_REPORT.md). Migration head is `0021_account_challenges`. Local persistent MFA custody/activation, synthetic password recovery and email verification, bounded expiring privacy export pages, additional worker drift/password checks and native browser zoom observations extend the previous milestone. Earlier statements that all recovery is unavailable or rotation is only in memory are historical. Production email/KMS/cookie transport, independent reviews and live rails remain unapproved. VLT-033, VLT-035 and VLT-038 remain PARTIAL; fixed inventories stay 35/38 and 45/48. Exact executed results belong to TEST_RESULTS.md; focused and full totals overlap.

## Dedicated Inbox Privilege Boundary - December 18, 2026

The optional `scripts/postgres_inbox_role.sql` provisioning script runs as the schema owner after migrations and `scripts/postgres_roles.sql`. It creates `veltra_inbox` and the operator-owned `inbox_worker_assignments(login_name, merchant_id)` table. Grant this group to a distinct NOSUPERUSER/NOBYPASSRLS/NOCREATEDB/NOCREATEROLE login with no runtime/outbound memberships. Provision merchant assignments as the owner; the worker can read only its own assignment rows and cannot edit them. Restrictive assigned-merchant policies intersect the existing forced tenant policies, so changing `app.merchant_id` does not authorize another merchant. Platform session-dependent read policies are scoped to `veltra_runtime`, leaving worker tenant policies intact without exposing session tables.

Only capture/recovery tables receive worker grants. Verification access is column-limited to merchant/state/expiry; passwords, sessions, MFA, API keys and submitted identity references are unavailable. Ledger rows receive necessary INSERT/SELECT authority, without UPDATE/DELETE. This is a trusted backend capture identity within assigned merchants, not a safe SQL credential for arbitrary untrusted financial commands. Existing append-only triggers and balance/capture invariants remain required.

Set `INBOX_DATABASE_URL` for the inbox launcher and supervised inbox process. Use a private inbox-only environment file (`VELTRA_INBOX_ENV_FILE` for staging), with `DATABASE_URL` also pointing to that dedicated login so the process does not inherit API credentials. Startup rejects broad runtime/outbound memberships for this configured mode. URL values must remain private. Without this option, the earlier restricted runtime connection remains a compatible fallback. No deployed credential or user database was changed by local acceptance.

New tests deny secret/reference reads, ledger edits/deletes, role escalation, assignment writes, changed-GUC unassigned-merchant access and pooled tenant leakage, and exercise duplicate worker claims plus all six synthetic captures. Exact results are in TEST_RESULTS.md. Independent security review, production credential custody and grant-drift operations remain open. Historical controls and limits follow.

2026-12-14 intelligence boundary: search/explanation use authenticated tenant-scoped read queries; webhook ownership joins scope both events and endpoints. Scoped API keys cannot access cross-module tools. Viewer sessions may use the strictly read-only explanation POST; viewer financial writes remain forbidden. There is no executable SQL/code/shell/financial tool or external LLM. Untrusted titles render as text; secret/internal-error fields are excluded. PostgreSQL RLS and injection/reference/key tests are described in INTELLIGENT_WORKSPACE.md.

## Sandbox controls added in the integration

Security settings now enforce encrypted TOTP with anti-replay counters and hashed one-use recovery codes, hashed scoped API credentials with rotation/revocation, durable per-email/per-credential rate windows, merchant role restrictions and session listing/revocation. Membership creation cannot assign owner/platform roles; platform operators remain provisioned separately. Sensitive security, privacy, Connect, automation and administrative actions record actor/role/time/reason/entity/previous/resulting state in immutable audit tables.

Use a restricted runtime PostgreSQL login, migrate through `0014_security_controls`, and apply `scripts/postgres_roles.sql`. Never use an owner/superuser as the API identity. MFA secrets require the ignored local key or `VELTRA_MFA_ENCRYPTION_KEY`; do not publish it. Key-management operations require password and configured MFA. Existing secrets are never returned by list endpoints. These sandbox controls do not establish production approval, edge abuse protection, KMS custody or full accessibility/security assessment.


# Security notes

This is a local sandbox prototype. Never use it for real payment or identity data. Do not expose the development server publicly. Use synthetic customer information and simulator tokens (`tok_success`, `tok_declined`, `tok_timeout`, `tok_requires_action`). The application does not accept card numbers or CVV.

Passwords use PBKDF2-HMAC-SHA256 with per-user random salts. Session tokens are high-entropy random values; only SHA-256 hashes are stored. Domain queries include the authenticated merchant ID. PostgreSQL migrations 0004 through 0008 enable and force RLS on tenant tables, including disputes, settlement rows, risk rules/reviews, graph links and insight snapshots. App context is transaction-local, and the tested app role has neither superuser nor BYPASSRLS privileges. Apply `scripts/postgres_roles.sql` as the database owner and grant its NOLOGIN groups to separately managed logins. The webhook worker bypasses RLS but receives table grants only for webhook delivery tables. This prototype RLS setup still needs independent security review and production operations controls.

Webhook endpoint creation and every delivery attempt restrict destinations to HTTP loopback addresses after DNS/IP checks. The worker disables proxies and redirects, uses a timeout, signs the exact request body with HMAC-SHA256 over timestamp, stable event ID and body, and records attempt history. Receivers must verify the signature with a short timestamp tolerance and deduplicate on `Veltra-Event-Id`: delivery is at-least-once across timeouts and worker restarts. Endpoint secrets are currently stored in the sandbox database and returned by the endpoint creation response; rotate or delete the sandbox database rather than reusing any secret elsewhere. Never commit secrets or reuse local sandbox credentials.

## Session and synthetic review controls (2026-12-13)

`POST /v1/auth/logout` expires only the authenticated session and emits a security event without token material. The merchant sign-out button calls this endpoint before clearing its token. Platform review requires a `platform_reviewer` user role, provisioned out of band by a database operator in a sandbox; there is no default administrative account or public role-grant endpoint. Review is limited to a specified merchant, rejects self review, and records actor, role, reason, timestamp and states. Full platform administration, access review and MFA remain unfinished. Browser tokens still use localStorage; production session hardening is unresolved.

## Integration Credential Boundary ? 2026-12-14

`My_API_Keys/` is ignored and had no tracked files at inspection. Its only file was empty. Central configuration rejects malformed/oversized/duplicate JSON, local files outside development, symlink files, Unix group/other access and unsupported activation. Status is platform-admin only and never returns credential values. Windows private ACL provisioning remains operator-managed. No external provider has been configured or verified. See INTEGRATIONS.md.


## Account Access And Orientation - 2026-12-14

The standalone access UI keeps existing bearer transport for compatibility.
Password-first MFA uses two calls to the existing login endpoint: the first
returns 401 with `X-Veltra-MFA-Required: true` only after a correct password and
active membership; the second resubmits the password and factor for full server
verification. There is no partially authenticated session or new challenge token.
Both calls consume the existing durable per-email login rate window. Passwords
remain in page memory only during the MFA step, cleared on navigation, success,
back/cancel, or a five-minute UI timeout. That timeout grants no server authority.
Existing TOTP counter locking and one-use recovery hashes remain authoritative.

Registration retains 12-character passwords and atomic merchant/owner/session
creation, adds email/business validation and a durable per-email registration
rate window, and catches uniqueness races with full rollback. Public errors use
generic credential/conflict guidance without raw database text. Registration's
201/409 behavior is preserved for compatibility; generic wording is not a claim
of complete resistance to registration enumeration or timing analysis.

New `merchant_onboarding` records contain only optional orientation progress,
protected by forced tenant RLS and owner-only API updates. They never modify
identity approval or payment capabilities. Registration and login success,
existing MFA events, logout, and orientation updates are auditable. Raw passwords,
authenticator setup keys, recovery codes and bearer tokens are not audit fields.
One-time enrollment material appears only after authenticated password proof;
previous secrets/recovery codes are never fetched. Explicit downloads remain
the user's responsibility to store securely.

Workspace/operations conceal their shell until `/v1/me` succeeds, hide stale
content on page exit, reload persisted history pages, and react to token changes
in another tab. Logout clears local credentials after server revocation succeeds;
a network failure remains visible and is not reported as successful logout.
An invalid/revoked/expired session or disabled membership returns to sign-in.

Future transport decision: Secure HttpOnly SameSite cookies can reduce token
exposure to JavaScript, but require CSRF protections, origin checks, session
rotation/expiry review, and compatibility tests across all current interfaces,
API clients and CLI integrations. No transport migration is claimed here.
Password reset and email verification are unavailable without an approved
delivery provider and recovery policy. Live payment processing remains disabled.


## Guided Payment Demo UI - 2026-12-15

The payment demo verifies `/v1/me` before protected preparation and before reading merchant results. Missing/expired/revoked sessions disable mutations, clear stale visible evidence and retain only the allowlisted `/payment-demo` sign-in destination. MFA verification remains in the existing access flow. Read-only memberships cannot prepare/refund through the UI; backend role checks remain authoritative. Browser storage remains bearer-based under the existing security model; no cookie/CSRF transport migration is claimed. Customer checkout runs without a merchant session. Public receipt responses add only a payment reference to the prior safe allowlist; merchant ledger, allocations and refund details require tenant-scoped authorization. Platform revenue requires platform_admin on the server. Tests provision synthetic administrator roles directly in disposable databases only. Secrets, local databases, clusters, original supplied bundles and backups are excluded from Git.


## Payment Links Management ? 2026-12-16

Payment-link creation keys are merchant-scoped under a database unique constraint; matching requests replay, different payloads return 409, and insert races recover the winning row after rollback with tenant context restored. New nullable fields retain legacy records without expiry or retrospective keys. Disable and first checkout lock the same PostgreSQL row; checkout rechecks expiry/disabled state after locking. Existing reserved attempts replay their original payment even after disable/expiry; no new payment is authorized. Receipts and captured history survive disabling. API detail, filters and mutations require current merchant authorization; public checkout URLs retain their existing capability model. The UI uses safe text rendering and clears stale evidence on expired sessions/token changes. Bearer localStorage remains the existing unresolved production transport boundary. A per-merchant pending creation key and form signature are kept in tab sessionStorage for lost-response/reload recovery; no API credential is stored in checkout URLs. No customer-open identifiers, IPs or tracking cookies were introduced. Creation/disable events use the existing transactional outbox; current sandbox audit retention is indefinite and production retention governance remains outstanding.


## Natural-Language Presentation Update - 2026-12-16

Payment-link expiration presets, Philippine Time formatting, immediate creation feedback, readable checkout receipts and selected workspace labels are implemented. Exact IDs remain available in authorized details; accounting and live-payment settings are unchanged. See [PAYMENT_LINKS.md](PAYMENT_LINKS.md) for behavior, verification evidence and limitations. Approved logo/favicon integration is blocked: no ZIP or production export was found in the recursive workspace search; existing Canva board previews are unsuitable. The current wordmark remains. Broader copy review and full branding acceptance remain pending.


Follow-up review (2026-12-16): repeated the hidden/nested asset search and inspected all five 596 x 336 Canva board previews. No production logo export or archive exists locally; approved logo/favicon installation remains blocked. Development continued with readable Billing, Connect, Automation, Security, Privacy and risk summaries, explicit technical disclosures, date-boundary fixes and pending-checkout guidance. See PAYMENT_LINKS.md for exact asset evidence and remaining limits, and TEST_RESULTS.md for executed verification. Live processing remains disabled.


Original Canva PDF integration (2026-12-16) supersedes the earlier logo blocker: the subsequently supplied `Veltra Logo Design Board.pdf` identifies approved Canva design `DAHdqwy3ht0` and contains original transparent monograms plus native wordmark glyphs. Those objects now provide the shared light/dark application logos, receipt branding, app icon and favicon. No preview crop, tracing, replacement font or bitmap upscaling was used. See PAYMENT_LINKS.md and `backend/ui/brand/manifest.json` for provenance, UI coverage, extraction method and source-resolution limits. Live processing remains disabled.


## Human-Readable Financial UI - December 16, 2026

Presentation-only changes retain existing endpoint authorization, merchant isolation, RLS, MFA, ledger and idempotency contracts. Collapsed technical disclosures do not confer permissions. Browser tests verify foreign payment and fee-evidence requests are denied. Shared UI errors suppress code-like/SQL diagnostics and server failures; safe guidance remains visible. Approved artwork and live-processing controls are unchanged. See [HUMAN_READABLE_UI_AUDIT.md](HUMAN_READABLE_UI_AUDIT.md) and current TEST_RESULTS.md evidence.


## Synthetic Payment Methods - December 16, 2026

No PAN, CVV, PIN, OTP, wallet secret or bank credential is collected. New synthetic schemas reject extra credential fields; references cannot receive funds. Owner settings cannot enable a live provider. The local test-bank return is fixed to same-origin checkout.

The simulator inbox separately requires merchant authorization, exact-body HMAC using distinct `VELTRA_SIMULATOR_EVENT_SECRET`, a 300-second timestamp window, provider identity/schema validation, tenant mapping, exact amount/currency/reference, deduplication and valid state transitions. Missing secret disables signed inbound receipt. Receipt commits restore transaction-local RLS before processing. New tables force tenant RLS. Pending card authentication cannot be bypassed through an incoming success or legacy confirm/resolve.

Public synthetic approval controls are sandbox-only and do not authenticate real providers. Synthetic recurring consent is not a genuine mandate. Keys do not establish processing permission or certification; commercial activation requires verified provider, regulatory, privacy, PCI, security and operational arrangements.


## Core Infrastructure Hardening - December 17, 2026

The inbox executable rejects PostgreSQL superuser/BYPASSRLS logins and uses the existing restricted runtime role with transaction-local merchant context restored after every boundary. New history/heartbeat tables force tenant RLS. Claims are token-fenced and processing verifies persisted schema/hash/provider/ownership before financial effects. HTTP replay now requires the merchant owner; local CLI replay is a trusted operator action with audit evidence. Diagnostics omit raw payloads and secrets; failure histories store exception classes rather than messages. Platform-wide operational reports require the existing platform-admin role. Production/live activation fails startup validation. The API/worker tenant-GUC mechanism assumes a trusted backend/operator; this work does not claim database-client impersonation resistance or a separately provisioned least-privilege inbound role. No raw card collection or external provider activation was added. See [Inbox Worker Operations](INBOX_WORKER_OPERATIONS.md).

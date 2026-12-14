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

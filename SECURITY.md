# Security notes

This is a local sandbox prototype. Never use it for real payment or identity data. Do not expose the development server publicly. Use synthetic customer information and simulator tokens (`tok_success`, `tok_declined`, `tok_timeout`, `tok_requires_action`). The application does not accept card numbers or CVV.

Passwords use PBKDF2-HMAC-SHA256 with per-user random salts. Session tokens are high-entropy random values; only SHA-256 hashes are stored. Domain queries in this slice include the authenticated merchant ID. This does not replace database-enforced RLS; PostgreSQL policies and least-privileged roles remain a required gap before production.

Webhook endpoint creation and every delivery attempt restrict destinations to HTTP loopback addresses after DNS/IP checks. The worker disables proxies and redirects, uses a timeout, signs the exact request body with HMAC-SHA256 over timestamp, stable event ID and body, and records attempt history. Receivers must verify the signature with a short timestamp tolerance and deduplicate on `Veltra-Event-Id`: delivery is at-least-once across timeouts and worker restarts. Endpoint secrets are currently stored in the sandbox database and shown once at creation; rotate or delete the sandbox database rather than reusing any secret elsewhere. Never commit secrets or reuse local sandbox credentials.

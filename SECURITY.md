# Security notes

This is a local sandbox prototype. Never use it for real payment or identity data. Do not expose the development server publicly. Use synthetic customer information and simulator tokens (`tok_success`, `tok_declined`, `tok_timeout`, `tok_requires_action`). The application does not accept card numbers or CVV.

Passwords use PBKDF2-HMAC-SHA256 with per-user random salts. Session tokens are high-entropy random values; only SHA-256 hashes are stored. Domain queries in this slice include the authenticated merchant ID. This does not replace database-enforced RLS; PostgreSQL policies and least-privileged roles remain a required gap before production.

Webhook delivery only accepts localhost receiver URLs. Do not loosen this boundary before DNS/IP validation, redirect restrictions, timeout/response limits, delivery isolation and security review. Never commit secrets or reuse local sandbox credentials.

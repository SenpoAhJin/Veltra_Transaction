# Secure Integrations

## Discovery — 2026-12-14

No providers discovered. The ignored `My_API_Keys/my_keys.md` is zero bytes on disk. No credential files were tracked at inspection; local and fetched main both started at `79686cd`. Unsaved editor content is unavailable to the server.

Inventory: no credential types, scopes, SDKs, permissions or verified connections can be established from an empty file. No provider adapters or external AI calls are activated. Ask Veltra now includes explicit deterministic intent classification and external-data-sharing metadata. Existing tenant-scoped search, deterministic financial answers, record relationships, rule results, recommendations, English/Taglish terms and explicit unknowns remain the fallback. No experimental ML performance is claimed.

## Server Configuration

`backend/integrations.py` centralizes configuration. `VELTRA_INTEGRATIONS_JSON` defaults to `{"providers":[]}`. An inventory-only placeholder example is:

```json
{"providers":[{"provider":"example","credential_env":"VELTRA_EXAMPLE_TOKEN","enabled":false}]}
```

The example is not a supported or discovered provider. Set the named environment variable through authorized secret provisioning. Never put credentials into source or frontend variables. Configuration currently rejects activation: actual adapters, official API compatibility, model access, scopes, bounded retries/timeouts, costs and approved data-sharing policy must be established for each real provider first. No health check consumes quotas. Configured does not mean valid, available or authorized.

Development can explicitly set `VELTRA_ENV=development` and `VELTRA_CREDENTIAL_DIRECTORY` to an absolute private directory containing `integrations.json` in the same schema. The loader does not execute or recursively discover files. Environment JSON and local JSON are alternatives; an explicitly selected local file takes precedence and errors fail closed. Unix files must exclude group/other permissions (0600 recommended). On Windows provision a user-restricted ACL; the loader does not modify shared OneDrive ACLs. Symlink files, oversized input, duplicate fields, malformed schema and unsupported enabled configurations are rejected with fixed error text. Credentials are omitted from representations and status output. Do not serialize internal configuration objects yourself.

The `SecretStore.read(name)` protocol supports an operator-supplied managed store through `load_configuration(..., store=...)`; use `secret_reference` instead of `credential_env`. No production store is configured or claimed. The web status loader currently uses environment/local configuration only. Each read reloads values for rotation; no values are cached. Rotate at the provider, replace the supplied value, and re-inspect status. No automatic rotation is performed.

## Access And Verification

`GET /v1/admin/integrations` and Administration's Integration Status panel require the existing `platform_admin` role. They show only metadata: configured state, disabled state, unverified validity, unknown availability, no verification time, no authorized capabilities, no usage, operator-managed rotation and safe error categories. Merchant owners receive 403. No configuration editing or credential endpoint exists.

Run `.venv312/Scripts/python.exe -m pytest -q tests/test_integrations.py` for synthetic configuration, redaction, rotation, managed-store failure and authorization checks. Existing browser tests exercise the administrative panel at 390 × 844 and Ask Veltra at seven widths. Missing/revoked provider tokens, rate limits and network faults cannot be live-verified without a configured provider; no network adapter exists to exercise them.

## Approved Logo

The connected Canva account successfully read `DAHdqwy3ht0`, titled Veltra Logo Design Board, with five 1920 × 1080 pages. Available connected tools have no export/download operation. Preview thumbnails are not approved production exports. No logo or favicon was replaced. An authorized original SVG/PNG export is still required.

Live financial processing remains disabled; this configuration does not alter simulator, ledger, migrations or PostgreSQL RLS behavior.

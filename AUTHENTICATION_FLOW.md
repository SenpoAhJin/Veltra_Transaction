## Security And Recovery Update - December 18, 2026

Current bounded delivery and remaining acceptance are in [VELTRA_SECURITY_AND_RECOVERY_DELIVERY_REPORT.md](VELTRA_SECURITY_AND_RECOVERY_DELIVERY_REPORT.md). Migration head is `0021_account_challenges`. Local persistent MFA custody/activation, synthetic password recovery and email verification, bounded expiring privacy export pages, additional worker drift/password checks and native browser zoom observations extend the previous milestone. Earlier statements that all recovery is unavailable or rotation is only in memory are historical. Production email/KMS/cookie transport, independent reviews and live rails remain unapproved. VLT-033, VLT-035 and VLT-038 remain PARTIAL; fixed inventories stay 35/38 and 45/48. Exact executed results belong to TEST_RESULTS.md; focused and full totals overlap.

# Account Access And Merchant Onboarding

## Reference And Scope

Read from the connected Canva account on 2026-12-14: [Veltra Access Blueprint](https://www.canva.com/design/DAHdskY08jk), design `DAHdskY08jk`, revision 2, 11 pages. The returned title differs from the longer title in the request, but its content covers the requested authentication/onboarding milestone. All returned text was inspected: current/target flow, registration decisions, MFA state machine, sessions/recovery, screen wireframes, data model, sequence diagrams, pseudocode/error matrix, acceptance matrix and handoff order. No design edits were made and visual pixel parity is not claimed.

Existing backend source remains authoritative. This milestone reuses password/session hashing, expiring/revocable bearer sessions, encrypted TOTP, locked counters, recovery hashes, durable login throttling, memberships, audit and PostgreSQL RLS. Live financial processing remains disabled.

## Implemented Flow Mapping

All access screens use `/access`, selected by guarded page state. `screen=signin`, `screen=register`, `screen=recovery-info`, and authenticated `screen=enroll` are supported entry points. Bearer/MFA/password credentials never enter URLs. The newer synthetic recovery link uses an immediately cleared fragment, as described in the current report. `next` accepts only allowlisted local workspace routes and bounded record/type parameters.

| Canva Flow | Implemented Route / State | Backend Endpoint | Transition / Validation | Security Control | Acceptance Evidence |
|---|---|---|---|---|---|
| Welcome choice | `/access`, Welcome | None | Choose Sign In or Create Account | Separate shell; no merchant sidebar | Seven-size Chromium access journey |
| Register | `/access?screen=register` | `POST /v1/auth/register` | Business name, valid email, password at least 12 characters, matching confirmation | Server validation; normalized unique email; atomic merchant, owner, session, orientation and audit | `test_access.py`, clean browser journey |
| Invalid registration | Registration with inline feedback | Same | Native constraints and associated password-mismatch error; generic server validation | No partial workspace or client-side authorization | Invalid input and mismatch checks |
| Existing email / retry | Registration, retry guidance | Same | HTTP 409; sign-in alternative; form values retained | Uniqueness race rolls back losing transaction; no raw database error | API retry test; concurrent PostgreSQL test captures both attempted merchant IDs and verifies only winner persists |
| Sign in | `/access?screen=signin` | `POST /v1/auth/login` | Email/password only; no business name or unconditional MFA field | Existing password checks and durable 10-attempt/email/minute limit; disabled membership denied | Existing security/session suites; clean browser journey |
| MFA required | Verify Your Sign-In | Same | Correct password + enabled MFA returns 401 and explicit MFA-required header; then code entry | No partial session issued; credential pair retained only in page memory | MFA signal test, real browser conditional flow |
| MFA verification | Authenticator/recovery state | Same | Password and code resubmitted to existing verifier; success establishes session | Every request rechecks password, membership, rate window, TOTP replay or recovery consumption | API invalid/replay tests; browser invalid/replay/fresh-code journey |
| MFA recovery | Recover MFA Access | Same | Saved recovery code plus account password | Recovery hash consumed atomically once; no recovery-code lookup endpoint | API and browser recovery reuse rejection |
| MFA enrollment | Authenticated `/access?screen=enroll` | `POST /v1/security/mfa/setup`, `/enable` | Password proof, manual TOTP setup instructions, one-time key/codes and explicit download, fresh-code confirmation | Operator encryption key required; setup/enable audited; other sessions revoked; setup material cleared after success/navigation | `test_access_browser.py`, operations MFA regression, existing security tests |
| New merchant orientation | Welcome To Your Workspace | `GET/POST /v1/onboarding` | Confirm saved merchant, review sandbox, offer MFA, continue or skip | Owner-only updates; ordered/idempotent steps; optional skip; no capability grant | API cross-session/tenant/role checks, browser refresh |
| Authenticated workspace | Allowlisted local destination | `GET /v1/me`, existing workspace APIs | Load merchant and role; platform administrators default to Administration | Backend permissions remain authoritative; views gated by session check | Existing operational, financial, role and tenant suites |
| Session expiry / revocation | Return to sign-in | Existing protected APIs / `/v1/me` | Invalid token removed; stale shell concealed | No privileged response without valid session; back/forward restore reloads; cross-tab token changes reload | Existing session expiry tests; browser DB-expired synthetic token |
| Logout | Workspace and operations Sign Out | `POST /v1/auth/logout` | Revoke current server session, then clear local token and return | Network failure remains an error; not a fake logout success | Existing session revocation tests; browser logout and return sign-in |

## MFA Staging And Lifetime

No new authentication-challenge table or endpoint is needed. The first login call does not establish an authentication authority that can be completed independently: the second call repeats full credential verification. The MFA-required header is sent only after the password and membership checks succeed. Unknown emails and wrong passwords share the existing generic 401 response and do not receive that header. Both calls consume the existing login throttle.

Pending credentials/enrollment proof remain in memory for at most five minutes and are cleared on successful authentication, navigation, cancellation/back, or timeout. Refresh requires entering credentials again. This browser timeout limits sensitive-data lifetime; it is not a server-authentication guarantee or a substitute for existing checks. Authenticator secrets and recovery codes are never written to local/session storage by the application. Existing bearer tokens remain in localStorage for compatibility.

## Persistence And Migration

Migration `0015_merchant_onboarding` follows `0014_security_controls` and adds only `merchant_onboarding`. Rows store merchant ID, orientation step, completion/skip flags and update time. The new registration transaction creates the row with the merchant/owner/session. Existing merchant accounts have no new mandatory steps; absence of a row means orientation is not applicable. Existing membership accounts are not merchant owners and cannot advance it.

The table has forced merchant RLS on PostgreSQL. Existing runtime/default table grants in `scripts/postgres_roles.sql` apply; the worker receives no new table access. The migration supports both fresh installation (historical initial migration imports current metadata) and an existing schema where this table is absent. Historical migrations are unchanged. A previous-head SQLite upgrade test preserves an existing merchant and does not backfill orientation.

Orientation is optional educational guidance. It is neither regulatory approval nor identity verification. Direct access to an authorized sandbox route can skip the guidance; all existing identity/capability restrictions remain server-enforced.

## Blueprint Decisions And Remaining Work

- Terms acceptance and Forgot Password placeholders were omitted: approved policy documents/processes and a delivery provider are unavailable.
- Password reset and email verification are **not implemented**. Account Recovery explains existing MFA recovery and the unavailable email-reset service without a fake success response.
- Existing encrypted-MFA key custody remains operator-managed. Missing configuration fails closed; no insecure browser/test substitute exists.
- Registration keeps its compatible 201/409 semantics with generic conflict wording. This is not complete protection against registration enumeration or timing analysis.
- Secure HttpOnly cookie transport with CSRF protection is **proposed**, requiring review and coordinated UI/API/CLI compatibility tests. Bearer transport is unchanged.
- No approved production logo export was supplied. The accessible Veltra wordmark and specified navy/cobalt/surface colors are used.
- WCAG-oriented labels, error associations, heading focus, keyboard controls and touch targets are implemented and browser-tested. Independent accessibility certification and commercial production readiness are not claimed.

## Verification

Tests: `test_access.py`, `test_access_browser.py`, `test_access_migration.py`, `test_access_postgres.py`, plus existing authentication, MFA/security, mobile, operations, financial and tenant-isolation suites. Verification results are recorded in `TEST_RESULTS.md` after the full run.

Actual responsive captures, with empty synthetic credential fields and no MFA material, are in ignored `.artifacts/access-browser/signin-{width}.png` and `register-{width}.png`. Sizes: 320 x 720, 360 x 800, 375 x 812, 390 x 844, 414 x 896, 430 x 932, 1440 x 900. `testing` requests these actual Sign In/Create Account mobile views at 390 x 844, plus the standing 360 x 800 check.

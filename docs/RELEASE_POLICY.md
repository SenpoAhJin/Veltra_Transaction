# Veltra Versioning, Releases and Change Control

## Preproduction stages
Use **`v0.x.y`** prerelease naming only after confirming no conflicting existing tag and selecting a deliberate product/API compatibility boundary. Tags and GitHub Releases identify engineering artifacts, **not** legal payment-processing authorization.

## Version meaning
- MAJOR: deliberate breaking API contract (under adopted version policy).
- MINOR: compatible product/API capability.
- PATCH: compatible bug/security fix.
- Document CLI version, API version, database migration head, build SHA and image digest separately.

## Release evidence
Every candidate: exact Git SHA, changelog, changed migrations, risk/ledger review, restricted-PG + browser + Windows CLI CI results, artifacts/digests, compatibility and rollback boundary, security limitations, release owner approval.

## Release gates
No real-money rails, bank transfers, KYC or production email without approved external contracts, qualified legal/security/privacy decisions and operational authorization.

## Rollback
Revert source or redeploy only a known schema-compatible prior build. Never automatically downgrade migration history or reverse ledger entries by editing them. Test restore with disposable target first. Document what cannot safely roll back.

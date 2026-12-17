# Encrypted recovery and bounded capacity evidence

## Versioned custody and backup artifacts

`veltra.key_custody` defines immutable key references and a provider-neutral versioned store contract. `KeyRing` reloads key versions for each operation, encrypts with the active version and retains older decrypting versions. Unavailable/revoked dependencies fail closed. `prepare_rotation` requires explicit approval, nonempty ciphertext probes, matching independently recovered versions and successful old/new encryption recovery. It returns an in-memory candidate and never changes the original active key, user key files, MFA database ciphertext or store contents. An operator must verify the complete encrypted dataset and separately approve any actual persistence. No actual user key was rotated.

`veltra.backup_artifacts` implements a bounded encrypted artifact envelope, authenticated manifest metadata, plaintext/ciphertext checksums, schema revision, key dependency references and explicit restore authorization. A provider-neutral storage protocol has an exclusive-create private local implementation. It refuses replacement, path traversal and oversized artifacts. Restore returns verified bytes; it cannot choose a database, overwrite records or authorize itself. The synthetic limit is 32 MiB plaintext and 64 MiB artifact. Large production streaming backups require a separately reviewed design.

The PostgreSQL recovery drill now encrypts its newly generated synthetic dump, removes that transient plaintext, restores bytes only after exact-artifact authorization, validates the manifest/schema/key dependencies, restores into a newly created database and verifies all 54 table digests plus financial integrity/RLS/MFA-key behavior. Decrypted restore files are removed in a `finally` block. The manifest includes versioned backup and MFA dependency references. No existing database, user backup or user key is overwritten or deleted.

Both drill key stores are independently instantiated in memory for recovery verification. These ephemeral synthetic keys are not retained or presented as durable custody: the retained test ciphertext cannot support a later off-site recovery claim. Real MFA continues to use its existing configured key. Managed-store activation, durable independent key backup, revocation policy, recovery authority and approved off-site storage remain open. Local filesystem mode bits do not provision Windows ACLs; the operator must protect the chosen directory.

`tests/test_backup_artifacts.py` exercises approval/probe gates, recovered-version mismatch, retained legacy ciphertext, new-key encryption, unavailable dependencies, authorization denial, revision mismatch, exclusive writes, traversal and ciphertext/manifest/key tampering. The actual encrypted PostgreSQL recovery command is `python scripts/postgres_recovery_drill.py` with an explicitly configured loopback disposable administrator URL. Its report records observed restore and total drill durations. These are measurements of the synthetic drill, not agreed production RPO/RTO. No actual off-site copy or recovery was attempted.

```mermaid
flowchart LR
  D[New synthetic source database] --> P[New pg_dump artifact]
  K[Ephemeral versioned drill keys] --> E[Authenticated encryption and manifest]
  P --> E
  E --> S[Private local artifact store]
  S --> A[Exact-artifact restore authorization]
  R[Independently recovered drill keys] --> V[Verify keys, schema, envelope and checksums]
  A --> V
  V --> T[New disposable restored database]
  T --> F[54-table digests, RLS, financial audit and MFA recovery]
```

## Bounded capacity probe

`python scripts/capacity_probe.py --iterations 3` requires `VELTRA_CAPACITY_TEST_URL` naming an explicit loopback `veltra_coverage*` disposable PostgreSQL database. It rejects privileged runtime identities, creates only synthetic merchant activity and records OS/Python/architecture/logical-CPU/PostgreSQL/workload details. It exercises all six methods, partial refunds, four concurrent captures, durable deferred inbox processing, merchant reports, search and an integrity snapshot. It captures an actual inbox query plan and the financial-table index inventory. It neither resets data nor modifies indexes to improve a measured result.

Observed local run on December 17, 2026 (Philippine Time): Windows 11 build 26300, AMD64, 12 logical CPUs, Python 3.12.10, restricted PostgreSQL 18.6. The report retains the exact workload/environment rather than estimating production hardware capacity.

| Operation | Samples | p50 ms | p95 ms |
|---|---:|---:|---:|
| Intent creation | 25 | 15.302 | 21.154 |
| Partial refund | 12 | 38.819 | 75.829 |
| Four concurrent capture requests | 4 | 129.951 | 179.412 |
| Inbox poll plus authoritative capture | 3 | 52.168 | 69.828 |
| Merchant report | 3 | 21.008 | 30.763 |
| Search | 3 | 43.228 | 138.580 |

The workload verified one 2% fee and PHP 980 allocation per eligible PHP 1,000 capture before refunds and finished with zero financial integrity anomalies. Artifact: ignored `.artifacts/capacity-probe.json`. Transport is in-process HTTP TestClient with real local PostgreSQL, so these are not network API latency measurements. The sample is small and shares the local test environment; no production throughput/availability claim is made. Billing throughput, extended lock contention, sustained queue recovery, large-report plans and production sizing remain unmeasured.

The sampled pending-inbox query used `ix_inbox_due` under the tenant filter after that merchant's queue had drained (zero pending rows); this is evidence of that plan, not proof of index efficiency at large backlog. Four-capture wall-time throughput was 21.889 captures/second and the three-event inbox observation was 18.057 captures/second for this short local workload only. The encrypted recovery drill observed 1.019 seconds for decrypt/pg_restore and 10.751 seconds for the total synthetic drill including setup/seeding/checks; neither is an approved RTO.

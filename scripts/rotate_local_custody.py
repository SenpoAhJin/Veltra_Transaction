"""Explicit operator-only local sandbox custody activation, never a remote KMS.

Provision immutable versions in both stores first. Run with a disposable/approved
owner database URL in VELTRA_CUSTODY_DATABASE_URL. No key/token values are printed.
Windows operators must restrict both directory ACLs before invoking this tool.
"""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sqlalchemy import create_engine, text
from veltra.key_custody import KeyReference, LocalKeyStore


def run(store, recovery, reference, expected, database_url, *, approved):
    # Reading the complete credential set requires independently provisioned
    # operator authority. Never give a merchant owner global key authority.
    audit = store.directory / 'rotation-audit.jsonl'
    event = {'time': datetime.now(timezone.utc).isoformat(), 'action': 'local_custody_activation',
             'version': reference.version, 'status': 'failed'}
    try:
        if not approved: raise PermissionError('Explicit operator approval required')
        engine = create_engine(database_url)
        try:
            with engine.connect() as db:
                if engine.dialect.name == 'postgresql':
                    authority = db.execute(text('SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname=current_user')).scalar()
                    if not authority: raise PermissionError('Full credential inventory requires operator authority')
                probes = tuple(x.encode() for x in db.execute(text("SELECT encrypted_secret FROM mfa_credentials WHERE encrypted_secret <> ''")).scalars())
            if expected is not None and not probes:
                raise ValueError('No credential recovery probes available')
            result = store.activate(reference, recovery, probes, expected=expected, approved=True)
            event['status'] = 'activated'
            return result
        finally: engine.dispose()
    finally:
        # Error types, plaintext, database URLs and keys never enter this record.
        fd = os.open(audit, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(json.dumps(event)+'\n');stream.flush();os.fsync(stream.fileno())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--store', required=True)
    parser.add_argument('--recovery-store', required=True)
    parser.add_argument('--name', default='mfa')
    parser.add_argument('--next-version', required=True)
    parser.add_argument('--expected-version')
    parser.add_argument('--approve', action='store_true')
    args = parser.parse_args()
    try:
        store = LocalKeyStore(args.store); recovery = LocalKeyStore(args.recovery_store)
        if store.directory == recovery.directory: raise ValueError('Separate recovery directory required')
        run(store, recovery, KeyReference(args.name,args.next_version),
            KeyReference(args.name,args.expected_version) if args.expected_version else None,
            os.environ['VELTRA_CUSTODY_DATABASE_URL'], approved=args.approve)
    except Exception:
        print('Custody activation failed; inspect configuration and private audit. Secret details suppressed.',file=sys.stderr)
        return 1
    print('Local custody version activated after recovery verification. Production KMS acceptance remains open.')
    return 0


if __name__ == '__main__': raise SystemExit(main())

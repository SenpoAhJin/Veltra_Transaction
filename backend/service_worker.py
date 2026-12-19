"""Supervised sandbox workers with scoped polls and graceful bounded shutdown."""
import argparse
import json
import os
import signal
import threading
from uuid import uuid4

from backend.service_runtime import KINDS, instance_lock, merchant_scope, state_directory, write_heartbeat


def validate_database(factory, kind):
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    from sqlalchemy import text
    from backend.runtime import ROOT
    config = Config(str(ROOT / 'alembic.ini'))
    config.set_main_option('script_location', str(ROOT / 'migrations'))
    expected = ScriptDirectory.from_config(config).get_current_head()
    with factory() as db:
        if db.get_bind().dialect.name == 'postgresql':
            flags = db.execute(text('SELECT rolsuper,rolbypassrls,rolcreatedb,rolcreaterole FROM pg_roles WHERE rolname=current_user')).one()
            # Only the separately granted outbound identity may bypass RLS.
            if flags[0] or flags[2] or flags[3] or (kind != 'outbound' and flags[1]):
                raise ValueError('Unsafe worker database identity')
            if kind != 'outbound':
                inherited_privilege = db.scalar(text("SELECT EXISTS (SELECT 1 FROM pg_roles WHERE (rolsuper OR rolbypassrls OR rolcreatedb OR rolcreaterole) AND pg_has_role(current_user, oid, 'MEMBER'))"))
                if inherited_privilege:
                    raise ValueError('Unsafe worker role membership')
            if kind == 'inbox' and os.getenv('INBOX_DATABASE_URL'):
                dedicated = db.scalar(text("SELECT pg_has_role(current_user,'veltra_inbox','MEMBER') AND NOT pg_has_role(current_user,'veltra_runtime','MEMBER') AND NOT pg_has_role(current_user,'veltra_worker','MEMBER')"))
                if not dedicated:
                    raise ValueError('Dedicated inbox login must have only the inbox privilege group')
                secrets_visible = db.scalar(text("""SELECT EXISTS (
                    SELECT 1 FROM pg_tables WHERE schemaname='public'
                    AND tablename IN ('users','sessions','mfa_credentials','api_credentials','account_challenges','webhook_endpoints')
                    AND (has_table_privilege(current_user, quote_ident(schemaname)||'.'||quote_ident(tablename), 'SELECT,INSERT,UPDATE,DELETE')
                         OR has_any_column_privilege(current_user, quote_ident(schemaname)||'.'||quote_ident(tablename), 'SELECT,INSERT,UPDATE')))"""))
                mutable_ledger = db.scalar(text("""SELECT EXISTS (
                    SELECT 1 FROM pg_tables WHERE schemaname='public'
                    AND tablename IN ('ledger_entries','ledger_transactions')
                    AND has_table_privilege(current_user, quote_ident(schemaname)||'.'||quote_ident(tablename), 'UPDATE,DELETE'))"""))
                if secrets_visible or mutable_ledger:
                    raise ValueError('Dedicated inbox privilege drift detected')
            owner = db.scalar(text("SELECT pg_has_role(current_user, tableowner, 'MEMBER') FROM pg_tables WHERE schemaname='public' AND tablename='payment_intents'"))
            if owner:
                raise ValueError('Worker cannot own financial tables')
        if db.scalar(text('SELECT version_num FROM alembic_version')) != expected:
            raise ValueError('Database migration is not current')


def poll(kind, merchants, instance):
    from backend.app import SessionLocal
    if kind == 'outbound':
        from backend.webhook_worker import WorkerSessionLocal, process_once
        validate_database(WorkerSessionLocal, kind)
        return process_once(WorkerSessionLocal)
    if kind == 'inbox':
        from backend.inbox_worker import process_once, worker_factory
        factory = worker_factory()
        validate_database(factory, kind)
        for merchant in merchants:
            process_once(factory, merchant=merchant, worker_id=instance)
    else:
        validate_database(SessionLocal, kind)
        from backend.automation_worker import process_once
        for merchant in merchants:
            process_once(SessionLocal, merchant)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kind', choices=KINDS)
    parser.add_argument('--poll-seconds', type=float, default=1)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if not .1 <= args.poll_seconds <= 10:
        parser.error('Poll interval must be between 0.1 and 10 seconds')
    from backend.service_runtime import worker_states
    if args.check:
        return 0 if worker_states()[args.kind] else 1
    stopped = threading.Event()
    for signum in (signal.SIGINT, signal.SIGTERM, *([signal.SIGBREAK] if os.name == 'nt' else [])):
        signal.signal(signum, lambda *_: stopped.set())
    instance = str(uuid4())
    try:
        merchants = () if args.kind == 'outbound' else merchant_scope()
        if args.kind == 'outbound' and not os.getenv('WORKER_DATABASE_URL'):
            raise ValueError('Separate WORKER_DATABASE_URL required')
        with instance_lock(state_directory() / (args.kind + '.lock')):
            write_heartbeat(args.kind, 'starting', instance)
            try:
                while not stopped.is_set():
                    poll(args.kind, merchants, instance)
                    write_heartbeat(args.kind, 'ready', instance)
                    stopped.wait(args.poll_seconds)
            except Exception as error:
                write_heartbeat(args.kind, 'failed', instance)
                if os.getenv('VELTRA_LOCAL_ALERT_DIR'):
                    from veltra.alerting import LocalAlertSink, alert
                    try: alert(LocalAlertSink(os.environ['VELTRA_LOCAL_ALERT_DIR']), 'worker_not_ready', 1)
                    except Exception: print(json.dumps({'service':args.kind,'outcome':'alert_sink_failed'}),flush=True)
                print(json.dumps({'service': args.kind, 'outcome': 'failed', 'error_type': type(error).__name__}), flush=True)
                return 1
            finally:
                if stopped.is_set():
                    write_heartbeat(args.kind, 'stopped', instance)
    except Exception as error:
        # A rejected duplicate must never overwrite the running instance's heartbeat.
        print(json.dumps({'service': args.kind, 'outcome': 'startup_rejected', 'error_type': type(error).__name__}), flush=True)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

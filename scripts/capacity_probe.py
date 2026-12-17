"""Bounded synthetic PostgreSQL capacity observations, never production estimates."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
import math
import os
from pathlib import Path
import platform
import statistics
import sys
import time
from uuid import uuid4
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iterations', type=int, default=3)
    args = parser.parse_args()
    if not 1 <= args.iterations <= 10: parser.error('Iterations must be 1–10')
    from sqlalchemy.engine import make_url
    url = make_url(os.environ['VELTRA_CAPACITY_TEST_URL'])
    if (url.host not in {'127.0.0.1', 'localhost'} or not url.drivername.startswith('postgresql')
            or not url.database.startswith('veltra_coverage')):
        raise ValueError('Explicit local veltra_coverage disposable PostgreSQL database required')
    os.environ['DATABASE_URL'] = url.render_as_string(hide_password=False)
    from fastapi.testclient import TestClient
    from sqlalchemy import text
    from backend.app import app, SessionLocal, set_db_context
    from backend.service_worker import validate_database
    validate_database(SessionLocal, 'inbox')
    measurements = {}
    def measure(label, operation):
        started = time.perf_counter()
        result = operation()
        measurements.setdefault(label, []).append((time.perf_counter() - started) * 1000)
        return result
    with TestClient(app) as client:
        account = client.post('/v1/auth/register', json={'merchant_name': 'Synthetic bounded capacity probe',
            'email': uuid4().hex + '@example.test', 'password': uuid4().hex})
        assert account.status_code == 201
        merchant = account.json()['merchant_id']
        auth = {'Authorization': 'Bearer ' + account.json()['access_token']}
        def post(path, payload):
            response = client.post(path, headers={**auth, 'Idempotency-Key': uuid4().hex}, json=payload)
            if not 200 <= response.status_code < 300: raise RuntimeError('Synthetic API operation failed: ' + str(response.status_code))
            return response.json()
        def create():
            return measure('intent_creation', lambda: post('/v1/payment_intents', {'amount': 100000}))['id']
        def attempt(pid, method, scenario='success', capture_mode='automatic'):
            return post('/v1/payment_intents/' + pid + '/attempts',
                {'method_id': method, 'scenario': scenario, 'capture_mode': capture_mode})
        refundable = []
        for method in ('card', 'ewallet', 'qr', 'bank_transfer', 'virtual_account', 'bank_redirect'):
            for _ in range(args.iterations):
                pid = create()
                row = measure(method + '_start', lambda: attempt(pid, method))
                if row['status'] != 'succeeded':
                    action = 'approve' if method in {'ewallet', 'bank_redirect'} else 'recover'
                    row = measure(method + '_capture', lambda: post('/v1/payment_intents/' + pid + '/attempts/' + row['id'] + '/actions', {'action': action}))
                assert row['status'] == 'succeeded'
                if method not in {'bank_transfer', 'virtual_account'}: refundable.append(pid)
        summary = client.get('/v1/fees/summary', headers=auth).json()
        assert summary['total_platform_fees'] == 6 * args.iterations * 2000
        assert len(summary['allocations']) == 6 * args.iterations
        assert all(row['seller_amount'] == 98000 for row in summary['allocations'])
        for pid in refundable:
            assert measure('partial_refund', lambda: post('/v1/payment_intents/' + pid + '/refunds', {'amount': 25000}))['status'] == 'succeeded'
        pending = [(create(), None) for _ in range(4)]
        pending = [(pid, attempt(pid, 'card', 'authorization', 'manual')['id']) for pid, _ in pending]
        def capture(item):
            pid, identifier = item
            return measure('concurrent_capture', lambda: post('/v1/payment_intents/' + pid + '/attempts/' + identifier + '/actions', {'action': 'capture'}))
        started = time.perf_counter()
        with ThreadPoolExecutor(max_workers=4) as pool:
            assert all(row['status'] == 'succeeded' for row in pool.map(capture, pending))
        concurrent_seconds = time.perf_counter() - started
        from backend.payment_methods import EventIn, PaymentAttempt, payment_lock, receive
        from backend.inbox_worker import process_once
        for _ in range(args.iterations):
            pid = create()
            row = attempt(pid, 'qr', 'timeout')
            with SessionLocal() as db:
                payment = payment_lock(db, merchant, pid)
                stored = db.get(PaymentAttempt, row['id'])
                receive(db, payment, stored, EventIn(event_key=uuid4().hex, attempt_id=stored.id,
                    outcome='success', amount=100000, reference=stored.synthetic_reference), defer=True)
        started = time.perf_counter()
        for _ in range(args.iterations):
            assert measure('inbox_poll_and_capture', lambda: process_once(merchant=merchant))['outcome'] == 'processed'
        inbox_seconds = time.perf_counter() - started
        for _ in range(args.iterations):
            measure('merchant_report', lambda: client.get('/v1/fees/summary', headers=auth).raise_for_status())
            measure('search', lambda: client.get('/v1/search?q=Synthetic', headers=auth).raise_for_status())
        integrity = measure('integrity_snapshot', lambda: client.get('/v1/operations/integrity', headers=auth).json())
        assert integrity['anomalies'] == []
    with SessionLocal() as db:
        set_db_context(db, merchant_id=merchant)
        version = db.scalar(text('SHOW server_version'))
        plan = db.scalar(text("EXPLAIN (ANALYZE, FORMAT JSON) SELECT id FROM provider_event_inbox WHERE merchant_id=:merchant AND status='pending' ORDER BY created_at,id LIMIT 1"), {'merchant': merchant})
        indexes = [dict(row._mapping) for row in db.execute(text("SELECT tablename,indexname FROM pg_indexes WHERE schemaname='public' AND tablename IN ('payment_intents','provider_event_inbox','ledger_entries') ORDER BY tablename,indexname"))]
    def summary(values):
        ordered = sorted(values)
        return {'samples': len(values), 'p50_ms': round(statistics.median(values), 3),
                'p95_ms': round(ordered[max(0, math.ceil(len(ordered) * .95) - 1)], 3), 'max_ms': round(max(values), 3)}
    report = {'mode': 'synthetic', 'live_processing': False, 'timestamp': datetime.now(ZoneInfo('Asia/Manila')).isoformat(),
              'environment': {'os': platform.platform(), 'python': platform.python_version(), 'architecture': platform.machine(),
                              'logical_cpu_count': os.cpu_count(), 'postgresql': version, 'transport': 'in-process HTTP TestClient, local restricted PostgreSQL'},
              'workload': {'iterations_per_method': args.iterations, 'concurrent_capture_workers': 4, 'gross_centavos': 100000,
                           'refund_centavos': 25000, 'ledger_posting': 'included in authoritative capture; no isolated posting estimate'},
              'latencies': {key: summary(value) for key, value in measurements.items()},
              'observed_concurrent_captures_per_second': round(4 / concurrent_seconds, 3),
              'observed_inbox_captures_per_second': round(args.iterations / inbox_seconds, 3),
              'inbox_query_plan': plan, 'financial_indexes': indexes, 'integrity_anomalies': integrity['anomalies'],
              'limitations': ['Small warm local synthetic workload; not production capacity or availability',
                             'Billing renewal throughput, network HTTP latency, extended contention and recovery timing remain unmeasured']}
    directory = ROOT / '.artifacts'
    directory.mkdir(exist_ok=True)
    path = directory / 'capacity-probe.json'
    path.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'status': 'passed', 'report': str(path), 'latencies': report['latencies'], 'integrity_anomalies': []}))


if __name__ == '__main__':
    main()

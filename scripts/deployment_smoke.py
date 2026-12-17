"""Disposable CI staging smoke. Requires migrated local PostgreSQL and Docker.

Creates synthetic merchant data and private ignored env files. No public binding,
real provider calls, migration rollback, database reset or machine service install.
"""
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.error
import urllib.request

from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]


def main():
    if os.getenv('VELTRA_DEPLOYMENT_SMOKE_DISPOSABLE') != '1':
        raise ValueError('Explicit disposable deployment-smoke authorization is required')
    urls = [make_url(os.environ[name]) for name in
            ('DATABASE_URL', 'WORKER_DATABASE_URL', 'VELTRA_SMOKE_MIGRATION_URL')]
    if any(url.host not in {'127.0.0.1', 'localhost'} or not url.drivername.startswith('postgresql')
           or url.database in {None, 'postgres'} for url in urls):
        raise ValueError('Explicit local disposable PostgreSQL URLs are required')
    if len({(url.host, url.port or 5432, url.database) for url in urls}) != 1:
        raise ValueError('All smoke identities must target the same disposable database')
    if len({url.username for url in urls}) != 3:
        raise ValueError('Separate runtime, outbound and migration identities are required')
    from fastapi.testclient import TestClient
    from backend.app import app, SessionLocal
    from backend.service_worker import validate_database
    validate_database(SessionLocal, 'inbox')
    from uuid import uuid4
    directory = ROOT / '.artifacts' / ('deployment-' + uuid4().hex)
    directory.mkdir(parents=True, mode=0o700)
    with TestClient(app) as client:
        account = client.post('/v1/auth/register', json={'merchant_name': 'Synthetic deployment smoke',
            'email': 'deployment-' + uuid4().hex + '@example.test', 'password': uuid4().hex})
        assert account.status_code == 201
        merchant = account.json()['merchant_id']
    def container_url(value):
        url = make_url(value)
        if url.host not in {'localhost', '127.0.0.1'} or url.database in {None, 'postgres'}:
            raise ValueError('Only explicit local disposable database configuration is accepted')
        return url.set(host='host.docker.internal').render_as_string(hide_password=False)
    variables = {}
    specifications = {
        'RUNTIME': {'DATABASE_URL': container_url(os.environ['DATABASE_URL']), 'VELTRA_SERVICE_MERCHANT_IDS': merchant},
        'OUTBOUND': {'DATABASE_URL': container_url(os.environ['WORKER_DATABASE_URL']),
                     'WORKER_DATABASE_URL': container_url(os.environ['WORKER_DATABASE_URL'])},
        'MIGRATION': {'DATABASE_URL': container_url(os.environ['VELTRA_SMOKE_MIGRATION_URL'])},
    }
    for kind, values in specifications.items():
        path = directory / (kind.lower() + '.env')
        # Compose double quoted JSON strings preserve URL $, quotes and backslashes.
        path.write_text(''.join(k + '=' + json.dumps(v.replace('$', '$$')) + '\n' for k, v in values.items()))
        path.chmod(0o600)
        variables['VELTRA_' + kind + '_ENV_FILE'] = str(path)
    env = {**os.environ, **variables, 'VELTRA_STAGING_PORT': '18089'}
    command = ['docker', 'compose', '-p', 'veltra-smoke-' + uuid4().hex[:12], '-f', str(ROOT / 'compose.staging.yml')]
    def run(*args):
        return subprocess.run([*command, *args], cwd=ROOT, env=env, check=True)
    def ready():
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            try:
                with urllib.request.urlopen('http://127.0.0.1:18089/health/ready', timeout=3) as response:
                    result = json.load(response)
                    assert result['sandbox_processing_available'] and not result['live_processing']
                    return
            except (OSError, urllib.error.HTTPError):
                time.sleep(1)
        raise RuntimeError('Staging did not become ready')
    try:
        run('up', '--build', '-d')
        ready()
        before = subprocess.check_output([*command, 'exec', '-T', 'inbox', 'python', '-c',
            "import json;print(json.load(open('/state/inbox.json'))['instance'])"], env=env, text=True).strip()
        subprocess.run([*command, 'exec', '-T', 'inbox', 'python', '-c',
            "import json,os;os.kill(json.load(open('/state/inbox.json'))['pid'],9)"], env=env, check=False)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            result = subprocess.run([*command, 'exec', '-T', 'inbox', 'python', '-c',
                "import json;print(json.load(open('/state/inbox.json'))['instance'])"],
                env=env, text=True, capture_output=True)
            if result.returncode == 0 and result.stdout.strip() != before:
                break
            time.sleep(1)
        else:
            raise RuntimeError('Container did not restart its crashed worker')
        ready()
        print('Deployment smoke passed: private API readiness, worker crash/restart and current heartbeats; live disabled.')
    finally:
        run('down', '--volumes')
        for path in directory.glob('*.env'):
            path.unlink()


if __name__ == '__main__':
    main()

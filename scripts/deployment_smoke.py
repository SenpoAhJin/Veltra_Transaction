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
import io
import tarfile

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
        auth={'Authorization':'Bearer '+account.json()['access_token']}
    def pending_payment():
        # Trusted disposable harness creates actual durable pending evidence.
        from backend.payment_methods import PaymentAttempt, EventIn, receive, payment_lock
        with TestClient(app) as client:
            payment=client.post('/v1/payment_intents',headers={**auth,'Idempotency-Key':uuid4().hex},json={'amount':100000}).json()
            attempt=client.post('/v1/payment_intents/'+payment['id']+'/attempts',headers={**auth,'Idempotency-Key':uuid4().hex},json={'method_id':'qr','scenario':'timeout'}).json()
        with SessionLocal() as db:
            row=payment_lock(db,merchant,payment['id']);saved=db.get(PaymentAttempt,attempt['id'])
            receive(db,row,saved,EventIn(event_key='smoke-'+uuid4().hex,attempt_id=saved.id,
                outcome='success',amount=100000,reference=saved.synthetic_reference),defer=True)
        return payment['id']
    def verify_payments(identifiers):
        deadline=time.monotonic()+30
        while time.monotonic()<deadline:
            with TestClient(app) as client:
                payments=[client.get('/v1/payment_intents/'+identifier,headers=auth).json() for identifier in identifiers]
                if all(p['status']=='succeeded' for p in payments):
                    audit=client.get('/v1/operations/integrity',headers=auth)
                    assert audit.status_code==200 and not audit.json()['anomalies']
                    return
            time.sleep(.2)
        raise RuntimeError('Pending capture was not recovered')
    payment_ids=[pending_payment()]
    def container_url(value):
        url = make_url(value)
        if url.host not in {'localhost', '127.0.0.1'} or url.database in {None, 'postgres'}:
            raise ValueError('Only explicit local disposable database configuration is accepted')
        return url.set(host='host.docker.internal').render_as_string(hide_password=False)
    # Provision only a new disposable login, leaving deployed identities untouched.
    from sqlalchemy import create_engine, text
    admin=create_engine(os.environ['VELTRA_SMOKE_MIGRATION_URL'])
    login='smoke_inbox_'+uuid4().hex
    password=uuid4().hex+uuid4().hex
    with admin.begin() as db:
        db.execute(text('CREATE ROLE '+login+" LOGIN PASSWORD '"+password+"' NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION"))
        db.execute(text('GRANT veltra_inbox TO '+login))
        db.execute(text('INSERT INTO inbox_worker_assignments(login_name,merchant_id) VALUES (:login,:merchant)'),{'login':login,'merchant':merchant})
    inbox_url=urls[2].set(username=login,password=password).render_as_string(hide_password=False)
    admin.dispose()
    variables = {}
    specifications = {
        'RUNTIME': {'DATABASE_URL': container_url(os.environ['DATABASE_URL']), 'VELTRA_SERVICE_MERCHANT_IDS': merchant},
        'INBOX': {'DATABASE_URL':container_url(inbox_url),'INBOX_DATABASE_URL':container_url(inbox_url),'VELTRA_SERVICE_MERCHANT_IDS':merchant},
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
    revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    env = {**os.environ, **variables, 'VELTRA_STAGING_PORT': '18089','VELTRA_BUILD_REVISION':revision}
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
        verify_payments(payment_ids)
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
        verify_payments(payment_ids)
        rollback={'status':'blocked','reason':'Previous source image is not migration compatible'}
        previous=subprocess.check_output(['git','rev-parse','HEAD^'],cwd=ROOT,text=True).strip()
        prior_folder=directory/'previous-source';prior_folder.mkdir()
        archive=subprocess.check_output(['git','archive',previous],cwd=ROOT)
        with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
            bundle.extractall(prior_folder,filter='data')
        from alembic.config import Config
        from alembic.script import ScriptDirectory
        def migration_head(folder):
            config=Config(str(folder/'alembic.ini'));config.set_main_option('script_location',str(folder/'migrations'))
            return ScriptDirectory.from_config(config).get_current_head()
        if migration_head(prior_folder)==migration_head(ROOT):
            tag='rollback-'+uuid4().hex[:12]
            subprocess.run(['docker','build','--build-arg','VELTRA_BUILD_REVISION='+previous,'-t','veltra-sandbox:'+tag,str(prior_folder)],cwd=ROOT,env=env,check=True)
            # Stop only this disposable inbox; preserve queued evidence and schema.
            run('stop','inbox')
            payment_ids.append(pending_payment())
            candidate_env=env
            env={**candidate_env,'VELTRA_IMAGE_TAG':tag}
            run('up','-d','--no-build');ready();verify_payments(payment_ids)
            with urllib.request.urlopen('http://127.0.0.1:18089/health/runtime',timeout=3) as response:prior_runtime=json.load(response)
            assert prior_runtime['revision']==previous
            rollback={'status':'passed','revision':previous,'migration':migration_head(prior_folder),
                      'checks':['pending evidence survived','single captures and financial integrity','prior image readiness']}
            env=candidate_env
            run('up','-d','--no-build');ready();verify_payments(payment_ids)
        with urllib.request.urlopen('http://127.0.0.1:18089/health/runtime',timeout=3) as response:
            runtime=json.load(response)
        assert runtime['revision']==revision and not runtime['live_processing']
        (directory/'deployment-report.json').write_text(json.dumps({'status':'passed','revision':revision,
            'runtime':runtime,'dedicated_inbox':True,'rollback':rollback,'checks':['private readiness','worker crash and restart','baked image revision','pending capture recovery and integrity'],
            'limitations':['Rollback is attempted only for identical migration heads; no migration downgrade or off-site acceptance.']},indent=2))
        print((directory/'deployment-report.json').read_text())
        print('Deployment smoke passed: private API readiness, worker crash/restart and current heartbeats; live disabled.')
    finally:
        run('down', '--volumes')
        for path in directory.glob('*.env'):
            path.unlink()


if __name__ == '__main__':
    main()

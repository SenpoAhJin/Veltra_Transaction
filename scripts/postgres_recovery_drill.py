"""Backup/restore only newly created disposable databases on loopback PostgreSQL.

Set VELTRA_DRILL_ADMIN_URL to a local administrative PostgreSQL URL. This script
never restores over an existing database and never drops databases automatically.
Synthetic databases and a local report remain available for inspection.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from uuid import uuid4

from cryptography.fernet import Fernet
import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

ROOT=Path(__file__).resolve().parents[1]

SEED='''
from fastapi.testclient import TestClient
from backend.app import app
with TestClient(app) as c:
    account=c.post('/v1/auth/register',json={'merchant_name':'Synthetic recovery drill','email':'recovery@example.test','password':'synthetic-recovery-password'}).json()
    headers={'Authorization':'Bearer '+account['access_token']}
    p=c.post('/v1/payment_intents',headers={**headers,'Idempotency-Key':'recovery-payment'},json={'amount':10001}).json()
    assert c.post('/v1/payment_intents/'+p['id']+'/confirm',headers=headers,json={'payment_token':'tok_success'}).status_code==200
    seller=c.post('/v1/connect/accounts',headers=headers,json={'reference':'syn_seller_recovery'}).json()
    assert c.post('/v1/connect/accounts/'+seller['id']+'/onboarding',headers=headers,json={'state':'verified','reason':'Synthetic recovery verification'}).status_code==200
    assert c.post('/v1/connect/allocations',headers={**headers,'Idempotency-Key':'recovery-allocation'},json={'account_id':seller['id'],'payment_intent_id':p['id'],'platform_fee':1000}).status_code==201
    assert c.post('/v1/payment_intents/'+p['id']+'/refunds',headers={**headers,'Idempotency-Key':'recovery-refund'},json={'amount':2500}).status_code==201
    from backend.app import SessionLocal, set_db_context, utcnow
    from backend.payment_methods import PaymentAttempt, EventIn, receive, payment_lock, ProviderEventInbox
    from backend.inbox_worker import process_once, claim
    from datetime import timedelta
    merchant=account['merchant_id']
    for n in range(2):
        queued=c.post('/v1/payment_intents',headers={**headers,'Idempotency-Key':'queue-'+str(n)},json={'amount':100000}).json()
        attempt=c.post('/v1/payment_intents/'+queued['id']+'/attempts',headers={**headers,'Idempotency-Key':'attempt-'+str(n)},json={'method_id':'qr','scenario':'timeout'}).json()
        with SessionLocal() as db:
            payment=payment_lock(db,merchant,queued['id'])
            row=db.get(PaymentAttempt,attempt['id'])
            receive(db,payment,row,EventIn(event_key='drill-'+str(n),attempt_id=row.id,outcome='success',amount=100000,reference=row.synthetic_reference),defer=True)
        if n==0:
            assert process_once(merchant=merchant)['outcome']=='processed'
            assert c.post('/v1/payment_intents/'+queued['id']+'/refunds',headers={**headers,'Idempotency-Key':'worker-refund'},json={'amount':25000}).status_code==201
        else:
            item=claim(SessionLocal,merchant)
            with SessionLocal() as db:
                set_db_context(db,merchant_id=merchant)
                db.get(ProviderEventInbox,item[0]).lease_until=utcnow()-timedelta(seconds=1)
                db.commit()
    assert c.post('/v1/security/mfa/setup',headers=headers,json={'password':'synthetic-recovery-password'}).status_code==200

'''


RECOVER = r"""
from sqlalchemy import create_engine, event, select, text
from sqlalchemy.orm import sessionmaker
from backend.app import DATABASE_URL, set_db_context
from backend.inbox_worker import process_once
from backend.payment_methods import ProviderEventInbox
from backend.financial_integrity import audit
engine=create_engine(DATABASE_URL)
@event.listens_for(engine,'connect')
def restrict(connection, record):
    cursor=connection.cursor();cursor.execute('SET ROLE veltra_runtime');cursor.close()
factory=sessionmaker(bind=engine,expire_on_commit=False)
import os
merchant=os.environ['VELTRA_DRILL_MERCHANT']
with factory() as db:
    assert db.execute(text('SELECT rolsuper,rolbypassrls FROM pg_roles WHERE rolname=current_user')).one()==(False,False)
    assert db.scalar(select(ProviderEventInbox)) is None
assert process_once(factory,merchant=merchant)['outcome']=='processed'
assert process_once(factory,merchant=merchant)['outcome']=='idle'
with factory() as db:
    result=audit(db,merchant)
    assert not result['anomalies'],result
    assert result['payment_count']==3
    from backend.security_api import MfaCredential, encryption
    from cryptography.fernet import Fernet, InvalidToken
    encrypted=db.scalar(select(MfaCredential.encrypted_secret))
    assert encrypted and len(encryption().decrypt(encrypted.encode()))==32
    try: Fernet(Fernet.generate_key()).decrypt(encrypted.encode())
    except InvalidToken: pass
    else: raise AssertionError('Incorrect encryption key unexpectedly decrypted restored MFA')
print('restricted worker recovery and financial audit passed')
"""


def executable(name):
    found=shutil.which(name)
    if not found:raise RuntimeError('Required PostgreSQL executable missing: '+name)
    return found


def snapshot(connection):
    with connection.cursor() as cur:
        cur.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")
        tables=[row[0] for row in cur.fetchall()]
        result={}
        for table in tables:
            cur.execute(sql.SQL('SELECT row_to_json(t)::text FROM {} t ORDER BY row_to_json(t)::text').format(sql.Identifier(table)))
            rows=[json.loads(row[0]) for row in cur.fetchall()]
            result[table]={'count':len(rows),'sha256':hashlib.sha256(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()).hexdigest()}
        cur.execute("SELECT transaction_id FROM ledger_entries GROUP BY transaction_id HAVING sum(CASE WHEN side='debit' THEN amount ELSE -amount END) <> 0")
        if cur.fetchall():raise RuntimeError('Restored ledger is unbalanced')
        cur.execute('SELECT p.id FROM payment_intents p JOIN refunds r ON r.payment_intent_id=p.id GROUP BY p.id,p.amount HAVING sum(r.amount)>p.amount')
        if cur.fetchall():raise RuntimeError('Refund ceiling violated')
        cur.execute('SELECT id FROM connect_allocations WHERE seller_amount+platform_fee<>amount')
        if cur.fetchall():raise RuntimeError('Connect allocation is unbalanced')
        cur.execute("SELECT tablename,rowsecurity FROM pg_tables WHERE schemaname='public' AND tablename IN ('payment_intents','ledger_entries','connected_accounts','connect_allocations')")
        if not all(row[1] for row in cur.fetchall()):raise RuntimeError('Restored RLS is disabled')
        return result


def main():
    started_at=time.perf_counter()
    raw=os.environ.get('VELTRA_DRILL_ADMIN_URL','')
    if not raw:raise RuntimeError('Set VELTRA_DRILL_ADMIN_URL for a disposable local PostgreSQL cluster')
    url=make_url(raw)
    if url.get_backend_name()!='postgresql' or url.host not in {'127.0.0.1','localhost','::1'}:
        raise RuntimeError('Recovery drills require loopback PostgreSQL')
    run_id=uuid4().hex
    source='veltra_drill_source_'+run_id;target='veltra_drill_restore_'+run_id
    folder=ROOT/'.artifacts'/'recovery'/run_id;folder.mkdir(parents=True)
    dump=folder/'synthetic.dump'
    base_env={**os.environ,'PGHOST':url.host,'PGPORT':str(url.port or 5432),'PGUSER':url.username or '',
              'PGPASSWORD':url.password or '', 'PGDATABASE':source}
    kwargs={'host':url.host,'port':url.port or 5432,'user':url.username,'password':url.password,'dbname':url.database or 'postgres'}
    with psycopg.connect(**kwargs,autocommit=True) as admin:
        # CREATE fails if a target somehow already exists; no DROP or --clean path.
        for database in (source,target):admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(database)))
    database_url=url.set(drivername='postgresql+psycopg',database=source).render_as_string(hide_password=False)
    seed_env={**base_env,'DATABASE_URL':database_url,'VELTRA_ENV':'sandbox','VELTRA_MFA_ENCRYPTION_KEY':Fernet.generate_key().decode()}
    subprocess.run([sys.executable,'-m','alembic','upgrade','head'],cwd=ROOT,env=seed_env,check=True,capture_output=True)
    subprocess.run([sys.executable,'-c',SEED],cwd=ROOT,env=seed_env,check=True,capture_output=True)
    with psycopg.connect(**{**kwargs,'dbname':source}) as conn:
        before=snapshot(conn)
        schema_revision=conn.execute('SELECT version_num FROM alembic_version').fetchone()[0]
    subprocess.run([executable('pg_dump'),'--format=custom','--file',str(dump),'--no-owner','--no-privileges'],env=base_env,check=True,capture_output=True)
    from veltra.backup_artifacts import LocalArtifactStore, seal, restore
    from veltra.key_custody import KeyReference, KeyRing, LocalKeyStore
    backup_key=KeyReference('synthetic-drill-backup',run_id)
    mfa_key=KeyReference('synthetic-drill-mfa',run_id)
    keys=LocalKeyStore(folder/'primary-keys')
    recovery_directory=folder/'recovery-keys'
    recovery_keys=LocalKeyStore(recovery_directory)
    for reference,value in ((backup_key,Fernet.generate_key()),(mfa_key,seed_env['VELTRA_MFA_ENCRYPTION_KEY'].encode())):
        keys.put_new(reference,value);recovery_keys.put_new(reference,value)
    # Reopen durable recovery versions instead of copying an in-memory dictionary.
    recovered_keys=LocalKeyStore(recovery_directory)
    storage=LocalArtifactStore(folder/'encrypted')
    manifest=seal(dump.read_bytes(),schema_revision,KeyRing(keys,backup_key),storage,dependencies=(mfa_key,))
    dump.unlink()  # Only this newly generated disposable drill dump is removed.
    restore_started=time.perf_counter()
    # Authorization is explicit and restricted to this exact newly created drill artifact.
    recovered=restore(manifest['artifact_id'],schema_revision,recovered_keys,storage,
                      lambda identifier:identifier==manifest['artifact_id'])
    temporary_dump=folder/'verified-restore.dump'
    try:
        with temporary_dump.open('xb') as stream:stream.write(recovered)
        temporary_dump.chmod(0o600)
        subprocess.run([executable('pg_restore'),'--exit-on-error','--no-owner','--no-privileges','--dbname',target,str(temporary_dump)],env={**base_env,'PGDATABASE':target},check=True,capture_output=True)
    finally:temporary_dump.unlink(missing_ok=True)
    restore_seconds=time.perf_counter()-restore_started
    with psycopg.connect(**{**kwargs,'dbname':target}) as conn:after=snapshot(conn)
    if before!=after:raise RuntimeError('Backup/restore table digests differ')
    with psycopg.connect(**{**kwargs,'dbname':target}) as conn:
        merchant=conn.execute("SELECT merchant_id FROM users WHERE email='recovery@example.test'").fetchone()[0]
        revision=conn.execute('SELECT version_num FROM alembic_version').fetchone()[0]
        if revision!=schema_revision:raise RuntimeError('Unexpected restored migration head')
    subprocess.run([executable('psql'),'-v','ON_ERROR_STOP=1','-f',str(ROOT/'scripts/postgres_roles.sql')],
                   env={**base_env,'PGDATABASE':target},check=True,capture_output=True)
    recovery_env={**seed_env,'DATABASE_URL':url.set(drivername='postgresql+psycopg',database=target).render_as_string(hide_password=False),
                  'VELTRA_DRILL_MERCHANT':merchant,'VELTRA_MFA_ENCRYPTION_KEY':recovered_keys.read(mfa_key).decode()}
    subprocess.run([sys.executable,'-c',RECOVER],cwd=ROOT,env=recovery_env,check=True,capture_output=True)

    report={'status':'passed','source_database':source,'restored_database':target,'tables':after,
            'encrypted_artifact_manifest':manifest,'observed_restore_seconds':restore_seconds,
            'observed_total_drill_seconds':time.perf_counter()-started_at,
            'checks':['authenticated encrypted backup manifest and checksums','explicit artifact restore authorization','versioned backup and MFA key dependencies','exact table counts and digests','ledger balance','refund ceilings','balanced Connect splits','restored RLS','attempt and inbox history digests','restricted-role expired lease recovery','post-recovery financial audit','current migration head','restored MFA decrypts with drill key and rejects a different key'],
            'limitations':['Local synthetic PostgreSQL only','Local recovery key files are retained separately from encrypted artifacts; same-host copies are not independent custody','No production RPO/RTO or off-site durability claim','Production grants and encrypted MFA key custody require separate provisioning']}
    (folder/'report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({'status':'passed','report':str(folder/'report.json'),'tables_verified':len(after)}))


if __name__=='__main__':main()

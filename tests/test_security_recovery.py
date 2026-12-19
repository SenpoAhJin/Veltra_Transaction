"""Real local synthetic delivery, durable custody and account recovery behavior."""
import json
import time
from datetime import timedelta
from urllib.parse import parse_qs

import pytest
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select
from backend.app import app, get_db, utcnow
from backend.account_recovery import AccountChallenge
from backend.security_api import totp
from veltra.key_custody import LocalKeyStore, KeyReference, VersionedCipher

pytestmark = [pytest.mark.security, pytest.mark.integration]
PASSWORD = 'prototype-password-123'
NEW = 'new-synthetic-password-123'


def message(directory, purpose):
    rows=[json.loads(p.read_text()) for p in sorted(directory.glob('*.json'),key=lambda p:p.stat().st_mtime_ns)]
    return [parse_qs(r['path'].split('#')[1])[purpose][0] for r in rows if r['purpose']==purpose][-1]


def test_password_reset_delivery_mfa_replay_and_session_revocation(client, auth, tmp_path, monkeypatch):
    monkeypatch.setenv('VELTRA_FAKE_MAIL_DIR', str(tmp_path))
    monkeypatch.setenv('VELTRA_MFA_ENCRYPTION_KEY', Fernet.generate_key().decode())
    setup=client.post('/v1/security/mfa/setup',headers=auth,json={'password':PASSWORD}).json()
    assert client.post('/v1/security/mfa/enable',headers=auth,json={'password':PASSWORD,'code':totp(setup['new_secret'],int(time.time())//30)}).status_code==200
    known=client.post('/v1/auth/password-recovery',json={'email':'owner@example.test'})
    unknown=client.post('/v1/auth/password-recovery',json={'email':'absent@example.test'})
    assert known.status_code==unknown.status_code==202 and known.json()==unknown.json()
    token=message(tmp_path,'password_reset')
    db=next(app.dependency_overrides[get_db]())
    try:
        row=db.scalar(select(AccountChallenge));assert row.token_hash!=token and token not in repr(vars(row))
    finally: db.close()
    body={'token':token,'password':NEW}
    assert client.post('/v1/auth/password-reset',json=body).status_code==401
    result=client.post('/v1/auth/password-reset',json={**body,'code':setup['new_recovery_codes'][0]})
    assert result.status_code==200,result.text
    assert client.get('/v1/me',headers=auth).status_code==401
    assert client.post('/v1/auth/password-reset',json=body).status_code==400
    assert client.post('/v1/auth/login',json={'email':'owner@example.test','password':PASSWORD}).status_code==401
    assert client.post('/v1/auth/login',json={'email':'owner@example.test','password':NEW}).status_code==401
    assert client.post('/v1/auth/login',json={'email':'owner@example.test','password':NEW,'code':setup['new_recovery_codes'][1]}).status_code==200


def test_verification_purpose_expiry_and_no_kyc(client,auth,tmp_path,monkeypatch):
    monkeypatch.setenv('VELTRA_FAKE_MAIL_DIR',str(tmp_path))
    assert not client.get('/v1/auth/email-verification',headers=auth).json()['email_verified']
    assert client.post('/v1/auth/email-verification',headers=auth,json={}).status_code==202
    token=message(tmp_path,'verify_email')
    assert client.post('/v1/auth/password-reset',json={'token':token,'password':NEW}).status_code==400
    assert client.post('/v1/auth/verify-email',json={'token':token}).json()=={'status':'email_verified','kyc':False}
    assert client.post('/v1/auth/verify-email',json={'token':token}).status_code==400
    assert client.get('/v1/auth/email-verification',headers=auth).json()['email_verified']
    assert client.post('/v1/auth/password-recovery',json={'email':'owner@example.test'}).status_code==202
    reset=message(tmp_path,'password_reset')
    generator=app.dependency_overrides[get_db]();db=next(generator)
    try:
        row=db.scalar(select(AccountChallenge).where(AccountChallenge.purpose=='password_reset'))
        row.expires_at=utcnow()-timedelta(seconds=1);db.commit()
    finally: generator.close()
    assert client.post('/v1/auth/password-reset',json={'token':reset,'password':NEW}).status_code==400


def test_missing_delivery_and_rate_limit_are_explicit(client,auth,tmp_path,monkeypatch):
    monkeypatch.delenv('VELTRA_FAKE_MAIL_DIR',raising=False)
    assert client.post('/v1/auth/password-recovery',json={'email':'owner@example.test'}).status_code==503
    monkeypatch.setenv('VELTRA_FAKE_MAIL_DIR',str(tmp_path))
    for _ in range(3): assert client.post('/v1/auth/password-recovery',json={'email':'absent@example.test'}).status_code==202
    assert client.post('/v1/auth/password-recovery',json={'email':'absent@example.test'}).status_code==429


def test_persisted_rotation_restarts_retains_legacy_and_cas(tmp_path):
    primary=LocalKeyStore(tmp_path/'primary');recovery=LocalKeyStore(tmp_path/'recovery')
    old,new=KeyReference('mfa','1'),KeyReference('mfa','2')
    for ref in (old,new):
        key=Fernet.generate_key();primary.put_new(ref,key);recovery.put_new(ref,key)
    primary.activate(old,recovery,(),expected=None,approved=True)
    cipher=VersionedCipher(primary);legacy=Fernet(primary.read(old)).encrypt(b'legacy')
    probe=cipher.encrypt(b'mfa-secret')
    with pytest.raises(PermissionError):primary.activate(new,recovery,(probe,),expected=old)
    primary.activate(new,recovery,(probe,legacy),expected=old,approved=True)
    restarted=VersionedCipher(LocalKeyStore(tmp_path/'primary'))
    assert restarted.encrypt(b'new').startswith(b'vlt1:mfa:2:')
    assert restarted.decrypt(probe)==b'mfa-secret' and restarted.decrypt(legacy)==b'legacy'
    with pytest.raises(ValueError):primary.activate(old,recovery,(probe,),expected=old,approved=True)
    with pytest.raises(FileExistsError):primary.put_new(old,Fernet.generate_key())
    with pytest.raises(InvalidToken):restarted.decrypt(probe.replace(b'mfa:1:',b'mfa:9:'))
    assert primary.ring().active==new


def test_mfa_remains_usable_after_persistent_rotation(client,auth,tmp_path,monkeypatch):
    from backend.security_api import encryption
    primary=LocalKeyStore(tmp_path/'primary');recovery=LocalKeyStore(tmp_path/'recovery')
    old,new=KeyReference('mfa','1'),KeyReference('mfa','2')
    for ref in (old,new):
        key=Fernet.generate_key();primary.put_new(ref,key);recovery.put_new(ref,key)
    primary.activate(old,recovery,(),expected=None,approved=True)
    monkeypatch.setenv('VELTRA_MFA_KEY_STORE',str(primary.directory))
    setup=client.post('/v1/security/mfa/setup',headers=auth,json={'password':PASSWORD}).json()
    code=totp(setup['new_secret'],int(time.time())//30)
    assert client.post('/v1/security/mfa/enable',headers=auth,json={'password':PASSWORD,'code':code}).status_code==200
    from backend.security_api import MfaCredential
    generator=app.dependency_overrides[get_db]();db=next(generator)
    try: probe=db.scalar(select(MfaCredential.encrypted_secret)).encode()
    finally:generator.close()
    primary.activate(new,recovery,(probe,),expected=old,approved=True)
    assert encryption().decrypt(probe).decode()==setup['new_secret']
    assert client.post('/v1/auth/login',json={'email':'owner@example.test','password':PASSWORD,'code':setup['new_recovery_codes'][0]}).status_code==200
    assert client.post('/v1/auth/login',json={'email':'owner@example.test','password':PASSWORD,'code':totp(setup['new_secret'],int(time.time())//30+1)}).status_code==200


def test_alert_sink_and_authorized_security_counts(client,auth,tmp_path):
    from veltra.alerting import LocalAlertSink,alert
    sink=LocalAlertSink(tmp_path)
    alert(sink,'key_rotation_failed',1)
    event=json.loads((tmp_path/'alerts.jsonl').read_text())
    assert set(event)=={'code','count','time'}
    with pytest.raises(ValueError):alert(sink,'password-secret',1)
    with pytest.raises(ValueError):sink.emit({'code':'key_rotation_failed','count':'untrusted value','time':'invalid'})
    assert client.get('/v1/operations/security').status_code==401
    result=client.get('/v1/operations/security',headers=auth)
    assert result.status_code==200,result.text
    assert 'access_token' not in result.text and 'password_hash' not in result.text


def test_browser_has_no_ambient_cookie_authority(client,auth):
    # Deliberately retain the coordinated bearer contract. A hostile origin's
    # ambient cookies cannot authorize reads or mutations, and no CORS grant
    # permits that origin to attach/read a bearer request through the browser.
    token=auth['Authorization'].split(' ')[1]
    headers={'Origin':'https://untrusted.example','Cookie':'veltra_token='+token}
    assert client.get('/v1/me',headers=headers).status_code==401
    assert client.post('/v1/auth/logout',headers=headers).status_code in (401,422)
    preflight=client.options('/v1/customers',headers={'Origin':'https://untrusted.example',
        'Access-Control-Request-Method':'POST','Access-Control-Request-Headers':'authorization,content-type'})
    assert 'access-control-allow-origin' not in preflight.headers
    assert client.get('/v1/security',headers=auth).headers['cache-control']=='no-store'


def test_concurrent_custody_activation_has_one_winner(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    primary=LocalKeyStore(tmp_path/'primary');recovery=LocalKeyStore(tmp_path/'recovery')
    refs=[KeyReference('mfa',str(n)) for n in (1,2,3)]
    for ref in refs:
        key=Fernet.generate_key();primary.put_new(ref,key);recovery.put_new(ref,key)
    primary.activate(refs[0],recovery,(),expected=None,approved=True)
    probe=VersionedCipher(primary).encrypt(b'persisted-mfa')
    def activate(ref):
        try:primary.activate(ref,recovery,(probe,),expected=refs[0],approved=True);return True
        except ValueError:return False
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(activate,refs[1:]))
    assert sorted(results)==[False,True]
    assert LocalKeyStore(primary.directory).ring().active in refs[1:]
    assert VersionedCipher(primary).decrypt(probe)==b'persisted-mfa'

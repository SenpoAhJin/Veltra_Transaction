"""Real delayed signed confirmation, background worker and automatic checkout refresh."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from uuid import uuid4

import httpx
import pytest
from playwright.sync_api import expect
from test_mobile import browser_app
from test_payment_methods_browser import SIZES

pytestmark = [pytest.mark.postgres, pytest.mark.e2e, pytest.mark.mobile, pytest.mark.financial]


@pytest.fixture(scope='module')
def deferred_browser(browser_app, tmp_path_factory):
    database = os.getenv('VELTRA_RLS_TEST_URL')
    if not database: pytest.skip('Requires migrated disposable restricted PostgreSQL')
    browser, _, _ = browser_app
    work = tmp_path_factory.mktemp('inbox-browser')
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
    url = f'http://127.0.0.1:{port}'
    env = {**os.environ, 'DATABASE_URL': database, 'VELTRA_ENV': 'sandbox',
        'VELTRA_INBOX_DEFER_PROCESSING': '1', 'VELTRA_SIMULATOR_EVENT_SECRET':'synthetic-browser-inbox-secret'}
    with (work / 'api.log').open('w') as log:
        server = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'backend.app:app', '--host','127.0.0.1','--port',str(port)],
            env=env, stdout=log, stderr=log, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        try:
            with httpx.Client(trust_env=False) as client:
                deadline = time.monotonic() + 15
                while time.monotonic() < deadline:
                    try:
                        if client.get(url+'/health').status_code == 200: break
                    except httpx.HTTPError: pass
                    assert server.poll() is None
                    time.sleep(.1)
                else: pytest.fail('Deferred API readiness timeout')
            yield browser, url, env
        finally: server.terminate(); server.wait(timeout=10)


@pytest.mark.parametrize('width,height', SIZES)
@pytest.mark.parametrize('outcome',['success','failed'])
def test_pending_confirmation_refreshes_without_manual_replay(deferred_browser, width, height, outcome):
    browser, url, env = deferred_browser
    context = browser.new_context(viewport={'width':width,'height':height}, is_mobile=width<768,has_touch=width<768)
    page = context.new_page(); errors=[];page.on('pageerror', lambda error: errors.append(str(error)))
    child = None
    try:
        account = context.request.post(url+'/v1/auth/register',data={'merchant_name':'Automatic Confirmation Store',
            'email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
        auth = {'Authorization':'Bearer '+account['access_token']}
        link = context.request.post(url+'/v1/payment_links',headers=auth,data={'amount':100000}).json()
        page.goto(url+link['url'])
        expect(page.locator('#checkout-method option')).to_have_count(6)
        page.locator('#checkout-method').select_option('qr')
        page.get_by_role('button',name='Confirm Simulated Payment').click()
        expect(page.locator('#checkout-result')).to_contain_text('Still Processing')
        detail = context.request.get(url+'/v1/payment_links/'+link['id'],headers=auth).json()
        # The public state deliberately omits internal attempt identifiers.
        payment_id = detail['payment_intent_id']
        attempt = context.request.get(url+'/v1/payment_intents/'+payment_id+'/attempts',headers=auth).json()[0]
        raw=json.dumps({'provider':'veltra_simulator','event_key':uuid4().hex,'attempt_id':attempt['id'],
            'outcome':outcome,'amount':100000,'currency':'PHP','reference':attempt['synthetic_reference']})
        timestamp=str(int(time.time()))
        signature=hmac.new(b'synthetic-browser-inbox-secret',timestamp.encode()+b'.'+raw.encode(),hashlib.sha256).hexdigest()
        receipt=context.request.post(url+'/v1/simulator/events',headers={**auth,'Content-Type':'application/json',
            'X-Veltra-Timestamp':timestamp,'X-Veltra-Signature':signature},data=raw)
        assert receipt.status==202 and receipt.json()['status']=='pending',receipt.text()
        child=subprocess.Popen([sys.executable,'-m','backend.inbox_worker','run',account['merchant_id'],'--poll-seconds','.1'],
            env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        expect(page.locator('#checkout-result')).to_contain_text('Payment Successful' if outcome=='success' else 'Could Not Be Completed',timeout=15000)
        if outcome=='success':
            page.get_by_text('View Receipt',exact=True).click()
            expect(page.locator('#receipt')).to_contain_text('1,000.00')
        else:
            expect(page.get_by_role('button',name='Try Another Test Method')).to_be_visible()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert not errors
        report=context.request.get(url+'/v1/fees/summary',headers=auth).json()
        assert report['total_platform_fees']==(2000 if outcome=='success' else 0)
        folder=Path('.artifacts/inbox-browser');folder.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=str(folder/f'{outcome}-{width}.png'),full_page=True)
    finally:
        if child: child.terminate();child.wait(timeout=10)
        context.close()

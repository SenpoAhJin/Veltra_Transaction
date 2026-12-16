"""Real Chromium customer-to-merchant flow through restricted PostgreSQL API login."""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4
import httpx
import pytest
from cryptography.fernet import Fernet
from playwright.sync_api import expect
from test_mobile import browser_app
from test_platform_fees_browser import merchant_access,prepare

pytestmark=[pytest.mark.postgres,pytest.mark.e2e,pytest.mark.mobile,pytest.mark.financial]

@pytest.fixture(scope='module')
def postgres_browser_app(browser_app,tmp_path_factory):
    database=os.getenv('VELTRA_RLS_TEST_URL')
    if not database:pytest.skip('Set VELTRA_RLS_TEST_URL to an isolated migrated restricted PostgreSQL database')
    browser,_,_=browser_app;work=tmp_path_factory.mktemp('payment-demo-postgres-browser')
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    url=f'http://127.0.0.1:{port}'
    env={**os.environ,'DATABASE_URL':database,'VELTRA_ENV':'sandbox','VELTRA_MFA_ENCRYPTION_KEY':Fernet.generate_key().decode()}
    with (work/'server.log').open('w') as log:
        process=subprocess.Popen([sys.executable,'-m','uvicorn','backend.app:app','--host','127.0.0.1','--port',str(port)],cwd=Path(__file__).resolve().parents[1],env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        try:
            with httpx.Client(trust_env=False) as client:
                for _ in range(100):
                    try:
                        if client.get(url+'/health').status_code==200:break
                    except httpx.HTTPError:pass
                    if process.poll() is not None:pytest.fail('PostgreSQL browser server exited; inspect isolated server.log')
                    time.sleep(.1)
                else:pytest.fail('PostgreSQL browser server did not become ready')
            yield browser,url
        finally:process.terminate();process.wait(timeout=10)


def test_restricted_postgres_browser_payment_payout_and_refunds(postgres_browser_app):
    browser,url=postgres_browser_app
    merchant=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    customer=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    page=merchant.new_page()
    try:
        account,headers=merchant_access(merchant,page,url);link=prepare(page)
        checkout=customer.new_page();checkout.goto(url+link)
        checkout.get_by_role('button',name='Confirm Simulated Payment').click()
        expect(checkout.locator('#checkout-result')).to_contain_text('Payment Successful')
        page.get_by_role('button',name='Refresh Payment Results').click()
        expect(page.locator('#evidence')).to_contain_text('\u20b1980.00')
        summary=merchant.request.get(url+'/v1/fees/summary',headers=headers).json()
        a=summary['allocations'][0];payment=a['payment_intent_id']
        assert a['platform_fee']==2000 and len(summary['allocations'])==1
        payout=merchant.request.post(url+'/v1/connect/accounts/'+a['account_id']+'/payouts',headers={**headers,'Idempotency-Key':'payout'},data={'amount':98000})
        assert payout.ok,payout.text()
        partial=merchant.request.post(url+'/v1/payment_intents/'+payment+'/refunds',headers={**headers,'Idempotency-Key':'partial'},data={'amount':33333})
        assert partial.ok,partial.text()
        page.get_by_role('button',name='Refresh Payment Results').click()
        expect(page.locator('#evidence')).to_contain_text('\u20b1333.33')
        page.on('dialog',lambda d:d.accept())
        page.get_by_role('button',name='Refund Remaining Payment').click()
        expect(page.locator('#evidence')).to_contain_text('fully refunded')
        evidence=merchant.request.get(url+'/v1/fees/payments/'+payment,headers=headers).json()
        assert evidence['refunded_amount']==100000 and evidence['net_retained_platform_fee']==0
        assert sum(e['amount']*(1 if e['side']=='debit' else -1) for e in evidence['ledger_entries'])==0
        balances=merchant.request.get(url+'/v1/connect/accounts',headers=headers).json()
        assert balances[0]['balance']['available']==-98000
        assert merchant.request.get(url+'/v1/admin/fees/'+account['merchant_id'],headers=headers).status==403
    finally:customer.close();merchant.close()

"""Real Chromium merchant notification preview at mobile and desktop sizes."""
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4
import pytest
from playwright.sync_api import expect
from test_mobile import browser_app, sign_in

pytestmark = [pytest.mark.mobile, pytest.mark.e2e, pytest.mark.financial]


@pytest.mark.parametrize('width,height',[(390,844),(1440,900)])
def test_synthetic_message_history_preview_and_controls(browser_app,width,height):
    browser,url,work = browser_app
    context = browser.new_context(viewport={'width':width,'height':height},is_mobile=width<768,has_touch=width<768)
    page = context.new_page()
    errors = []
    page.on('pageerror',lambda e:errors.append(str(e)))
    try:
        sign_in(page,url)
        auth = {'Authorization':'Bearer '+page.evaluate("localStorage.getItem('veltra_token')")}
        def post(path,body):
            response = context.request.post(url+'/v1/'+path,headers={**auth,'Idempotency-Key':uuid4().hex},data=body)
            assert response.ok,response.text()
            return response.json()
        customer = post('customers',{'name':'Notification Buyer','email':'notifications@example.test'})
        product = post('products',{'name':'Notification service'})
        price = post('prices',{'product_id':product['id'],'unit_amount':10000,'interval':'one_time'})
        invoice = post('invoices',{'customer_id':customer['id'],'lines':[{'price_id':price['id'],'quantity':1}]})
        post('invoices/'+invoice['id']+'/credit-notes',{'amount':2500,'reason':'Synthetic adjustment','currency':'PHP'})
        post('invoices/'+invoice['id']+'/pay',{'payment_token':'tok_success'})
        env = {**os.environ,'DATABASE_URL':'sqlite:///'+str(work/'browser.db')}
        result = subprocess.run([sys.executable,'-c',
            'from backend.app import SessionLocal; from backend.notification_worker import process_once; [process_once(SessionLocal) for _ in range(20)]'],
            env=env,capture_output=True,text=True)
        assert result.returncode == 0,result.stderr
        page.goto(url+'/billing')
        expect(page.locator('#loading')).to_be_hidden()
        panel = page.locator('.ops-panel').filter(has=page.get_by_role('heading',name='Billing Notification History',exact=True))
        # Panel helpers use semantic section elements; locate by its heading.
        if panel.count() == 0:
            panel = page.get_by_role('heading',name='Billing Notification History',exact=True).locator('..')
        expect(panel).to_contain_text('No email, SMS or push is sent.')
        paid = panel.locator('.ops-record').filter(has_text='Payment received')
        expect(paid).to_contain_text('Delivered')
        paid.get_by_role('button',name='Preview Synthetic Message',exact=True).click()
        expect(page.locator('#detail-dialog')).to_be_visible()
        expect(page.locator('#detail-content')).to_contain_text('PHP 75.00')
        expect(page.locator('#detail-content')).to_contain_text('SYNTHETIC ONLY')
        expect(page.locator('#detail-content')).to_contain_text('Attempt 1')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        target = Path('.artifacts/billing-notifications');target.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=str(target/f'notification-{width}.png'))
        page.locator('#close-detail').click()
        page.get_by_role('button',name='Disable Synthetic Notifications',exact=True).click()
        expect(page.get_by_role('button',name='Enable Synthetic Notifications',exact=True)).to_be_visible()
        page.reload()
        expect(page.get_by_role('button',name='Enable Synthetic Notifications',exact=True)).to_be_visible()
        assert not errors,errors
    finally:
        context.close()

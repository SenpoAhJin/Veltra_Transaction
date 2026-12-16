"""Actual patch UI acceptance, with isolated merchant and customer browser contexts."""
import json
import sqlite3
from pathlib import Path
from uuid import uuid4
import pytest
from playwright.sync_api import expect
from test_mobile import browser_app

pytestmark=[pytest.mark.e2e,pytest.mark.mobile,pytest.mark.financial]
SIZES=[(320,720),(360,800),(375,812),(390,844),(414,896),(430,932),(1440,900)]
ARTIFACTS=Path(__file__).resolve().parents[1]/'.artifacts/payment-demo-ui'


def merchant_access(context,page,url):
    email='demo-ui-'+uuid4().hex+'@example.test';password='synthetic-password-123'
    registered=context.request.post(url+'/v1/auth/register',data={'merchant_name':'Veltra Demo Store','email':email,'password':password}).json()
    page.goto(url+'/payment-demo')
    expect(page.locator('#prepare')).to_be_disabled()
    page.get_by_role('link',name='Sign In Or Create Account').click()
    expect(page.locator('#access-title')).to_have_text('Sign In To Veltra')
    page.get_by_label('Email Address',exact=True).fill(email)
    page.get_by_label('Password',exact=True).fill(password)
    page.get_by_role('button',name='Sign In',exact=True).click()
    page.get_by_role('button',name='Skip For Now',exact=True).click()
    expect(page).to_have_url(url+'/payment-demo')
    expect(page.locator('#workspace-context')).to_contain_text('Veltra Demo Store')
    expect(page.locator('#prepare')).to_be_enabled()
    return registered,{'Authorization':'Bearer '+page.evaluate("localStorage.getItem('veltra_token')")}


def prepare(page):
    page.get_by_role('button',name='Create Test Checkout',exact=True).click()
    expect(page.locator('#checkout')).to_be_visible()
    return page.locator('#checkout').get_attribute('href')


@pytest.mark.parametrize('width,height',SIZES)
def test_payment_demo_browser(browser_app,width,height):
    browser,url,work=browser_app
    context=browser.new_context(viewport={'width':width,'height':height},is_mobile=width<768,has_touch=width<768)
    customer_context=browser.new_context(viewport={'width':width,'height':height},is_mobile=width<768,has_touch=width<768)
    page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
        account,headers=merchant_access(context,page,url)
        link=prepare(page)
        # Repeated form submissions must not create additional products or links.
        page.locator('#demo-form').evaluate('(f)=>f.dispatchEvent(new Event("submit",{bubbles:true,cancelable:true}))')
        assert len(context.request.get(url+'/v1/payment_links',headers=headers).json())==1
        page.get_by_role('button',name='Refresh Payment Results').click()
        expect(page.locator('#refresh-status')).to_contain_text('No payment attempt')
        customer=customer_context.new_page();customer.goto(url+link)
        assert customer.evaluate("localStorage.getItem('veltra_token')")==None
        expect(customer.locator('#checkout-description')).to_have_text('Sample Product')
        customer.get_by_role('button',name='Confirm Simulated Payment').click()
        expect(customer.locator('#checkout-result')).to_contain_text('Payment Successful')
        customer.get_by_text('View Receipt',exact=True).click()
        expect(customer.locator('#receipt')).to_contain_text('1,000.00')
        page.get_by_role('button',name='Refresh Payment Results').click()
        expect(page.locator('#evidence')).to_contain_text('Payment Succeeded')
        expect(page.locator('#evidence')).to_contain_text('\u20b120.00')
        expect(page.locator('#evidence')).to_contain_text('\u20b1980.00')
        expect(page.locator('#receipt-link')).to_be_visible()
        for p in [page,customer]:assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
        summary=context.request.get(url+'/v1/fees/summary',headers=headers).json()
        assert len(summary['allocations'])==1
        allocation=summary['allocations'][0];payment=allocation['payment_intent_id']
        assert allocation['platform_fee']==2000 and allocation['seller_amount']==98000
        assert allocation['policy_version'].endswith('bps-200')
        retry=customer_context.request.post(url+'/v1/checkout/'+link.split('/')[-1]+'/pay',headers={'Idempotency-Key':'repeat'},data={'payment_token':'tok_success'})
        assert retry.json()['id']==payment
        journey=context.request.get(url+'/v1/fees/payments/'+payment,headers=headers).json()
        assert {'product_created','checkout_link_generated','payment_submitted','connect.allocated','receipt.generated','payment_intent.succeeded'} <= {e['type'] for e in journey['events']}
        entries=journey['ledger_entries']
        assert entries and sum(e['amount']*(1 if e['side']=='debit' else -1) for e in entries)==0
        assert context.request.get(url+'/v1/dashboard/summary',headers=headers).json()['gross_volume']==100000
        ARTIFACTS.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=str(ARTIFACTS/f'demo-{width}.png'),full_page=True)
        customer.screenshot(path=str(ARTIFACTS/f'checkout-{width}.png'),full_page=True)
        merchant=context.new_page();merchant.goto(url+'/payments?payment='+payment)
        expect(merchant.locator('#detail')).to_contain_text('Veltra Platform Fee (2%)')
        expect(merchant.locator('#detail')).to_contain_text('980.00');merchant.close()
        # Only test-database provisioning can elevate this synthetic administrator.
        with sqlite3.connect(work/'browser.db') as db:db.execute("UPDATE users SET role='platform_admin' WHERE merchant_id=?",(account['merchant_id'],))
        page.reload();expect(page.locator('#admin-controls')).to_be_visible()
        page.locator('#merchant-ref').fill(account['merchant_id'])
        page.get_by_role('button',name='View Authorized Revenue').click()
        expect(page.locator('#platform-result')).to_contain_text('\u20b120.00')
        with sqlite3.connect(work/'browser.db') as db:db.execute("UPDATE users SET role='owner' WHERE merchant_id=?",(account['merchant_id'],))
        page.reload();expect(page.locator('#admin-controls')).to_be_hidden()
        assert context.request.get(url+'/v1/admin/fees/'+account['merchant_id'],headers=headers).status==403
        partial=context.request.post(url+'/v1/payment_intents/'+payment+'/refunds',headers={**headers,'Idempotency-Key':'partial'},data={'amount':50000})
        assert partial.ok,partial.text()
        page.get_by_role('button',name='Refresh Payment Results').click()
        expect(page.locator('#evidence')).to_contain_text('\u20b1500.00')
        expect(page.locator('#evidence')).to_contain_text('\u20b110.00')
        page.on('dialog',lambda d:d.accept())
        page.get_by_role('button',name='Refund Remaining Payment').click()
        expect(page.locator('#evidence')).to_contain_text('fully refunded')
        expect(page.locator('#refund')).to_be_hidden()
        result=context.request.get(url+'/v1/fees/payments/'+payment,headers=headers).json()
        assert result['refunded_amount']==100000 and result['net_retained_platform_fee']==0
        assert result['reversed_platform_fee']==2000
        assert 'refund.succeeded' in {e['type'] for e in result['events']}
        assert not errors,errors
    finally:customer_context.close();context.close()


@pytest.mark.parametrize('outcome,status',[('tok_declined','Failed'),('tok_timeout','Processing')])
def test_payment_demo_non_success(browser_app,outcome,status):
    browser,url,_=browser_app;context=browser.new_context(viewport={'width':390,'height':844});page=context.new_page()
    try:
        _,headers=merchant_access(context,page,url);link=prepare(page)
        response=context.request.post(url+'/v1/checkout/'+link.split('/')[-1]+'/pay',headers={'Idempotency-Key':str(uuid4())},data={'payment_token':outcome})
        assert response.ok,response.text()
        page.get_by_role('button',name='Refresh Payment Results').click()
        expect(page.locator('#evidence')).to_contain_text('Payment '+status)
        expect(page.locator('#evidence')).to_contain_text('Not Earned')
        expect(page.locator('#refund')).to_be_hidden()
        assert context.request.get(url+'/v1/fees/summary',headers=headers).json()['total_platform_fees']==0
        if status=='Processing':
            payment=response.json()['id']
            assert context.request.post(url+'/v1/payment_intents/'+payment+'/resolve',headers=headers,data={'payment_token':'tok_success'}).ok
            page.get_by_role('button',name='Refresh Payment Results').click()
            expect(page.locator('#evidence')).to_contain_text('Payment Succeeded')
    finally:context.close()


def test_payment_demo_authentication_validation_and_network(browser_app):
    browser,url,_=browser_app;context=browser.new_context(viewport={'width':390,'height':844});page=context.new_page();mutations=[]
    page.on('request',lambda r:mutations.append(r.url) if r.method=='POST' else None)
    try:
        page.goto(url+'/payment-demo');expect(page.locator('#prepare')).to_be_disabled()
        page.keyboard.press('Tab');expect(page.get_by_role('link',name='Skip To Main Content')).to_be_focused()
        page.locator('#demo-form').evaluate('(f)=>f.dispatchEvent(new Event("submit",{bubbles:true,cancelable:true}))')
        assert mutations==[]
        page.evaluate("localStorage.setItem('veltra_token','expired-token')");page.reload()
        expect(page.locator('#auth-copy')).to_contain_text('expired')
        assert page.evaluate("localStorage.getItem('veltra_token')")==None
        assert mutations==[]
        _,headers=merchant_access(context,page,url)
        before=len(mutations)
        for invalid in ['-1','0','1.001','1e3','1,000.00','\u20b11000','100000000.01','99999999999999999','abc']:
            page.locator('#demo-amount').fill(invalid)
            page.get_by_role('button',name='Create Test Checkout').click()
            expect(page.locator('#demo-amount')).to_have_attribute('aria-invalid','true')
        assert len(mutations)==before
        page.locator('#demo-amount').focus();page.keyboard.press('Enter')
        expect(page.locator('#status')).to_contain_text('positive PHP price')
        assert len(mutations)==before
        page.locator('#demo-amount').fill('0.25')
        expect(page.locator('#fee-preview')).to_have_text('\u20b10.01')
        page.locator('#demo-amount').fill('12.34')
        page.route('**/v1/me',lambda r:r.abort())
        page.get_by_role('button',name='Create Test Checkout').click()
        expect(page.locator('#auth-copy')).to_contain_text('could not be reached')
        assert len(mutations)==before
        page.unroute('**/v1/me');page.reload();expect(page.locator('#prepare')).to_be_enabled()
        page.locator('#demo-amount').fill('12.34')
        link=prepare(page)
        record=context.request.get(url+'/v1/payment_links',headers=headers).json()[0]
        assert record['amount']==1234
        # Expires after a valid initial load; preparation/refresh must clear stale data.
        context.request.post(url+'/v1/auth/logout',headers=headers,data={})
        page.get_by_role('button',name='Refresh Payment Results').click()
        expect(page.locator('#auth-banner')).to_be_visible()
        expect(page.locator('#prepare')).to_be_disabled()
        expect(page.locator('#checkout')).to_be_hidden()
        assert page.evaluate("localStorage.getItem('veltra_token')")==None
    finally:context.close()

"""Actual Chromium against migrated API, including every implemented method and viewport."""
from pathlib import Path
from uuid import uuid4
import pytest
from playwright.sync_api import expect
from test_mobile import browser_app

SIZES=[(320,720),(360,800),(375,812),(390,844),(414,896),(430,932),(1440,900)]
METHODS=['card','ewallet','qr','bank_transfer','virtual_account','bank_redirect']


@pytest.mark.parametrize('width,height',SIZES)
@pytest.mark.parametrize('method',METHODS)
def test_real_method_checkout(browser_app,width,height,method):
    browser,url,_=browser_app
    context=browser.new_context(viewport={'width':width,'height':height},is_mobile=width<768,has_touch=width<768)
    page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    try:
        account=context.request.post(url+'/v1/auth/register',data={'merchant_name':'Method Test Store','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
        auth={'Authorization':'Bearer '+account['access_token']}
        link=context.request.post(url+'/v1/payment_links',headers=auth,data={'amount':100000,'description':'Synthetic Product'}).json()
        page.goto(url+link['url'])
        expect(page.locator('#checkout-method option')).to_have_count(6)
        page.locator('#checkout-method').select_option(method)
        if method=='card':page.locator('#checkout-scenario').select_option('authentication_required')
        page.get_by_role('button',name='Confirm Simulated Payment').click()
        if method=='bank_redirect':
            page.get_by_role('link',name='Open Test Bank',exact=True).click()
            page.get_by_role('button',name='Return Without Approving',exact=True).click()
            expect(page.locator('#checkout-result')).not_to_contain_text('Payment Successful')
            page.get_by_role('link',name='Open Test Bank',exact=True).click()
            page.get_by_role('button',name='Approve Test Request',exact=True).click()
        elif method in {'card','ewallet'}:
            page.get_by_role('button',name='Approve Test Request',exact=True).click()
        else:
            expect(page.locator('#method-instructions')).to_contain_text('cannot receive money')
            page.get_by_role('button',name='Simulate Incoming Confirmation',exact=True).click()
        expect(page.locator('#checkout-result')).to_contain_text('Payment Successful')
        page.reload()
        expect(page.locator('#checkout-result')).to_contain_text('Payment Successful')
        page.get_by_text('View Receipt',exact=True).click()
        expect(page.locator('#receipt')).to_contain_text('1,000.00')
        assert page.locator('input').count()==0
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        # No raw machine statuses or UUIDs in the ordinary receipt.
        assert 'requires_capture' not in page.locator('main').inner_text()
        report=context.request.get(url+'/v1/fees/summary',headers=auth).json()
        assert report['total_platform_fees']==2000 and report['allocations'][0]['seller_amount']==98000
        out=Path('.artifacts/payment-methods');out.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=str(out/f'{method}-{width}.png'),full_page=True)
        assert not errors
    finally:context.close()


def test_settings_authorization_and_disabled_checkout(browser_app):
    browser,url,_=browser_app
    page=browser.new_page(viewport={'width':390,'height':844})
    try:
        page.goto(url+'/payment-methods')
        expect(page.locator('#settings-signin')).to_be_visible()
        account=page.request.post(url+'/v1/auth/register',data={'merchant_name':'Settings Store','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
        page.evaluate('(token)=>localStorage.setItem("veltra_token",token)',account['access_token'])
        page.reload()
        expect(page.locator('#method-settings section')).to_have_count(8)
        page.get_by_label('Enable Test Card',exact=True).uncheck()
        expect(page.locator('#settings-status')).to_have_text('Payment method settings saved.')
        expect(page.get_by_label('Enable Test Card',exact=True)).not_to_be_checked()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        auth={'Authorization':'Bearer '+account['access_token']}
        link=page.request.post(url+'/v1/payment_links',headers=auth,data={'amount':100000}).json()
        page.goto(url+link['url'])
        expect(page.locator('#checkout-method option')).to_have_count(5)
        assert 'card' not in page.locator('#checkout-method').evaluate('(node)=>[...node.options].map(o=>o.value)')
    finally:page.close()

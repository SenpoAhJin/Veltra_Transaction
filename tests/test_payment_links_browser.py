"""Real merchant and public customer workflows; no mocked financial APIs."""
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4
import pytest
from playwright.sync_api import expect
from test_mobile import browser_app

SIZES = [(320,720),(360,800),(375,812),(390,844),(414,896),(430,932),(1440,900)]


@pytest.mark.parametrize('width,height', SIZES)
def test_merchant_links_checkout(browser_app,width,height):
    browser,url,_ = browser_app
    merchant = browser.new_context(viewport={'width':width,'height':height},permissions=['clipboard-read','clipboard-write'])
    customer = browser.new_context(viewport={'width':width,'height':height})
    page = merchant.new_page()
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
        page.goto(url+'/payment-links')
        expect(page.locator('#create')).to_be_disabled()
        account=merchant.request.post(url+'/v1/auth/register',data={'merchant_name':'Veltra Demo Store','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
        headers={'Authorization':'Bearer '+account['access_token']}
        page.get_by_role('link',name='Sign In',exact=True).click()
        # Use the normal sign-in form with the disposable account's registered email.
        # Registration response omits email; retrieve it from the authorized profile.
        profile=merchant.request.get(url+'/v1/me',headers=headers).json()
        page.get_by_label('Email Address',exact=True).fill(profile['email'])
        page.get_by_label('Password',exact=True).fill('synthetic-password-123')
        page.get_by_role('button',name='Sign In',exact=True).click()
        page.get_by_role('button',name='Skip For Now',exact=True).click()
        expect(page).to_have_url(url+'/payment-links')
        expect(page.locator('#create')).to_be_enabled()
        expect(page.locator('#merchant-name')).to_contain_text('Veltra Demo Store')
        page.locator('#amount').fill('0.001');page.locator('#create').click()
        expect(page.locator('#create-status')).to_contain_text('Valid Positive')
        page.locator('#expiration').select_option('custom')
        expect(page.locator('#expires')).to_be_visible()
        page.locator('#expires').fill('2030-11-16T12:09')
        artifacts=Path('.artifacts/natural-ui');artifacts.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=str(artifacts/f'expiration-{width}.png'),full_page=True)
        page.locator('#amount').fill('1000.00');page.locator('#create').click()
        expect(page.locator('.link-row')).to_have_count(1)
        expiry=datetime.fromisoformat(merchant.request.get(url+'/v1/payment_links',headers=headers).json()[0]['expires_at'])
        if expiry.tzinfo is None: expiry=expiry.replace(tzinfo=timezone.utc)
        assert expiry.astimezone(timezone.utc)==datetime(2030,11,16,4,9,tzinfo=timezone.utc)
        assert not __import__('re').search(r'[a-f0-9]{8}-[a-f0-9-]{27,}',page.locator('#list').inner_text())
        page.locator('#list').get_by_role('button',name='Copy Link',exact=True).click()
        expect(page.locator('#list-status')).to_have_text('Checkout Link Copied.')
        copied=page.evaluate('navigator.clipboard.readText()')
        checkout=customer.new_page();checkout.goto(copied)
        assert checkout.evaluate("localStorage.getItem('veltra_token')") is None
        checkout.get_by_role('button',name='Confirm Simulated Payment').click()
        expect(checkout.locator('#checkout-result')).to_contain_text('Payment Successful')
        checkout.get_by_text('View Receipt',exact=True).click()
        expect(checkout.locator('#receipt')).to_contain_text('1,000.00')
        checkout.screenshot(path=str(artifacts/f'receipt-{width}.png'),full_page=True)
        page.locator('#refresh').click();expect(page.locator('#list .status')).to_have_text('Paid')
        page.locator('#list').get_by_role('button',name='View Link',exact=True).click()
        expect(page.locator('#detail-body')).to_contain_text('Paid')
        page.get_by_role('button',name='Close',exact=True).click()
        summary=merchant.request.get(url+'/v1/fees/summary',headers=headers).json()
        assert summary['total_platform_fees']==2000 and summary['allocations'][0]['seller_amount']==98000
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert checkout.evaluate('document.documentElement.scrollWidth <= innerWidth')
        artifacts=Path('.artifacts/payment-links');artifacts.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=str(artifacts/f'links-{width}.png'),full_page=True)
        page.locator('#create').click();expect(page.locator('.link-row')).to_have_count(2)
        page.on('dialog',lambda d:d.accept())
        page.locator('#list').get_by_role('button',name='Disable Link',exact=True).click()
        expect(page.locator('#list .status').filter(has_text='Disabled')).to_have_count(1)
        page.locator('#filter').select_option('disabled')
        expect(page.locator('.link-row')).to_have_count(1)
        merchant.request.post(url+'/v1/auth/logout',headers={'Authorization':'Bearer '+page.evaluate("localStorage.getItem('veltra_token')")})
        page.locator('#refresh').click();expect(page.locator('#signin')).to_be_visible()
        expect(page.locator('.link-row')).to_have_count(0)
        assert not errors
    finally:
        merchant.close();customer.close()


def test_creation_lost_response_reload_and_safe_rendering(browser_app):
    browser,url,_=browser_app
    context=browser.new_context(viewport={'width':390,'height':844})
    page=context.new_page()
    try:
        account=context.request.post(url+'/v1/auth/register',data={'merchant_name':'Retry Store','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
        headers={'Authorization':'Bearer '+account['access_token']}
        page.goto(url+'/payment-links')
        page.evaluate('(token)=>localStorage.setItem("veltra_token",token)',account['access_token'])
        page.reload();expect(page.locator('#create')).to_be_enabled()
        page.locator('#expiration').select_option('7')
        description='<img src=x onerror=alert(1)>'
        page.locator('#description').fill(description)
        def lose_response(route):
            response=route.fetch()
            assert response.status==201
            route.abort('failed')
        page.route('**/v1/payment_links',lose_response)
        page.locator('#create').click()
        expect(page.locator('#create-status')).to_contain_text('Could Not Reach')
        assert len(context.request.get(url+'/v1/payment_links',headers=headers).json())==1
        original_expiry=context.request.get(url+'/v1/payment_links',headers=headers).json()[0]['expires_at']
        page.unroute('**/v1/payment_links',lose_response)
        page.reload();expect(page.locator('#create')).to_be_enabled()
        page.locator('#expiration').select_option('7')
        page.locator('#description').fill(description);page.locator('#create').click()
        expect(page.locator('#create-status')).to_contain_text('Checkout Link Created')
        expect(page.locator('.link-row')).to_have_count(1)
        assert page.locator('.link-row img').count()==0
        assert len(context.request.get(url+'/v1/payment_links',headers=headers).json())==1
        assert context.request.get(url+'/v1/payment_links',headers=headers).json()[0]['expires_at']==original_expiry
        # Verify actual server pagination rather than a frontend-only slice.
        for i in range(21):
            assert context.request.post(url+'/v1/payment_links',headers=headers,data={'amount':100,'description':f'Paging {i}'}).status==201
        page.locator('#refresh').click();expect(page.locator('.link-row')).to_have_count(20)
        page.locator('#next').click();expect(page.locator('.link-row')).to_have_count(2)
        page.locator('#search').fill('Paging 20');page.locator('#search').press('Tab')
        expect(page.locator('.link-row')).to_have_count(1)
        page.locator('#search').fill('No Match');page.locator('#search').press('Tab')
        expect(page.locator('.empty')).to_contain_text('No Payment Links Match Your Search')
        page.route('**/v1/payment_links?*',lambda route:route.abort())
        page.locator('#refresh').click();expect(page.locator('#list-status')).to_contain_text('Could Not Reach')
    finally:
        context.close()


@pytest.mark.parametrize('token,heading',[('tok_timeout','Payment Is Still Processing'),('tok_requires_action','Additional Test Authentication Required')])
@pytest.mark.parametrize('width,height',[(390,844),(1440,900)])
def test_customer_pending_outcome_uses_persisted_status(browser_app,token,heading,width,height):
    browser,url,_=browser_app
    context=browser.new_context(viewport={'width':width,'height':height})
    page=context.new_page()
    try:
        account=context.request.post(url+'/v1/auth/register',data={'merchant_name':'Recorded Outcome Store','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
        headers={'Authorization':'Bearer '+account['access_token']}
        link=context.request.post(url+'/v1/payment_links',headers=headers,data={'amount':100000,'description':'Pending Product'}).json()
        payment=context.request.post(url+'/v1/checkout/'+link['id']+'/pay',headers={'Idempotency-Key':uuid4().hex},data={'payment_token':token}).json()
        page.goto(url+link['url'])
        expect(page.locator('#checkout-result')).to_have_text(heading)
        expect(page.locator('#checkout-submit')).to_be_disabled()
        expect(page.locator('#receipt')).to_have_count(0)
        assert payment['id'] not in page.locator('body').inner_text()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert len(context.request.get(url+'/v1/payment_intents',headers=headers).json())==1
        summary=context.request.get(url+'/v1/fees/summary',headers=headers).json()
        assert summary['total_platform_fees']==0
        artifacts=Path('.artifacts/natural-ui-followup');artifacts.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=str(artifacts/f'checkout-{token}-{width}.png'),full_page=True)
    finally:
        context.close()

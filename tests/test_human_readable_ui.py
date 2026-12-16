from pathlib import Path
import pytest
from playwright.sync_api import sync_playwright, expect
from test_mobile import browser_app, sign_in

SIZES=[(320,720),(360,800),(375,812),(390,844),(414,896),(430,932),(1440,900)]


def test_financial_presentation_contracts():
    with sync_playwright() as p:
        browser=p.chromium.launch();page=browser.new_page(timezone_id='America/New_York')
        page.add_script_tag(path=str(Path('backend/ui/presentation.js').resolve()))
        assert page.evaluate('VeltraUI.currency(0)')=='₱0.00'
        assert page.evaluate('VeltraUI.currency(null)')=='Not available'
        assert page.evaluate('VeltraUI.currency(9007199254740991)')=='\u20b190,071,992,547,409.91'
        assert page.evaluate('VeltraUI.currency(-1)')=='-\u20b10.01'
        assert page.evaluate('VeltraUI.feeLabel(375)')=='Veltra Platform Fee (3.75%)'
        assert page.evaluate('VeltraUI.feeLabel(undefined)')=='Veltra Platform Fee'
        assert page.evaluate('VeltraUI.customer(null)')=='Not Provided'
        assert page.evaluate("VeltraUI.customer(null,'recorded-id')")=='Customer Details Unavailable'
        assert page.evaluate("VeltraUI.customer('<b>Store</b>')")=='<b>Store</b>'
        assert page.evaluate("VeltraUI.settlement('not_recorded')")=='No Settlement Recorded Yet'
        assert page.evaluate("VeltraUI.settlement('simulated')")=='Simulated Settlement Recorded'
        assert page.evaluate("VeltraUI.settlement('succeeded')")=='Settlement Details Unavailable'
        assert page.evaluate('VeltraUI.refund(0,100000)')=='No refunds have been recorded.'
        assert page.evaluate('VeltraUI.refund(50000,100000)')=='₱500.00 refunded'
        assert page.evaluate('VeltraUI.refund(100000,100000)')=='₱1,000.00 fully refunded'
        for raw in ['authorized','captured','refunded','disputed']:
            assert raw.title() in page.evaluate('(v)=>VeltraUI.status(v)',raw)
        assert page.evaluate("VeltraUI.event('refund.succeeded')")=='Refund Completed'
        assert page.evaluate("VeltraUI.event('unknown.internal')")=='Payment Activity Recorded'
        events=[{'type':'second','created_at':'2030-01-02T00:00:00Z'},{'type':'first','created_at':'2030-01-01T00:00:00Z'}]
        assert page.evaluate('(events)=>VeltraUI.events(events).map(e=>e.type)',events)==['first','second']
        for raw in ['RLS violation','payment_link_not_available','idempotency conflict','Session is invalid','sqlalchemy: SELECT password FROM users']:
            assert raw not in page.evaluate('(v)=>VeltraUI.error(v,400)',raw)
        assert page.evaluate("VeltraUI.error('private failure',500)")=='Veltra is temporarily unavailable. Please try again shortly.'
        browser.close()


@pytest.mark.parametrize('width,height',SIZES)
def test_payment_details_persisted_finances_and_accessibility(browser_app,width,height):
    browser,url,_=browser_app
    context=browser.new_context(viewport={'width':width,'height':height})
    page=context.new_page()
    try:
        sign_in(page,url)
        headers={'Authorization':'Bearer '+page.evaluate("localStorage.getItem('veltra_token')")}
        def post(path,body,key=None):
            r=context.request.post(url+path,data=body,headers={**headers,**({'Idempotency-Key':key} if key else {})})
            assert r.ok,r.text();return r.json()
        link=post('/v1/payment_links',{'amount':100000,'description':'<b>Test Product</b>'})
        response=context.request.post(url+'/v1/checkout/'+link['id']+'/pay',data={'payment_token':'tok_success'},headers={'Idempotency-Key':'readable-payment'})
        assert response.ok,response.text()
        payment=response.json()
        page.goto(url+'/payments')
        trigger=page.locator('#payments button').first;trigger.click()
        expect(page.locator('#detail')).to_contain_text('₱1,000.00')
        expect(page.locator('#detail')).to_contain_text('No Settlement Recorded Yet')
        expect(page.locator('#detail')).to_contain_text('Not Provided')
        assert page.locator('#detail b').count()==0
        assert payment['id'] not in page.locator('#detail').inner_text()
        technical=page.locator('.payment-technical')
        assert not technical.evaluate('(e)=>e.open')
        technical.locator('summary').click()
        expect(technical).to_contain_text(payment['id'])
        technical.locator('summary').click()
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert page.locator('#detail-dialog').evaluate('(e)=>e.scrollWidth<=e.clientWidth')
        # Native modal contains keyboard focus and restores its invoking control.
        page.keyboard.press('Tab')
        assert page.evaluate("document.querySelector('#detail-dialog').contains(document.activeElement)")
        target=Path('.artifacts/human-readable');target.mkdir(parents=True,exist_ok=True)
        page.locator('#detail-dialog').evaluate('(e)=>e.scrollTop=0')
        page.screenshot(path=str(target/f'payment-{width}.png'))
        page.keyboard.press('Escape');expect(trigger).to_be_focused()
        post('/v1/payment_intents/'+payment['id']+'/refunds',{'amount':50000},'readable-partial')
        trigger.click();expect(page.locator('#detail')).to_contain_text('₱500.00 refunded')
        page.keyboard.press('Escape')
        post('/v1/payment_intents/'+payment['id']+'/refunds',{'amount':50000},'readable-full')
        trigger.click();expect(page.locator('#detail')).to_contain_text('₱1,000.00 fully refunded')
        # A second synthetic merchant cannot inspect this payment or its technical evidence.
        other=context.request.post(url+'/v1/auth/register',data={'merchant_name':'Other','email':f'other-{width}@example.test','password':'synthetic-password-123'}).json()
        for path in ['/v1/payment_intents/','/v1/fees/payments/']:
            assert context.request.get(url+path+payment['id'],headers={'Authorization':'Bearer '+other['access_token']}).status==404
    finally:
        context.close()

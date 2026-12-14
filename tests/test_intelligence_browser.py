from pathlib import Path
import pytest
from playwright.sync_api import expect
from test_mobile import browser_app, sign_in

pytestmark=[pytest.mark.mobile,pytest.mark.e2e]


@pytest.mark.parametrize('width,height',[(320,720),(360,800),(375,812),(390,844),(414,896),(430,932),(1440,900)])
def test_intelligence_real_search_context_and_mobile(browser_app,width,height):
    browser,url,_=browser_app
    context=browser.new_context(viewport={'width':width,'height':height})
    page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
        sign_in(page,url)
        expect(page.locator('#sidebar a[aria-current]')).to_have_count(1)
        expect(page.locator('#sidebar a[href="/administration"]')).to_be_hidden()
        if width>=768:
            toggle=page.get_by_role('button',name='Collapse Navigation',exact=True)
            toggle.click()
            expect(page.locator('#sidebar')).to_have_attribute('inert','')
            page.set_viewport_size({'width':390,'height':844})
            expect(page.get_by_role('button',name='Expand Navigation',exact=True)).to_have_count(0)
            assert page.locator('#sidebar').evaluate('(n)=>!n.inert')
            page.set_viewport_size({'width':width,'height':height})
            page.get_by_role('button',name='Collapse Navigation',exact=True).click()
            expect(page.get_by_role('button',name='Expand Navigation',exact=True)).to_have_attribute('aria-expanded','false')
            page.get_by_role('button',name='Expand Navigation',exact=True).click()
            assert page.locator('#sidebar').evaluate('(n)=>!n.inert')
        expect(page.locator('.workspace-hero .assistant')).to_be_visible()
        expect(page.locator('#chart')).to_be_hidden()
        page.get_by_text('View payment activity chart',exact=True).click()
        expect(page.locator('#chart')).to_be_visible()
        token=page.evaluate("localStorage.getItem('veltra_token')")
        r=context.request.post(url+'/v1/payment_intents',headers={'Authorization':'Bearer '+token,'Idempotency-Key':'browser-intelligence'},data={'amount':12345,'description':'Synthetic evidence <img src=x onerror=alert(1)>'})
        assert r.status==201;rid=r.json()['id']
        page.locator('#workspace-search').fill(rid);page.locator('#workspace-search-form button').click()
        expect(page.locator('#workspace-search-results')).to_contain_text('Synthetic evidence')
        assert page.locator('#workspace-search-results img').count()==0
        page.locator('#workspace-search-results a').click()
        expect(page.locator('#page-title')).to_have_text('Ask Veltra')
        expect(page.locator('#sidebar a[aria-current]')).to_have_count(1)
        expect(page.locator('#sidebar a[href="/ask"]')).to_have_attribute('aria-current','page')
        page.locator('#ask-form button').click()
        expect(page.locator('#answer')).to_contain_text('requires_payment_method')
        page.get_by_text('Evidence and technical detail',exact=True).click()
        expect(page.locator('#answer')).to_contain_text('12345')
        expect(page.locator('#answer a')).to_have_attribute('href','/payments?record='+rid)
        assert page.locator('#answer img').count()==0
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        target=Path(__file__).resolve().parents[1]/'.artifacts/intelligence-browser';target.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=str(target/f'ask-{width}.png'),full_page=True)
        page.locator('#answer a').click()
        expect(page.locator('#detail-dialog')).to_be_visible()
        expect(page.locator('#detail')).to_contain_text(rid)
        assert not errors,errors
    finally:context.close()

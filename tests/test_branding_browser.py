"""Verified Canva objects load on every shared application surface."""
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from uuid import uuid4
import pytest
from playwright.sync_api import expect
from test_mobile import browser_app


def test_approved_asset_integrity_and_svg_safety():
    directory=Path('backend/ui/brand')
    manifest=json.loads((directory/'manifest.json').read_text())
    assert manifest['canva_design']=='DAHdqwy3ht0'
    for name,digest in manifest['assets'].items():
        data=(directory/name).read_bytes()
        assert hashlib.sha256(data).hexdigest()==digest
        for node in ET.fromstring(data).iter():
            assert node.tag.rsplit('}',1)[-1] not in {'script','foreignObject'}
            assert not any(k.lower().startswith('on') for k in node.attrib)
            for key,value in node.attrib.items():
                if key.rsplit('}',1)[-1]=='href':
                    assert value.startswith(('#','data:image/png;base64,'))


@pytest.mark.parametrize('width,height',[(320,720),(390,844),(1440,900)])
def test_original_branding_across_all_routes_and_receipt(browser_app,width,height):
    browser,url,_=browser_app
    context=browser.new_context(viewport={'width':width,'height':height})
    page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    artifacts=Path('.artifacts/approved-brand');artifacts.mkdir(parents=True,exist_ok=True)
    try:
        account=context.request.post(url+'/v1/auth/register',data={'merchant_name':'Approved Brand Store','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
        headers={'Authorization':'Bearer '+account['access_token']}
        for screen in ['signin','register']:
            page.goto(url+'/access?screen='+screen)
            expect(page.locator('.access-wordmark .veltra-logo')).to_be_visible()
            page.wait_for_function('Array.from(document.querySelectorAll(".veltra-logo")).every(i=>i.complete&&i.naturalWidth>0)')
            page.screenshot(path=str(artifacts/f'{screen}-{width}.png'),full_page=True)
        page.evaluate('(token)=>localStorage.setItem("veltra_token",token)',account['access_token'])
        for route in ['', 'payments','ask','customers','billing','connect','reconcile','risk','insights','developers','identity','automate','administration','privacy','security','payment-demo','payment-links']:
            page.goto(url+'/'+route)
            page.wait_for_function('document.querySelectorAll(".veltra-logo").length>0 && Array.from(document.querySelectorAll(".veltra-logo")).every(i=>i.complete&&i.naturalWidth>0)')
            assert page.evaluate('Array.from(document.querySelectorAll(".veltra-logo")).some(i=>i.getBoundingClientRect().width>0)')
            icon=page.locator('link[rel="icon"]')
            expect(icon).to_have_attribute('href','/assets/brand/app-icon.svg')
            assert context.request.get(url+icon.get_attribute('href')).status==200
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            if route in ['', 'payment-links']:
                page.screenshot(path=str(artifacts/f'{route or "navigation"}-{width}.png'),full_page=True)
        link=context.request.post(url+'/v1/payment_links',headers=headers,data={'amount':100000,'description':'Original Artwork Product'}).json()
        assert context.request.post(url+'/v1/checkout/'+link['id']+'/pay',headers={'Idempotency-Key':uuid4().hex},data={'payment_token':'tok_success'}).ok
        page.goto(url+link['url']+'#receipt')
        expect(page.locator('#receipt .veltra-logo')).to_be_visible()
        page.wait_for_function('document.querySelector("#receipt .veltra-logo").naturalWidth>0')
        expect(page.locator('#receipt .veltra-logo')).to_have_attribute('src','/assets/brand/logo-light.svg')
        expect(page.locator('header .veltra-logo')).to_have_attribute('src','/assets/brand/logo-dark.svg')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=str(artifacts/f'receipt-{width}.png'),full_page=True)
        for scheme in ['light','dark']:
            page.emulate_media(color_scheme=scheme)
            image=page.evaluate_handle("""()=>{const i=new Image();i.src='/assets/brand/app-icon.svg';document.body.append(i);return i;}""")
            page.wait_for_function('(i)=>i.complete&&i.naturalWidth===260',arg=image)
            image.as_element().screenshot(path=str(artifacts/f'favicon-{scheme}-{width}.png'))
            image.as_element().evaluate('(i)=>i.remove()')
        assert not errors
    finally:
        context.close()

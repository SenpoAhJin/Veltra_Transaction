"""Actual Chromium recovery, URL hygiene and native browser zoom observations."""
import json
from uuid import uuid4
import pytest
from playwright.sync_api import expect, sync_playwright
from test_mobile import browser_app
from test_security_recovery import message

pytestmark=[pytest.mark.e2e,pytest.mark.security,pytest.mark.mobile]
SIZES=[(320,720),(360,800),(375,812),(390,844),(414,896),(430,932),(1440,900)]


@pytest.mark.parametrize('width,height',SIZES)
def test_password_reset_and_verification(browser_app,width,height):
    browser,url,work=browser_app
    context=browser.new_context(viewport={'width':width,'height':height});page=context.new_page()
    email=uuid4().hex+'@example.test'
    try:
        registered=context.request.post(url+'/v1/auth/register',data={'merchant_name':'Synthetic recovery','email':email,'password':'synthetic-recovery-password'}).json()
        auth={'Authorization':'Bearer '+registered['access_token']}
        page.goto(url+'/access?screen=recovery-info')
        language=['en','tl','mix'][[w for w,h in SIZES].index(width)%3]
        page.get_by_label('Message Language',exact=True).select_option(language)
        page.get_by_label('Email Address',exact=True).fill(email)
        page.get_by_role('button',name='Request Password Reset',exact=True).click()
        expect(page.locator('#authmsg')).to_contain_text({'en':'If eligible','tl':'Kung maaari','mix':'Kung eligible'}[language])
        token=message(work/'fake-mail','password_reset')
        page.goto(url+'/access#password_reset='+token)
        expect(page.locator('#access-title')).to_have_text('Choose A New Password')
        assert '#' not in page.url
        assert page.locator('body').inner_text().find(token)==-1
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        artifacts=__import__('pathlib').Path('.artifacts/security-recovery');artifacts.mkdir(exist_ok=True,parents=True)
        page.screenshot(path=str(artifacts/('reset-'+str(width)+'.png')),full_page=True)
        page.get_by_label('New Password',exact=True).fill('changed-synthetic-password')
        page.get_by_label('Confirm Password',exact=True).fill('changed-synthetic-password')
        page.get_by_role('button',name='Change Password',exact=True).focus()
        page.keyboard.press('Enter')
        expect(page.locator('#authmsg')).to_contain_text({'en':'Password changed','tl':'Napalitan','mix':'Changed na'}[language])
        assert context.request.get(url+'/v1/me',headers=auth).status==401
        logged=context.request.post(url+'/v1/auth/login',data={'email':email,'password':'changed-synthetic-password'}).json()
        newauth={'Authorization':'Bearer '+logged['access_token']}
        assert context.request.post(url+'/v1/auth/email-verification',headers=newauth,data={}).status==202
        verification=message(work/'fake-mail','verify_email')
        page.goto(url+'/access#verify_email='+verification)
        page.get_by_role('button',name='Confirm Email',exact=True).click()
        expect(page.locator('#authmsg')).to_contain_text({'en':'Email verified','tl':'Nakumpirma','mix':'Verified na'}[language])
        assert '#' not in page.url
        assert context.request.get(url+'/v1/auth/email-verification',headers=newauth).json()['email_verified']
    finally:context.close()


def test_native_browser_zoom_recovery(browser_app,tmp_path):
    browser,url,_=browser_app
    __import__('pathlib').Path('.artifacts/security-recovery').mkdir(parents=True,exist_ok=True)
    extension=tmp_path/'zoom-extension';extension.mkdir()
    (extension/'manifest.json').write_text(json.dumps({'manifest_version':3,'name':'Disposable zoom acceptance','version':'1.0',
        'permissions':['tabs'],'background':{'service_worker':'worker.js'}}))
    (extension/'worker.js').write_text('chrome.runtime.onInstalled.addListener(()=>{});')
    context=browser.browser_type.launch_persistent_context(str(tmp_path/'profile'),channel='chromium',headless=True,
        args=['--disable-extensions-except='+str(extension),'--load-extension='+str(extension)],viewport={'width':1440,'height':900})
    try:
        worker=context.service_workers[0] if context.service_workers else context.wait_for_event('serviceworker')
        page=context.pages[0];page.goto(url+'/access?screen=recovery-info')
        base=page.evaluate('devicePixelRatio');observations=[]
        account=context.request.post(url+'/v1/auth/register',data={'merchant_name':'Synthetic zoom','email':uuid4().hex+'@example.test','password':'synthetic-zoom-password'}).json()
        token=account['access_token']
        routes=['/access?screen=recovery-info','/access#password_reset='+'a'*43,'/access#verify_email='+'a'*43,'/access?screen=enroll','/security','/privacy','/identity','/disputes','/payments']
        for route in routes:
            page.goto(url+'/access')
            page.evaluate('(token)=>localStorage.setItem("veltra_token",token)',token)
            if route=='/access?screen=recovery-info':page.evaluate('localStorage.removeItem("veltra_token")')
            page.goto(url+route)
            if '#password_reset=' in route:expect(page.locator('#access-title')).to_have_text('Choose A New Password')
            if '#verify_email=' in route:expect(page.locator('#access-title')).to_have_text('Verify Your Email')
            if 'screen=recovery-info' in route:expect(page.locator('#access-title')).to_have_text('Account Recovery')
            if 'screen=enroll' in route:expect(page.locator('#access-title')).to_have_text('Set Up MFA')
            if route in ['/security','/privacy','/identity','/disputes','/payments']:
                expect(page.locator('#loading')).to_be_hidden()
            for zoom in (1,2,4):
                worker.evaluate('async ({origin,zoom})=>{const tabs=await chrome.tabs.query({});const tab=tabs.find(t=>t.url.startsWith(origin));await chrome.tabs.setZoom(tab.id,zoom);}',{'origin':url,'zoom':zoom})
                page.wait_for_function('(expected)=>Math.abs(devicePixelRatio-expected)<.02',arg=base*zoom)
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),(route,zoom)
                view=route.split('#')[0]+('#password_reset' if '#password_reset=' in route else '#verify_email' if '#verify_email=' in route else '')
                safe=view.replace('/','_').replace('?','_').replace('=','_').replace('#','_')
                page.screenshot(path=str(__import__('pathlib').Path('.artifacts/security-recovery')/(safe+'-'+str(zoom)+'.png')),full_page=False)
                observations.append({'route':view,'zoom':zoom,'devicePixelRatio':page.evaluate('devicePixelRatio'),'layout_width':page.evaluate('innerWidth')})
        artifact=__import__('pathlib').Path('.artifacts/security-recovery');artifact.mkdir(exist_ok=True,parents=True)
        (artifact/'native-zoom.json').write_text(json.dumps(observations,indent=2))
    finally:context.close()

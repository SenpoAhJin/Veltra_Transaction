"""Real account journeys use disposable merchants and existing MFA enforcement."""
import hashlib
import sqlite3
import time
from pathlib import Path
from uuid import uuid4
import pytest
from playwright.sync_api import expect
from test_mobile import browser_app
from backend.security_api import totp

pytestmark = [pytest.mark.mobile, pytest.mark.e2e, pytest.mark.security]
PASSWORD = 'synthetic-access-password'
ARTIFACTS = Path(__file__).resolve().parents[1]/'.artifacts/access-browser'


def register(page, url, email):
    page.goto(url+'/access')
    page.get_by_role('button',name='Create Account',exact=True).click()
    page.get_by_label('Business Name',exact=True).fill('Synthetic Access Merchant')
    page.get_by_label('Work Email Address',exact=True).fill(email)
    page.get_by_label('Password',exact=True).fill(PASSWORD)
    page.get_by_label('Confirm Password',exact=True).fill(PASSWORD)
    page.get_by_role('button',name='Create Account',exact=True).click()
    expect(page.locator('#access-title')).to_have_text('Welcome To Your Workspace')


def login(page, email):
    page.get_by_label('Email Address',exact=True).fill(email)
    page.get_by_label('Password',exact=True).fill(PASSWORD)
    page.get_by_role('button',name='Sign In',exact=True).click()


@pytest.mark.parametrize('width,height',[(320,720),(360,800),(375,812),(390,844),(414,896),(430,932),(1440,900)])
def test_clean_registration_onboarding_logout_and_login(browser_app,width,height):
    browser,url,_=browser_app
    context=browser.new_context(viewport={'width':width,'height':height})
    page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    email='access-'+uuid4().hex+'@example.test'
    try:
        page.goto(url+'/access')
        assert page.locator('#sidebar').count()==0
        page.get_by_role('button',name='Sign In',exact=True).click()
        assert page.locator('#merchant,#otp').count()==0
        page.get_by_label('Password',exact=True).fill(PASSWORD)
        page.get_by_role('button',name='Show Password',exact=True).click()
        expect(page.locator('#password')).to_have_attribute('type','text')
        page.get_by_role('button',name='Hide Password',exact=True).click()
        ARTIFACTS.mkdir(parents=True,exist_ok=True)
        # Never capture credentials or MFA material.
        page.locator('#password').fill('')
        page.screenshot(path=str(ARTIFACTS/f'signin-{width}.png'),full_page=True)
        page.get_by_role('button',name='Create An Account',exact=True).click()
        page.evaluate('window.scrollTo(0,0)')
        assert page.locator('.access-brand').is_visible()
        page.screenshot(path=str(ARTIFACTS/f'register-{width}.png'),full_page=True)
        page.get_by_label('Business Name',exact=True).fill('Synthetic Access Merchant')
        page.get_by_label('Work Email Address',exact=True).fill(email)
        page.get_by_label('Password',exact=True).fill(PASSWORD)
        page.get_by_label('Confirm Password',exact=True).fill('different-password')
        page.get_by_role('button',name='Create Account',exact=True).click()
        expect(page.locator('#authmsg')).to_contain_text('do not match')
        assert page.evaluate("localStorage.getItem('veltra_token')") is None
        page.get_by_label('Confirm Password',exact=True).fill(PASSWORD)
        page.get_by_role('button',name='Create Account',exact=True).click()
        page.get_by_role('button',name='Confirm And Continue',exact=True).click()
        page.reload()
        expect(page.locator('#access-content')).to_contain_text('Explore The Sandbox')
        page.get_by_role('button',name='Continue To Account Security',exact=True).click()
        page.get_by_role('button',name='Continue Without MFA Setup',exact=True).click()
        page.get_by_role('button',name='Continue To Workspace',exact=True).click()
        expect(page.locator('#app')).to_be_visible()
        expect(page.locator('#merchant-name')).to_have_text('Synthetic Access Merchant')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        token=page.evaluate("localStorage.getItem('veltra_token')")
        if width<768:page.get_by_role('button',name='Menu',exact=True).click()
        page.get_by_role('button',name='Sign Out',exact=True).click()
        expect(page.locator('#access-title')).to_have_text('Sign In To Veltra')
        assert context.request.get(url+'/v1/me',headers={'Authorization':'Bearer '+token}).status==401
        login(page,email)
        expect(page.locator('#app')).to_be_visible()
        page.reload();expect(page.locator('#app')).to_be_visible()
        assert not errors,errors
    finally:context.close()


def test_browser_mfa_invalid_replay_recovery_expiry_and_duplicate_email(browser_app):
    browser,url,work=browser_app
    context=browser.new_context(viewport={'width':390,'height':844});page=context.new_page()
    email='mfa-'+uuid4().hex+'@example.test'
    try:
        register(page,url,email)
        page.get_by_role('button',name='Skip For Now',exact=True).click()
        expect(page.locator('#app')).to_be_visible()
        page.goto(url+'/access?screen=enroll')
        page.get_by_label('Current Password',exact=True).fill(PASSWORD)
        page.get_by_role('button',name='Start MFA Setup',exact=True).click()
        secret=page.locator('#enrollment-secret').inner_text()
        codes=page.locator('#recovery-codes').inner_text().splitlines()
        with page.expect_download() as download:
            page.get_by_role('button',name='Save Recovery Codes',exact=True).click()
        assert download.value.suggested_filename=='veltra-mfa-recovery-codes.txt'
        used=totp(secret,int(time.time())//30)
        page.get_by_label('Authenticator Code',exact=True).fill(used)
        page.get_by_role('button',name='Enable MFA',exact=True).click()
        expect(page.locator('#access-title')).to_have_text('MFA Is Enabled')
        assert page.locator('#enrollment-secret,#recovery-codes').count()==0
        page.get_by_role('button',name='Continue',exact=True).click()
        expect(page.locator('#app')).to_be_visible()
        page.get_by_role('button',name='Menu',exact=True).click()
        page.get_by_role('button',name='Sign Out',exact=True).click()
        login(page,email)
        expect(page.locator('#access-title')).to_have_text('Verify Your Sign-In')
        assert page.locator('#password,#merchant').count()==0
        page.get_by_label('Authenticator Code',exact=True).fill('invalid')
        page.get_by_role('button',name='Verify Account',exact=True).click()
        expect(page.locator('#authmsg')).to_contain_text('invalid')
        page.get_by_label('Authenticator Code',exact=True).fill(used)
        page.get_by_role('button',name='Verify Account',exact=True).click()
        expect(page.locator('#authmsg')).to_contain_text('already been used')
        # A fresh future-window code remains within the existing server tolerance.
        fresh=totp(secret,int(time.time())//30+1)
        page.get_by_label('Authenticator Code',exact=True).fill(fresh)
        page.get_by_role('button',name='Verify Account',exact=True).click()
        expect(page.locator('#app')).to_be_visible()
        page.get_by_role('button',name='Menu',exact=True).click()
        page.get_by_role('button',name='Sign Out',exact=True).click()
        login(page,email)
        page.get_by_role('button',name='Use A Recovery Code',exact=True).click()
        page.get_by_label('Recovery Code',exact=True).fill(codes[0])
        page.get_by_role('button',name='Verify Account',exact=True).click()
        expect(page.locator('#app')).to_be_visible()
        token=page.evaluate("localStorage.getItem('veltra_token')")
        with sqlite3.connect(work/'browser.db') as db:
            db.execute('UPDATE sessions SET expires_at=? WHERE token_hash=?',('2000-01-01',hashlib.sha256(token.encode()).hexdigest()))
        page.reload()
        expect(page.locator('#access-title')).to_have_text('Sign In To Veltra')
        assert page.evaluate("localStorage.getItem('veltra_token')") is None
        login(page,email)
        page.get_by_role('button',name='Use A Recovery Code',exact=True).click()
        page.get_by_label('Recovery Code',exact=True).fill(codes[0])
        page.get_by_role('button',name='Verify Account',exact=True).click()
        expect(page.locator('#authmsg')).to_contain_text('invalid')
        page.get_by_role('button',name='Back To Sign In',exact=True).click()
        page.get_by_role('button',name='Create An Account',exact=True).click()
        page.get_by_label('Business Name',exact=True).fill('Duplicate Synthetic Merchant')
        page.get_by_label('Work Email Address',exact=True).fill(email)
        page.get_by_label('Password',exact=True).fill(PASSWORD)
        page.get_by_label('Confirm Password',exact=True).fill(PASSWORD)
        page.get_by_role('button',name='Create Account',exact=True).click()
        expect(page.locator('#authmsg')).to_contain_text('Try signing in')
    finally:context.close()


def test_signin_error_feedback_preserves_inputs_and_rejects_internal_text(browser_app):
    browser,url,_=browser_app
    context=browser.new_context(viewport={'width':390,'height':844});page=context.new_page()
    try:
        page.goto(url+'/access?screen=signin')
        page.route('**/v1/auth/login',lambda route:route.fulfill(status=429,headers={'Retry-After':'60'},json={'detail':'Throttled'}))
        login(page,'synthetic@example.test')
        expect(page.locator('#authmsg')).to_contain_text('retry in 60 seconds')
        expect(page.locator('#email')).to_have_value('synthetic@example.test')
        expect(page.locator('#password')).to_have_value(PASSWORD)
        expect(page.get_by_role('button',name='Sign In',exact=True)).to_be_enabled()
        page.unroute('**/v1/auth/login')
        page.route('**/v1/auth/login',lambda route:route.fulfill(status=500,json={'detail':'SELECT secret FROM internal_database'}))
        page.get_by_role('button',name='Sign In',exact=True).click()
        expect(page.locator('#authmsg')).to_contain_text('temporarily unavailable')
        assert 'internal_database' not in page.locator('#auth').inner_text()
        page.unroute('**/v1/auth/login')
        page.route('**/v1/auth/login',lambda route:route.abort())
        page.get_by_role('button',name='Sign In',exact=True).click()
        expect(page.locator('#authmsg')).to_contain_text('connection')
        assert page.locator('#otp').count()==0
        page.get_by_role('button',name='Account Recovery',exact=True).click()
        expect(page.locator('#access-content')).to_contain_text('Email password reset is unavailable')
        assert page.get_by_role('button',name='Forgot Password',exact=True).count()==0
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    finally:context.close()


def test_logout_failure_cross_tab_revocation_and_history(browser_app):
    browser,url,_=browser_app
    context=browser.new_context();page=context.new_page()
    try:
        register(page,url,uuid4().hex+'@example.test')
        page.get_by_role('button',name='Skip For Now',exact=True).click()
        expect(page.locator('#app')).to_be_visible()
        other=context.new_page();other.goto(url)
        expect(other.locator('#app')).to_be_visible()
        other.goto(url+'/payments')
        expect(other.locator('#app')).to_be_visible()
        token=page.evaluate("localStorage.getItem('veltra_token')")
        page.route('**/v1/auth/logout',lambda route:route.fulfill(status=503,json={'detail':'Synthetic logout unavailable'}))
        page.get_by_role('button',name='Sign Out',exact=True).click()
        expect(page.locator('#error')).to_be_visible()
        assert page.evaluate("localStorage.getItem('veltra_token')")==token
        assert context.request.get(url+'/v1/me',headers={'Authorization':'Bearer '+token}).status==200
        page.unroute('**/v1/auth/logout')
        page.get_by_role('button',name='Sign Out',exact=True).click()
        expect(page.locator('#access-title')).to_have_text('Sign In To Veltra')
        expect(other.locator('#access-title')).to_have_text('Sign In To Veltra')
        other.go_back()
        expect(other.locator('#access-title')).to_have_text('Sign In To Veltra')
        assert other.locator('#app').count()==0
    finally:context.close()


@pytest.mark.parametrize('route',['/','/customers'])
def test_initial_session_service_failure_has_visible_retry_form(browser_app,route):
    browser,url,_=browser_app
    context=browser.new_context();page=context.new_page()
    try:
        register(page,url,uuid4().hex+'@example.test')
        page.get_by_role('button',name='Skip For Now',exact=True).click()
        expect(page.locator('#app')).to_be_visible()
        page.route('**/v1/me',lambda request:request.fulfill(status=503,json={'detail':'Synthetic outage'}))
        page.goto(url+route)
        expect(page.locator('#access-title')).to_have_text('Sign In To Veltra')
        expect(page.locator('#authmsg')).to_contain_text('temporarily unavailable')
        expect(page.get_by_role('button',name='Sign In',exact=True)).to_be_enabled()
        assert page.locator('#sidebar').count()==0
    finally:context.close()

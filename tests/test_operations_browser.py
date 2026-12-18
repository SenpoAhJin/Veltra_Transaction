import re
"""Actual API-backed operations acceptance in isolated Chromium and SQLite."""
import json
import sqlite3
import time
from pathlib import Path
from uuid import uuid4

import pytest
from playwright.sync_api import expect
from test_mobile import browser_app, sign_in
from backend.security_api import totp

pytestmark = [pytest.mark.mobile, pytest.mark.e2e]
ROUTES = ('customers', 'disputes', 'reconcile', 'risk', 'insights', 'developers', 'billing', 'identity', 'connect', 'automate', 'administration', 'privacy', 'security')


@pytest.mark.parametrize('width,height', [(320,720),(360,800),(375,812),(390,844),(414,896),(430,932),(1440,900)])
def test_operations_responsive_authenticated_and_empty_states(browser_app, width, height):
    browser,url,work=browser_app
    context=browser.new_context(viewport={'width':width,'height':height},is_mobile=width<768,has_touch=width<768)
    page=context.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
    try:
        sign_in(page,url)
        for route in ROUTES:
            page.goto(url+'/'+route)
            expect(page.locator('#loading')).to_be_hidden()
            expect(page.locator('#error')).to_be_hidden()
            expect(page.locator('#content')).not_to_be_empty()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'),route
            if width<768:
                page.get_by_role('button',name='Menu',exact=True).click()
                expect(page.locator('#sidebar')).to_be_visible()
                page.keyboard.press('Escape')
                expect(page.locator('#sidebar')).to_be_hidden()
            if width in (390,1440):
                target=Path(__file__).resolve().parents[1]/'.artifacts/operations-browser'
                target.mkdir(parents=True,exist_ok=True)
                page.screenshot(path=str(target/f'{route}-{width}.png'),full_page=True)
        assert not errors,errors
    finally:context.close()


def test_operations_real_mutations_evidence_and_isolation(browser_app):
    browser,url,_=browser_app;context=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    page=context.new_page();page.on('dialog',lambda dialog:dialog.accept())
    try:
        sign_in(page,url)
        token=page.evaluate("localStorage.getItem('veltra_token')")
        headers={'Authorization':'Bearer '+token}
        def post(path,payload,key=None):
            response=context.request.post(url+path,headers={**headers,**({'Idempotency-Key':key} if key else {})},data=payload)
            assert response.ok,response.text();return response.json()
        page.goto(url+'/customers')
        page.get_by_label('Customer Name').fill('<img src=x onerror=alert(1)>')
        page.get_by_label('Email',exact=True).fill('synthetic@example.test')
        page.get_by_role('button',name='Create Customer',exact=True).click()
        expect(page.locator('.ops-record')).to_contain_text('<img src=x onerror=alert(1)>')
        assert page.locator('#content img').count()==0
        customer=context.request.get(url+'/v1/customers',headers=headers).json()[0]
        page.get_by_role('button',name='View Details',exact=True).click()
        expect(page.get_by_role('link',name='Ask Veltra About This Record',exact=True)).to_have_attribute('href','/ask?type=customer&record='+customer['id'])
        explanation=context.request.post(url+'/v1/intelligence/ask',headers=headers,data={'question':'Explain this record','context':{'type':'customer','id':customer['id']}})
        assert explanation.ok,explanation.text()
        page.get_by_role('button',name='Close',exact=True).click()
        payment=post('/v1/payment_intents',{'amount':10000,'customer_id':customer['id'],'description':'Synthetic operations acceptance'},str(uuid4()))
        post('/v1/payment_intents/'+payment['id']+'/confirm',{'payment_token':'tok_success'})
        page.goto(url+'/disputes')
        for _ in range(2):page.get_by_role('button',name='Next',exact=True).click()
        page.get_by_label('Dispute Reason').select_option('unrecognized')
        page.get_by_role('button',name='Next',exact=True).click()
        page.get_by_label('Dispute Amount (PHP)').fill('10.00')
        for _ in range(2):page.get_by_role('button',name='Next',exact=True).click()
        page.get_by_role('button',name='Create Dispute',exact=True).click()
        page.get_by_role('button',name='Review Case',exact=True).click()
        page.get_by_label('Evidence Type',exact=True).fill('synthetic_receipt')
        page.get_by_label('Evidence Description').fill('Synthetic receipt retained')
        page.get_by_role('button',name='Add Evidence',exact=True).click()
        expect(page.locator('#detail-dialog')).not_to_be_visible()
        page.get_by_role('button',name='Review Case',exact=True).click()
        expect(page.locator('#detail-content')).to_contain_text('Synthetic receipt retained')
        page.get_by_role('button',name='Close',exact=True).click()
        page.goto(url+'/reconcile')
        page.get_by_text('Developer JSON Import',exact=True).click()
        page.get_by_label('Unique Source ID').fill('syn_batch_'+uuid4().hex)
        page.get_by_label('Settlement Rows (JSON)').fill(json.dumps([
            {'external_id':'match','payment_intent_id':payment['id'],'amount':10000},
            {'external_id':'match','payment_intent_id':payment['id'],'amount':10000},
            {'external_id':'mismatch','payment_intent_id':payment['id'],'amount':9000},
            {'external_id':'missing','payment_intent_id':str(uuid4()),'amount':100}]))
        page.get_by_role('button',name='Import Settlement Batch').click()
        page.get_by_role('button',name='Inspect Rows').click()
        for state in ('matched','missing','duplicate','mismatch'):expect(page.locator('#detail-content')).to_contain_text(state, ignore_case=True)
        expect(page.locator('#detail-content').get_by_role('link',name='View Recorded Payment',exact=True)).to_have_count(1)
        page.get_by_role('button',name='Close',exact=True).click()
        post('/v1/risk/rules',{'rule_key':'large','name':'Synthetic amount rule','rule_type':'amount_threshold','threshold':5000,'points':60})
        assessment=post('/v1/risk/assessments',{'payment_intent_id':payment['id']})
        page.goto(url+'/risk')
        expect(page.locator('#content')).to_contain_text('Policy Points: 60')
        page.get_by_role('button',name='Review',exact=True).click()
        page.get_by_label('Required Decision Note').fill('Reviewed synthetic evidence')
        page.get_by_role('button',name='Approve',exact=True).click()
        expect(page.locator('#detail-dialog')).not_to_be_visible()
        page.get_by_role('button',name='Build Payment Relationships').click()
        expect(page.locator('#content')).to_contain_text('Merchant-Scoped, Persisted Source Link(s)')
        expect(page.locator('#content')).to_contain_text('associates customer')
        page.goto(url+'/insights');page.get_by_role('button',name='Generate Scenario').click()
        page.get_by_role('button',name='Inspect Evidence').click()
        expect(page.locator('#detail-content')).to_contain_text(payment['id'])
        expect(page.locator('#detail-content')).to_contain_text('not a calibrated confidence interval')
        page.get_by_role('button',name='Close',exact=True).click()
        endpoint=post('/v1/webhook_endpoints',{'url':'http://127.0.0.1:9898/synthetic'})
        event=context.request.get(url+'/v1/events',headers=headers).json()[0]
        post('/v1/outbox/'+event['id']+'/deliver',{})
        page.goto(url+'/developers');page.get_by_role('button',name='Inspect Deliveries').click()
        expect(page.locator('#detail-content')).to_contain_text(event['id'][:16])
        assert endpoint['secret'] not in page.locator('body').inner_text()
        other=context.request.post(url+'/v1/auth/register',data={'merchant_name':'Other','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
        outsider={'Authorization':'Bearer '+other['access_token']}
        for path in ['/v1/disputes/'+context.request.get(url+'/v1/disputes',headers=headers).json()[0]['id'], '/v1/webhook_endpoints/'+endpoint['id']+'/deliveries']:
            assert context.request.get(url+path,headers=outsider).status==404
        assert context.request.get(url+'/v1/risk/assessments',headers=outsider).json()==[]
        assert assessment['review']['id']
    finally:context.close()


def test_operations_missing_expired_session_and_network_error(browser_app):
    browser,url,_=browser_app;context=browser.new_context();page=context.new_page()
    try:
        page.goto(url+'/customers');expect(page).to_have_url(url+'/access?screen=signin&next=%2Fcustomers')
        sign_in(page,url)
        page.route('**/v1/customers',lambda route:route.fulfill(status=503,json={'detail':'Synthetic service unavailable'}))
        page.goto(url+'/customers');expect(page.locator('#error')).to_have_text('Veltra is temporarily unavailable. Please try again shortly.')
        page.unroute('**/v1/customers');page.get_by_role('button',name='Refresh Records').click()
        expect(page.locator('#error')).to_be_hidden()
        page.route('**/v1/customers',lambda route:route.fulfill(status=200,json={'unsafe':'<img src=x onerror=alert(1)>'}))
        page.reload();expect(page.locator('#error')).to_contain_text('unexpected data format')
        assert page.locator('#content img').count()==0
        page.unroute('**/v1/customers')
        page.evaluate("localStorage.setItem('veltra_token','expired')")
        page.reload();expect(page).to_have_url(url+'/access?screen=signin&next=%2Fcustomers')
    finally:context.close()


def test_billing_creation_retry_cancellation_and_uncertain_response(browser_app):
    browser,url,_=browser_app;context=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    page=context.new_page();page.on('dialog',lambda dialog:dialog.accept())
    try:
        sign_in(page,url)
        token=page.evaluate("localStorage.getItem('veltra_token')");headers={'Authorization':'Bearer '+token}
        customer=context.request.post(url+'/v1/customers',headers=headers,data={'name':'Synthetic billing','email':'billing@example.test'}).json()
        page.goto(url+'/billing')
        page.get_by_label('Product Name',exact=True).fill('Synthetic monthly')
        page.get_by_label('Price (PHP)').fill('125.00')
        page.get_by_label('Billing Interval').select_option('monthly')
        page.get_by_role('button',name='Create Product And Price',exact=True).click()
        expect(page.get_by_label('Recurring Price').locator('option')).to_have_count(1)
        page.get_by_label('Payment Scenario').select_option('tok_declined')
        page.get_by_role('button',name='Create Subscription',exact=True).click()
        expect(page.get_by_role('button',name='Use Success On Next Retry')).to_be_visible()
        page.get_by_role('button',name='Use Success On Next Retry').click()
        page.get_by_label('Advance Days').fill('3')
        page.get_by_role('button',name='Advance Clock',exact=True).click()
        expect(page.locator('#content')).to_contain_text('Paid')
        # Both refreshes read the real backend; overlapping snapshots must not append twice.
        page.evaluate("""()=>{const original=window.fetch;window.subscriptionReads=0;window.fetch=async(...args)=>{const response=await original(...args);if(String(args[0])==='/v1/subscriptions'){await new Promise(resolve=>setTimeout(resolve,50));window.subscriptionReads++;}return response;};document.getElementById('refresh').click();document.getElementById('refresh').click();}""")
        page.wait_for_function('window.subscriptionReads===2')
        expect(page.get_by_role('button',name='Cancel At Period End',exact=True)).to_have_count(1)
        page.get_by_role('button',name='Cancel At Period End',exact=True).click()
        expect(page.locator('#content')).to_contain_text('Cancel At Period End: Yes')
        page.get_by_role('button',name='Cancel Now',exact=True).click()
        expect(page.locator('#content')).to_contain_text('Canceled')
        page.get_by_label('Product Name',exact=True).fill('Synthetic one time')
        page.get_by_label('Price (PHP)').fill('25.00')
        page.get_by_role('button',name='Create Product And Price',exact=True).click()
        expect(page.get_by_label('Invoice Price').locator('option')).to_have_count(1)
        def lose_response(route):
            response=route.fetch();assert response.ok;route.abort('failed')
        page.route('**/v1/invoices',lose_response,times=1)
        page.get_by_role('button',name='Create Invoice',exact=True).click()
        expect(page.locator('.ops-feedback').filter(has_text='Could not reach Veltra')).to_be_visible()
        before=context.request.get(url+'/v1/invoices',headers=headers).json()
        page.get_by_role('button',name='Create Invoice',exact=True).click()
        expect(page.locator('#loading')).to_be_hidden()
        after=context.request.get(url+'/v1/invoices',headers=headers).json()
        assert len(before)==len(after)
        page.get_by_role('button',name='Simulate Invoice Success',exact=True).click()
        expect(page.get_by_role('button',name='Simulate Invoice Success',exact=True)).to_have_count(0)
        with page.expect_download() as download:page.get_by_role('button',name='Download Invoice CSV').first.click()
        assert '2500' in Path(download.value.path()).read_text()
        page.get_by_role('button',name='Invoice Details',exact=True).first.click()
        expect(page.get_by_role('heading',name='Invoice Items',exact=True)).to_be_visible()
        assert not re.search(r'[a-f0-9]{8}-[a-f0-9-]{27,}',page.locator('#detail-content').inner_text())
        assert customer['id']
    finally:context.close()


def test_identity_submission_restriction_history_and_reviewer_visibility(browser_app):
    browser,url,_=browser_app;context=browser.new_context(viewport={'width':390,'height':844})
    page=context.new_page()
    try:
        sign_in(page,url);page.on('dialog',lambda dialog:dialog.accept());page.goto(url+'/identity')
        expect(page.get_by_role('heading',name='Platform Review',exact=True)).to_have_count(0)
        for _ in range(5):page.get_by_role('button',name='Next',exact=True).click()
        page.get_by_role('button',name='Submit For Review',exact=True).click()
        expect(page.locator('#content')).to_contain_text('Test payment capture is temporarily restricted.')
        expect(page.locator('#content')).to_contain_text('Synthetic verification submitted')
        token=page.evaluate("localStorage.getItem('veltra_token')");headers={'Authorization':'Bearer '+token}
        payment=context.request.post(url+'/v1/payment_intents',headers={**headers,'Idempotency-Key':str(uuid4())},data={'amount':1000}).json()
        assert context.request.post(url+'/v1/payment_intents/'+payment['id']+'/confirm',headers=headers,data={'payment_token':'tok_success'}).status==403
        assert context.request.get(url+'/v1/admin/identity?purpose=sandbox_capture',headers=headers).status==403
    finally:context.close()


def test_connect_synthetic_onboarding_allocation_and_payout(browser_app):
    browser,url,_=browser_app;context=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    page=context.new_page();page.on('dialog',lambda dialog:dialog.accept('Synthetic references checked') if dialog.type=='prompt' else dialog.accept())
    try:
        sign_in(page,url)
        token=page.evaluate("localStorage.getItem('veltra_token')");headers={'Authorization':'Bearer '+token}
        payment=context.request.post(url+'/v1/payment_intents',headers={**headers,'Idempotency-Key':str(uuid4())},data={'amount':10000}).json()
        assert context.request.post(url+'/v1/payment_intents/'+payment['id']+'/confirm',headers=headers,data={'payment_token':'tok_success'}).ok
        page.goto(url+'/connect');page.get_by_text('Technical Seller Reference',exact=True).click();page.get_by_label('Synthetic Seller Reference').fill('syn_seller_browser')
        page.get_by_role('button',name='Create Connected Account',exact=True).click()
        page.get_by_role('button',name='Simulate Verification',exact=True).click()
        expect(page.get_by_label('Allocation Seller').locator('option')).to_have_count(1)
        page.get_by_label('Platform Fee (PHP)').fill('10.00')
        page.get_by_role('button',name='Record Balanced Allocation',exact=True).click()
        expect(page.locator('#content')).to_contain_text('Available ₱90.00')
        page.get_by_label('Payout Amount (PHP)').fill('50.00')
        page.get_by_role('button',name='Record Simulated Payout',exact=True).click()
        expect(page.locator('#content')).to_contain_text('Available ₱40.00')
        assert not re.search(r'[a-f0-9]{8}-[a-f0-9-]{27,}',page.locator('#content').inner_text())
        history=page.get_by_role('heading',name='Allocation And Audit History',exact=True).locator('..')
        assert payment['id'] in history.text_content()
        history.get_by_text('Technical Details',exact=True).first.click()
        assert payment['id'] in history.inner_text()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    finally:context.close()


def test_automate_policy_approval_and_kill_switch_browser(browser_app):
    browser,url,_=browser_app;context=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    page=context.new_page();page.on('dialog',lambda dialog:dialog.accept('Synthetic authorized browser decision') if dialog.type=='prompt' else dialog.accept())
    try:
        sign_in(page,url);page.goto(url+'/automate')
        page.get_by_text('Technical Rule Identifier',exact=True).click()
        page.get_by_label('Rule Key').fill('browser_scenario')
        page.get_by_label('Policy Reason').fill('Synthetic policy for browser acceptance')
        page.get_by_role('button',name='Save Policy Version').click()
        expect(page.locator('#content')).to_contain_text('Successful Payment Scenario / Version 1')
        assert 'browser_scenario' in page.locator('.ops-technical pre').first.text_content()
        page.get_by_role('button',name='Resume Automation').click()
        expect(page.get_by_role('button',name='Stop All Automation')).to_be_visible()
        token=page.evaluate("localStorage.getItem('veltra_token')");headers={'Authorization':'Bearer '+token}
        payment=context.request.post(url+'/v1/payment_intents',headers={**headers,'Idempotency-Key':str(uuid4())},data={'amount':1000}).json()
        assert context.request.post(url+'/v1/payment_intents/'+payment['id']+'/confirm',headers=headers,data={'payment_token':'tok_success'}).ok
        page.get_by_role('button',name='Discover Eligible Events').click()
        page.get_by_role('button',name='Approve Execution').click()
        expect(page.locator('#content')).to_contain_text('Ready')
        assert not re.search(r'[a-f0-9]{8}-[a-f0-9-]{27,}',page.locator('#content').inner_text())
        page.get_by_role('button',name='Stop All Automation').click()
        expect(page.get_by_role('button',name='Resume Automation')).to_be_visible()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    finally:context.close()


def test_security_scoped_key_membership_and_privacy_browser(browser_app):
    browser,url,_=browser_app;context=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    page=context.new_page();page.on('dialog',lambda dialog:dialog.accept('Synthetic browser access review') if dialog.type=='prompt' else dialog.accept())
    try:
        sign_in(page,url);page.goto(url+'/security')
        assert not re.search(r'[a-f0-9]{8}-[a-f0-9-]{27,}',page.locator('#content').inner_text())
        page.get_by_label('Key Name',exact=True).fill('Synthetic browser key')
        page.get_by_label('Credential Scope').select_option('read:customers')
        page.get_by_role('button',name='Create Key',exact=True).click()
        page.get_by_label('Confirm Account Password',exact=True).fill('synthetic-password-123')
        page.get_by_role('button',name='Confirm Credential Change',exact=True).click()
        expect(page.locator('#detail-title')).to_have_text('Save New Key Once')
        expect(page.locator('#detail-content')).to_contain_text('vlk_')
        secret=page.locator('#detail-content dd').inner_text()
        assert context.request.get(url+'/v1/customers',headers={'Authorization':'Bearer '+secret}).ok
        assert context.request.get(url+'/v1/payment_intents',headers={'Authorization':'Bearer '+secret}).status==403
        page.get_by_role('button',name='Close',exact=True).click()
        assert secret not in page.locator('body').inner_text()
        page.get_by_label('Member Email').fill('member-'+uuid4().hex+'@example.test')
        page.get_by_label('Initial Member Password').fill('synthetic-member-password')
        page.get_by_label('Membership Reason').fill('Synthetic browser observer access')
        page.get_by_role('button',name='Add Member',exact=True).click()
        expect(page.get_by_role('button',name='Change Member Role',exact=True)).to_be_visible()
        page.get_by_role('button',name='Record Access Review',exact=True).click()
        expect(page.locator('#content')).to_contain_text('security.access_review')
        token=page.evaluate("localStorage.getItem('veltra_token')");headers={'Authorization':'Bearer '+token}
        customer=context.request.post(url+'/v1/customers',headers=headers,data={'name':'Synthetic private browser','email':'private-browser@example.test'}).json()
        page.goto(url+'/privacy');page.get_by_label('Privacy Action Reason').fill('Synthetic data portability acceptance')
        with page.expect_download() as download:page.get_by_role('button',name='Download Data Export').click()
        exported=Path(download.value.path()).read_text()
        assert customer['id'] in exported and secret not in exported
        page.get_by_role('button',name='Anonymize Contact').click()
        expect(page.locator('#content')).to_contain_text('Anonymized synthetic customer')
    finally:context.close()


def test_identity_reviewer_and_administrator_role_flows_browser(browser_app):
    browser,url,work=browser_app;context=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    page=context.new_page();page.on('dialog',lambda dialog:dialog.accept('Synthetic browser investigation') if dialog.type=='prompt' else dialog.accept())
    try:
        merchant=context.request.post(url+'/v1/auth/register',data={'merchant_name':'Synthetic admin browser target','email':uuid4().hex+'@example.test','password':'synthetic-password-123'}).json()
        auth={'Authorization':'Bearer '+merchant['access_token']}
        assert context.request.post(url+'/v1/identity/submit',headers=auth,data={'business_label':'syn_business_review_browser','individual_reference':'syn_person_browser','ownership_reference':'syn_owner_browser'}).ok
        sign_in(page,url)
        token=page.evaluate("localStorage.getItem('veltra_token')")
        me=context.request.get(url+'/v1/me',headers={'Authorization':'Bearer '+token}).json()
        def role(value):
            with sqlite3.connect(work/'browser.db') as db:db.execute('UPDATE users SET role=? WHERE merchant_id=?',(value,me['merchant_id']));db.commit()
        role('platform_reviewer');page.goto(url+'/identity')
        page.locator('.ops-record').filter(has_text='syn_business_review_browser').get_by_role('button',name='Inspect Verification Case').click()
        expect(page.locator('#detail-content')).to_contain_text(merchant['merchant_id'])
        page.get_by_role('button',name='Close',exact=True).click()
        page.get_by_label('Review Action').select_option('assign')
        page.get_by_label('Review Reason',exact=True).fill('Synthetic reviewer assignment')
        page.get_by_role('button',name='Record Review Decision').click()
        expect(page.locator('#content')).to_contain_text('Under Review')
        page.get_by_label('Merchant ID',exact=True).fill(merchant['merchant_id'])
        page.get_by_label('Review Action').select_option('request_information')
        page.get_by_label('Review Reason',exact=True).fill('Synthetic ownership requirement missing')
        page.get_by_label('Requested Requirement').select_option('synthetic_ownership')
        page.get_by_role('button',name='Record Review Decision').click()
        expect(page.locator('#content')).to_contain_text('Additional Information Required')
        assert context.request.get(url+'/v1/identity',headers=auth).json()['requirements']==['synthetic_ownership']
        role('platform_admin');page.goto(url+'/administration')
        expect(page.get_by_role('heading',name='Integration Status',exact=True)).to_be_visible()
        expect(page.locator('#content')).to_contain_text('No Providers Configured')
        expect(page.locator('#content')).to_contain_text('External Calls Disabled')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        target=Path(__file__).resolve().parents[1]/'.artifacts/integrations-browser'
        target.mkdir(parents=True,exist_ok=True)
        page.screenshot(path=str(target/'administration-390.png'),full_page=True)
        page.locator('.ops-record').filter(has_text='Synthetic admin browser target').get_by_role('button',name='Inspect Merchant').click()
        expect(page.locator('#detail-content')).to_contain_text(merchant['merchant_id'])
        page.get_by_label('Investigation Reason').fill('Synthetic browser investigation completed')
        page.get_by_role('button',name='Record Investigation',exact=True).click()
        expect(page.locator('#detail-content')).to_contain_text('Investigation Recorded.')
    finally:context.close()


def test_mfa_enrollment_and_recovery_login_browser(browser_app):
    browser,url,_=browser_app;context=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    page=context.new_page()
    try:
        sign_in(page,url);token=page.evaluate("localStorage.getItem('veltra_token')")
        headers={'Authorization':'Bearer '+token};email=context.request.get(url+'/v1/me',headers=headers).json()['email']
        page.goto(url+'/access?screen=enroll&next=/security')
        page.get_by_label('Current Password',exact=True).fill('synthetic-password-123')
        page.get_by_role('button',name='Start MFA Setup',exact=True).click()
        secret=page.locator('#enrollment-secret').inner_text()
        recovery=page.locator('#recovery-codes').text_content().splitlines()[0]
        page.get_by_label('Authenticator Code',exact=True).fill(totp(secret,int(time.time())//30))
        page.get_by_role('button',name='Enable MFA',exact=True).click()
        expect(page.locator('#access-title')).to_have_text('MFA Is Enabled')
        assert page.locator('#enrollment-secret').count()==0
        page.get_by_role('button',name='Continue',exact=True).click()
        expect(page.locator('#content')).to_contain_text('MFA is enabled.')
        assert context.request.post(url+'/v1/auth/logout',headers=headers,data={}).ok
        page.goto(url+'/security');expect(page).to_have_url(url+'/access?screen=signin&next=%2Fsecurity')
        page.locator('#email').fill(email);page.locator('#password').fill('synthetic-password-123')
        page.get_by_role('button',name='Sign In',exact=True).click()
        page.get_by_role('button',name='Use A Recovery Code',exact=True).click()
        page.locator('#otp').fill(recovery)
        page.get_by_role('button',name='Verify Account',exact=True).click()
        expect(page.locator('#content')).to_contain_text('MFA is enabled.')
    finally:context.close()

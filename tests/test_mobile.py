"""Real browser acceptance against an isolated, migrated local sandbox."""
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from uuid import uuid4

import httpx
from cryptography.fernet import Fernet
import pytest
from playwright.sync_api import sync_playwright, expect

pytestmark = [pytest.mark.mobile, pytest.mark.e2e]


@pytest.fixture(scope='module')
def browser_app(tmp_path_factory):
    root = Path(__file__).resolve().parents[1]
    work = tmp_path_factory.mktemp('browser')
    env = {**os.environ, 'DATABASE_URL': 'sqlite:///' + str(work / 'browser.db'), 'VELTRA_ENV': 'sandbox', 'VELTRA_FAKE_MAIL_DIR':str(work/'fake-mail'), 'VELTRA_MFA_ENCRYPTION_KEY':Fernet.generate_key().decode()}
    subprocess.run([sys.executable, '-m', 'alembic', 'upgrade', 'head'], cwd=root, env=env, check=True, capture_output=True)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
    url = f'http://127.0.0.1:{port}'
    with (work / 'server.log').open('w') as log:
        process = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'backend.app:app', '--host', '127.0.0.1', '--port', str(port)], cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        try:
            with httpx.Client(trust_env=False) as client:
                for _ in range(100):
                    try:
                        if client.get(url + '/health').status_code == 200: break
                    except httpx.HTTPError: pass
                    if process.poll() is not None: pytest.fail((work / 'server.log').read_text())
                    time.sleep(.1)
                else: pytest.fail('Browser sandbox did not become healthy')
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch()
                yield browser, url, work
                browser.close()
        finally:
            process.terminate(); process.wait(timeout=10)


def sign_in(page, url):
    page.goto(url)
    page.get_by_role('button', name='Create An Account', exact=True).click()
    page.locator('#merchant').fill('Synthetic browser merchant')
    page.locator('#email').fill(f'browser-{uuid4()}@example.test')
    page.locator('#password').fill('synthetic-password-123')
    page.locator('#confirm-password').fill('synthetic-password-123')
    page.get_by_role('button', name='Create Account', exact=True).click()
    page.get_by_role('button', name='Skip For Now', exact=True).click()
    expect(page.locator('#app')).to_be_visible()
    expect(page.locator('#loading')).to_be_hidden()


@pytest.mark.parametrize('width,height', [(320,720),(360,800),(375,812),(390,844),(414,896),(430,932),(1440,900)])
def test_responsive_navigation_payment_and_error_states(browser_app, width, height):
    browser, url, work = browser_app
    context = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=width < 768, has_touch=width < 768)
    page = context.new_page(); errors = []; page.on('pageerror', lambda error: errors.append(str(error)))
    try:
        sign_in(page, url)
        expect(page.locator('#volume')).to_contain_text('0.00')
        expect(page.locator('#empty')).to_be_hidden()
        page.get_by_text('View Recent Transactions', exact=True).click()
        expect(page.locator('#empty')).to_be_visible()
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=str(work / f'overview-{width}.png'), full_page=True)
        if width < 768:
            page.get_by_role('button', name='Menu', exact=True).click()
            expect(page.locator('#menu')).to_have_attribute('aria-expanded', 'true')
        page.locator('#sidebar').get_by_role('link', name='Payments', exact=True).click()
        expect(page.locator('#page-title')).to_have_text('Payments')
        expect(page.locator('#loading')).to_be_hidden()
        page.get_by_role('button', name='Run Sandbox Simulation', exact=True).click()
        page.locator('#amount').fill('125.00'); page.locator('#description').fill('<img src=x onerror=alert(1)>')
        page.locator('#scenario').select_option('tok_timeout')
        page.get_by_role('button', name='Create And Simulate Payment', exact=True).click()
        expect(page.locator('#detail')).to_contain_text('Processing')
        assert page.locator('#detail img').count() == 0
        page.on('dialog', lambda dialog: dialog.accept())
        page.get_by_role('button', name='Resolve As Succeeded', exact=True).click()
        expect(page.locator('#detail')).to_contain_text('Payment Successful')
        page.locator('#detail-dialog .close').click()
        expect(page.locator('#payments tr')).to_have_count(1)
        page.locator('#search').fill('not-a-payment')
        expect(page.locator('#empty')).to_have_text('No Payments Match These Filters.')
        page.locator('#search').fill('')
        with page.expect_download() as download:
            page.get_by_role('button', name='Export CSV', exact=True).click()
        assert '12500' in Path(download.value.path()).read_text()
        page.route('**/v1/payment_intents', lambda route: route.fulfill(status=503, json={'detail': 'Synthetic offline check'}))
        page.reload(); expect(page.locator('#error')).to_have_text('Veltra is temporarily unavailable. Please try again shortly.')
        expect(page.locator('#payments tr')).to_have_count(0)
        page.unroute('**/v1/payment_intents'); page.get_by_role('button', name='Retry Loading').click()
        expect(page.locator('#payments tr')).to_have_count(1)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=str(work / f'payments-{width}.png'), full_page=True)
        assert not errors, errors
    finally:
        context.close()


def test_uncertain_creation_reuses_idempotency_key(browser_app):
    browser, url, _ = browser_app
    context = browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    page = context.new_page()
    try:
        sign_in(page, url)
        page.locator('#new-payment').click()
        page.locator('#amount').fill('100.00'); page.locator('#description').fill('Replay check')
        requests = []

        def lose_response(route):
            if route.request.method == 'POST':
                requests.append(route.request.headers['idempotency-key'])
                # Commit the actual API request, then lose its response in transit.
                assert route.fetch().status == 201
                route.abort('failed')
            else:
                route.continue_()

        page.route('**/v1/payment_intents', lose_response)
        page.locator('#create-submit').click()
        expect(page.locator('#create-msg')).to_contain_text('fetch', ignore_case=True)
        page.unroute('**/v1/payment_intents', lose_response)
        page.on('request', lambda request: requests.append(request.headers['idempotency-key']) if request.method == 'POST' and request.url.endswith('/v1/payment_intents') else None)
        page.locator('#create-submit').click()
        expect(page.locator('#detail')).to_contain_text('Payment Successful')
        assert len(requests) == 2 and requests[0] == requests[1]
        assert page.evaluate("fetch('/v1/payment_intents',{headers:{Authorization:'Bearer '+localStorage.getItem('veltra_token')}}).then(r=>r.json()).then(p=>p.length)") == 1
    finally:
        context.close()


@pytest.mark.parametrize('width,height', [(320,720),(360,800),(375,812),(390,844),(414,896),(430,932)])
@pytest.mark.parametrize('outcome,status', [('tok_success', 'succeeded'), ('tok_declined', 'failed')])
def test_hosted_checkout_receipt_replay_and_mobile_layout(browser_app, outcome, status, width, height):
    browser, url, work = browser_app
    context = browser.new_context(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True)
    page = context.new_page()
    try:
        account = context.request.post(url + '/v1/auth/register', data={'merchant_name': 'Synthetic Checkout Merchant <safe>',
            'email': f'checkout-{uuid4()}@example.test', 'password': 'synthetic-password-123'}).json()
        link = context.request.post(url + '/v1/payment_links', headers={'Authorization': 'Bearer ' + account['access_token']},
            data={'amount': 245000, 'description': '<img src=x> Synthetic checkout'}).json()
        page.goto(url + link['url'])
        expect(page.locator('.summary h2')).to_have_text('Synthetic Checkout Merchant <safe>')
        assert page.locator('.summary img').count() == 0
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        page.screenshot(path=str(work / f'checkout-{status}-{width}.png'), full_page=True)
        page.locator('#checkout-scenario').select_option(outcome)
        with page.expect_response('**/pay') as response:
            page.locator('#checkout-submit').click()
        payment_id = response.value.json()['id']
        expect(page.locator('#checkout-result')).to_contain_text('Payment Successful' if status=='succeeded' else 'Payment Could Not Be Completed')
        expect(page.locator('#checkout-submit')).to_be_disabled()
        page.reload()
        expect(page.locator('#checkout-submit')).to_be_disabled()
        if status == 'succeeded':
            expect(page.locator('#checkout-result')).to_contain_text('Payment Successful')
        else:
            expect(page.locator('#checkout-result')).to_contain_text('Payment Could Not Be Completed')
        assert context.request.get(url + '/v1/payment_intents', headers={'Authorization': 'Bearer ' + account['access_token']}).json()[0]['id'] == payment_id
    finally:
        context.close()

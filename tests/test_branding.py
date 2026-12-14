"""Brand presentation must preserve financial and identity values."""
import pytest
from playwright.sync_api import expect
from test_mobile import browser_app, sign_in

@pytest.mark.parametrize('width', [320, 390, 1440])
def test_brand_titles_statuses_and_stored_names(browser_app, width):
    browser, url, work = browser_app
    context = browser.new_context(viewport={'width': width, 'height': 900})
    page = context.new_page()
    try:
        sign_in(page, url)
        assert page.locator('.brand').inner_text() == 'Veltra'
        if width < 768:
            page.get_by_role('button', name='Menu', exact=True).click()
            expect(page.locator('#sidebar')).to_be_visible()
            assert page.locator('#sidebar').bounding_box()['y'] >= page.locator('header').bounding_box()['height']
            page.keyboard.press('Escape')
        titles = {'/': 'Overview', '/payments': 'Payments', '/ask': 'Ask Veltra',
                  '/connect': 'Connect', '/reconcile': 'Reconciliation',
                  '/identity': 'Identity Verification', '/security': 'Security Settings',
                  '/developers': 'Developers', '/administration': 'Administration',
                  '/privacy': 'Privacy', '/billing': 'Billing', '/risk': 'Risk & Graph',
                  '/insights': 'Financial Insights', '/automate': 'Automate'}
        for route, title in titles.items():
            page.goto(url + route)
            expect(page).to_have_title('Veltra \u00b7 ' + title)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), route
        for raw, label in [('requires_action', 'Requires Action'), ('pending_review', 'Pending Review'),
                           ('payment_failed', 'Payment Failed'), ('in_progress', 'In Progress'),
                           ('additional_information_required', 'Additional Information Required')]:
            assert page.evaluate('(s) => VeltraBrand.status(s)', raw) == label
        assert page.evaluate('(s) => VeltraBrand.status(s)', 'mfa_required') == 'MFA Required'
        # Only the display formatter touches status text; source objects stay intact.
        assert page.evaluate("""() => {const row={status:'pending_review',merchant_name:'Context_Sample',amount:5000};
            VeltraBrand.status(row.status); return row;}""") == {
                'status': 'pending_review', 'merchant_name': 'Context_Sample', 'amount': 5000}
        page.goto(url)
        expect(page.locator('#loading')).to_be_hidden()
        expect(page.locator('#volume')).to_contain_text('0.00')
        page.screenshot(path=str(work / f'branding-{width}.png'), full_page=True)
    finally:
        context.close()

@pytest.mark.parametrize('command', ['veltra', 'Veltra', 'VELTRA', 'VeLtRa'])
def test_windows_cli_brand_case_preserves_arguments(command):
    import subprocess
    import os
    if os.name != 'nt':
        # Unix command lookup is case sensitive; Windows launcher coverage runs locally.
        from veltra.cli import _normalize
        assert _normalize([command, 'status']) == ['veltra', 'status']
        return
    result = subprocess.run(['cmd', '/c', command, '--help'], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    from veltra.cli import _normalize
    assert _normalize([command, 'config', 'set-project', 'Context_Sample'])[-1] == 'Context_Sample'


def test_branding_preserves_merchant_name_minor_units_and_checkout(browser_app):
    from uuid import uuid4
    browser, url, _ = browser_app
    context = browser.new_context(viewport={'width': 390, 'height': 844})
    page = context.new_page()
    try:
        account = context.request.post(url + '/v1/auth/register', data={
            'merchant_name': 'Context_Sample', 'email': f'brand-{uuid4()}@example.test',
            'password': 'synthetic-password-123'}).json()
        headers = {'Authorization': 'Bearer ' + account['access_token']}
        payment = context.request.post(url + '/v1/payment_intents', headers={
            **headers, 'Idempotency-Key': str(uuid4())}, data={'amount': 5000}).json()
        context.request.post(url + '/v1/payment_intents/' + payment['id'] + '/confirm',
                             headers=headers, data={'payment_token': 'tok_success'})
        page.goto(url)
        page.evaluate('(t) => localStorage.setItem("veltra_token", t)', account['access_token'])
        page.goto(url + '/payments')
        expect(page.locator('#loading')).to_be_hidden()
        expect(page.locator('#merchant-name')).to_have_text('Context_Sample')
        expect(page.locator('#payments')).to_contain_text('Succeeded')
        expect(page.locator('#payments')).to_contain_text('50.00')
        row = context.request.get(url + '/v1/payment_intents/' + payment['id'], headers=headers).json()
        assert row['status'] == 'succeeded' and row['amount'] == 5000
        link = context.request.post(url + '/v1/payment_links', headers=headers,
                                    data={'amount': 5000}).json()
        page.goto(url + link['url'])
        expect(page).to_have_title('Veltra \u00b7 Hosted Checkout')
        expect(page.locator('.brand')).to_have_text('Veltra')
        expect(page.locator('.summary h2')).to_have_text('Context_Sample')
        expect(page.locator('#checkout-amount')).to_contain_text('50.00')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert page.locator('img').evaluate_all('(images) => images.every(i => i.complete && i.naturalWidth > 0)')
    finally:
        context.close()

"""Persisted next-cycle change through the actual mobile merchant UI."""
from pathlib import Path
import re
from uuid import uuid4
import pytest
from playwright.sync_api import expect
from test_mobile import browser_app, sign_in

pytestmark = [pytest.mark.mobile, pytest.mark.e2e, pytest.mark.financial]


def test_next_cycle_change_mobile(browser_app):
    browser, url, _ = browser_app
    context = browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    try:
        sign_in(page, url)
        headers = {'Authorization': 'Bearer ' + page.evaluate("localStorage.getItem('veltra_token')")}
        def post(path, body):
            response = context.request.post(url + '/v1/' + path,
                headers={**headers, 'Idempotency-Key': uuid4().hex}, data=body)
            assert response.ok, response.text()
            return response.json()
        customer = post('customers', {'email': 'next-cycle@example.test', 'name': 'Next Cycle Buyer'})
        product = post('products', {'name': 'Subscription service'})
        old = post('prices', {'product_id': product['id'], 'unit_amount': 3500, 'interval': 'monthly'})
        new = post('prices', {'product_id': product['id'], 'unit_amount': 9900, 'interval': 'monthly'})
        replacement = post('prices', {'product_id': product['id'], 'unit_amount': 12500, 'interval': 'monthly'})
        sub = post('subscriptions', {'customer_id': customer['id'], 'price_id': old['id'], 'payment_token': 'tok_success'})
        page.goto(url + '/billing')
        expect(page.locator('#loading')).to_be_hidden()
        page.get_by_label(re.compile('^Next-Cycle Price', re.I)).select_option(new['id'])
        page.get_by_role('button', name=re.compile('^Schedule Next-Cycle Change$', re.I)).click()
        expect(page.locator('#loading')).to_be_hidden()
        page.get_by_role('button', name='Renewal Preview And Change History', exact=True).click()
        expect(page.locator('#detail-dialog')).to_be_visible()
        expect(page.locator('#detail-content')).to_contain_text('99.00')
        expect(page.locator('#detail-content')).to_contain_text(re.compile('scheduled', re.I))
        page.locator('#close-detail').click()
        with page.expect_response(lambda response: response.url.endswith('/changes') and response.request.method == 'POST') as rejected:
            page.get_by_role('button', name=re.compile('^Schedule Next-Cycle Change$', re.I)).click()
        assert rejected.value.status == 409
        page.get_by_role('button', name='Cancel Scheduled Change', exact=True).click()
        expect(page.locator('#loading')).to_be_hidden()
        page.get_by_label(re.compile('^Next-Cycle Price', re.I)).select_option(replacement['id'])
        with page.expect_response(lambda response: response.url.endswith('/changes') and response.request.method == 'POST') as rescheduled:
            page.get_by_role('button', name=re.compile('^Schedule Next-Cycle Change$', re.I)).click()
        assert rescheduled.value.status == 201
        post('billing/clock/advance', {'days': 32})
        page.reload()
        expect(page.locator('#loading')).to_be_hidden()
        invoices = context.request.get(url + '/v1/invoices', headers=headers).json()
        assert sorted(i['total'] for i in invoices) == [3500, 12500]
        history = context.request.get(url + f"/v1/subscriptions/{sub['id']}/changes", headers=headers).json()
        assert len(history) == 2 and {row['status'] for row in history} == {'applied', 'canceled'}
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        assert not errors, errors
        target = Path(__file__).resolve().parents[1] / '.artifacts' / 'subscription-changes'
        target.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(target / 'billing-390.png'), full_page=True)
    finally:
        context.close()

"""Actual mobile billing cancellation using persisted synthetic records."""
from uuid import uuid4
import re
from pathlib import Path
import pytest
from playwright.sync_api import expect
from test_mobile import browser_app, sign_in

pytestmark = [pytest.mark.mobile, pytest.mark.e2e, pytest.mark.financial]


def test_overdue_cancellation_from_billing_console(browser_app):
    browser, url, _ = browser_app
    context = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = context.new_page()
    page.on("dialog", lambda dialog: dialog.accept())
    try:
        sign_in(page, url)
        headers = {"Authorization": "Bearer " + page.evaluate("localStorage.getItem('veltra_token')")}

        def post(path, body):
            response = context.request.post(url + "/v1/" + path,
                                            headers={**headers, "Idempotency-Key": uuid4().hex}, data=body)
            assert response.ok, response.text()
            return response.json()

        customer = post("customers", {"email": "overdue@example.test", "name": "Overdue Buyer"})
        product = post("products", {"name": "Monthly sandbox service"})
        price = post("prices", {"product_id": product["id"], "unit_amount": 3500, "interval": "monthly"})
        sub = post("subscriptions", {"customer_id": customer["id"], "price_id": price["id"],
                                     "payment_token": "tok_declined"})
        page.goto(url + "/billing")
        expect(page.locator("#loading")).to_be_hidden()
        page.get_by_role("button", name=re.compile("^Cancel at period end$", re.I)).click()
        expect(page.locator("#content")).to_contain_text("Ends ")
        page.get_by_role("button", name=re.compile("^Use success on next retry$", re.I)).click()
        expect(page.locator("#loading")).to_be_hidden()
        post("billing/clock/advance", {"days": 32})
        page.reload()
        expect(page.locator("#loading")).to_be_hidden()
        expect(page.locator("#content")).to_contain_text("Canceled ")
        expect(page.locator("#content")).to_contain_text("Automatic retries stopped")
        expect(page.get_by_role("button", name=re.compile("^Cancel now$", re.I))).to_have_count(0)
        rows = context.request.get(url + "/v1/invoices", headers=headers).json()
        assert len(rows) == 1 and rows[0]["status"] == "open" and rows[0]["attempt_count"] == 1
        current = context.request.get(url + "/v1/subscriptions", headers=headers).json()[0]
        assert current["id"] == sub["id"] and current["status"] == "canceled"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        target = Path(__file__).resolve().parents[1] / ".artifacts" / "subscription-cancellation"
        target.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(target / "billing-390.png"), full_page=True)
    finally:
        context.close()

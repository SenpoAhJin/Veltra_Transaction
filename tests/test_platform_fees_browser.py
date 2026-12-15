"""Chromium acceptance through actual persisted sandbox checkout APIs."""
import json
import sqlite3
from pathlib import Path
import pytest
from playwright.sync_api import expect
from test_mobile import browser_app
from uuid import uuid4

pytestmark=[pytest.mark.e2e,pytest.mark.mobile,pytest.mark.financial]

@pytest.mark.parametrize('width',[390,1440])
def test_payment_demo_browser(browser_app,width):
    browser,url,work=browser_app
    context=browser.new_context(viewport={'width':width,'height':844},is_mobile=width<768,has_touch=width<768)
    page=context.new_page()
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    try:
        email='fee-demo-'+uuid4().hex+'@example.test'
        password='synthetic-password-123'
        page.goto(url+'/access')
        page.get_by_role('button',name='Create Account',exact=True).click()
        page.get_by_label('Business Name',exact=True).fill('Veltra Demo Store')
        page.get_by_label('Work Email Address',exact=True).fill(email)
        page.get_by_label('Password',exact=True).fill(password)
        page.get_by_label('Confirm Password',exact=True).fill(password)
        page.get_by_role('button',name='Create Account',exact=True).click()
        page.get_by_role('button',name='Skip For Now',exact=True).click()
        expect(page.locator('#app')).to_be_visible()
        if width<768:page.get_by_role('button',name='Menu',exact=True).click()
        page.get_by_role('button',name='Sign Out',exact=True).click()
        expect(page.locator('#access-title')).to_have_text('Sign In To Veltra')
        page.get_by_label('Email Address',exact=True).fill(email)
        page.get_by_label('Password',exact=True).fill(password)
        page.get_by_role('button',name='Sign In',exact=True).click()
        expect(page.locator('#app')).to_be_visible()
        token=page.evaluate("localStorage.getItem('veltra_token')")
        headers={'Authorization':'Bearer '+token}
        page.goto(url+'/payment-demo')
        page.get_by_role('button',name='Prepare Synthetic Product And Checkout').click()
        expect(page.locator('#checkout')).to_be_visible()
        link=page.locator('#checkout').get_attribute('href')
        customer=context.new_page();customer.goto(url+link)
        expect(customer.locator('#checkout-description')).to_have_text('Sample Product')
        customer.get_by_role('button',name='Confirm Simulated Payment').click()
        expect(customer.locator('#checkout-result')).to_contain_text('Succeeded')
        expect(customer.locator('#receipt')).to_contain_text('1000.00')
        assert customer.evaluate('document.documentElement.scrollWidth <= innerWidth')
        target=Path(__file__).resolve().parents[1]/'.artifacts/payment-fees'
        target.mkdir(parents=True,exist_ok=True)
        customer.screenshot(path=str(target/f'checkout-{width}.png'),full_page=True)
        page.get_by_role('button',name='Refresh Payment Evidence').click()
        expect(page.locator('#evidence')).to_contain_text('Veltra Platform Fee: PHP 20.00')
        expect(page.locator('#evidence')).to_contain_text('Merchant Allocation: PHP 980.00')
        summary=context.request.get(url+'/v1/fees/summary',headers=headers).json()
        assert len(summary['allocations'])==1
        payment=summary['allocations'][0]['payment_intent_id']
        merchant=context.new_page();merchant.goto(url+'/payments')
        merchant.locator('#payments button').first.click()
        expect(merchant.locator('#detail')).to_contain_text('Veltra Platform Fee')
        expect(merchant.locator('#detail')).to_contain_text('20.00')
        expect(merchant.locator('#detail')).to_contain_text('980.00')
        merchant.screenshot(path=str(target/f'transaction-{width}.png'),full_page=True)
        merchant.close()
        me=context.request.get(url+'/v1/me',headers=headers).json()
        # Test-only role provisioning, never a public role elevation API.
        with sqlite3.connect(work/'browser.db') as db:
            db.execute("UPDATE users SET role='platform_admin' WHERE merchant_id=?",(me['merchant_id'],))
        page.locator('#merchant-ref').fill(me['merchant_id'])
        page.get_by_role('button',name='Inspect Authorized Revenue').click()
        expect(page.locator('#platform-result')).to_contain_text('"total_platform_fees": 2000')
        with sqlite3.connect(work/'browser.db') as db:
            db.execute("UPDATE users SET role='owner' WHERE merchant_id=?",(me['merchant_id'],))
        journey=context.request.get(url+'/v1/fees/payments/'+payment,headers=headers).json()
        assert {'connect.allocated','receipt.generated','payment_intent.succeeded'} <= {e['type'] for e in journey['events']}
        page.screenshot(path=str(target/f'merchant-{width}.png'),full_page=True)
        page.on('dialog',lambda d:d.accept())
        page.get_by_role('button',name='Refund Entire Sandbox Payment').click()
        expect(page.locator('#evidence')).to_contain_text('Net Retained Platform Fees: PHP 0.00')
        summary=context.request.get(url+'/v1/fees/summary',headers=headers).json()
        assert summary['refunded_platform_fees']==2000
        entries=context.request.get(url+'/v1/ledger/entries',headers=headers).json()
        assert sum(e['amount']*(1 if e['side']=='debit' else -1) for e in entries)==0
        assert not errors,errors
    finally:context.close()

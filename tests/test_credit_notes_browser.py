"""Actual 390 x 844 Chromium adjustment, restart persistence and net capture."""
from pathlib import Path
import re
from uuid import uuid4
import pytest
from playwright.sync_api import expect
from test_mobile import browser_app, sign_in

pytestmark=[pytest.mark.mobile,pytest.mark.e2e,pytest.mark.financial]


def test_mobile_credit_note_and_adjusted_payment(browser_app):
    browser,url,_=browser_app
    context=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    page=context.new_page()
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    try:
        sign_in(page,url)
        auth={'Authorization':'Bearer '+page.evaluate("localStorage.getItem('veltra_token')")}
        def post(path,body):
            res=context.request.post(url+'/v1/'+path,headers={**auth,'Idempotency-Key':uuid4().hex},data=body)
            assert res.ok,res.text()
            return res.json()
        post('customers',{'name':'Credit Buyer','email':'credits@example.test'})
        product=post('products',{'name':'Adjustable service'})
        post('prices',{'product_id':product['id'],'unit_amount':10000,'interval':'one_time'})
        page.goto(url+'/billing')
        expect(page.locator('#loading')).to_be_hidden()
        page.get_by_role('button',name='Create Invoice',exact=True).click()
        invoices_panel=page.get_by_role('heading',name='Recent Invoices',exact=True).locator('..')
        expect(invoices_panel.locator('.ops-record').filter(has_text='INV-')).to_have_count(1)
        def open_details():
            page.get_by_role('button',name='Invoice Details',exact=True).click()
            expect(page.locator('#detail-dialog')).to_be_visible()
        open_details()
        page.get_by_label('Adjustment Amount (PHP)',exact=True).fill('25.00')
        page.get_by_label('Adjustment Reason',exact=True).fill('Service adjustment')
        page.get_by_role('button',name='Review Adjustment',exact=True).click()
        expect(page.locator('#detail-content')).to_contain_text('75.00')
        page.get_by_role('button',name='Confirm Credit Note',exact=True).click()
        expect(page.locator('#detail-content')).to_contain_text('Credit note issued.')
        expect(page.locator('#detail-content')).to_contain_text('CN-')
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        target=Path(__file__).resolve().parents[1]/'.artifacts'/'credit-notes'
        target.mkdir(parents=True,exist_ok=True)
        page.locator('#detail-dialog').evaluate('(dialog) => { dialog.scrollTop = 0; }')
        page.screenshot(path=str(target/'credit-note-review-390.png'))
        page.get_by_role('button',name='Open Credit Note',exact=True).click()
        expect(page.locator('#detail-content')).to_contain_text('Service adjustment')
        page.locator('#close-detail').click()
        page.reload()
        expect(page.locator('#loading')).to_be_hidden()
        open_details()
        expect(page.locator('#detail-content')).to_contain_text('CN-')
        page.get_by_label('Adjustment Amount (PHP)',exact=True).fill('75.01')
        page.get_by_label('Adjustment Reason',exact=True).fill('Too large adjustment')
        page.get_by_role('button',name='Review Adjustment',exact=True).click()
        expect(page.locator('#detail-content')).to_contain_text('Adjustment exceeds the remaining amount due.')
        page.locator('#close-detail').click()
        with page.expect_response(lambda r: r.url.endswith('/pay') and r.request.method=='POST') as paid:
            page.get_by_role('button',name=re.compile('^Simulate Invoice Success$',re.I)).click()
        assert paid.value.status==200
        expect(invoices_panel.locator('.ops-record').filter(has_text='INV-').locator('.ops-status')).to_have_text('Paid')
        open_details()
        expect(page.locator('#detail-content')).to_contain_text('75.00')
        expect(page.locator('#detail-content')).to_contain_text('Paid')
        invoices=context.request.get(url+'/v1/invoices',headers=auth).json()
        assert len(invoices)==1
        invoice=invoices[0]
        assert invoice['status']=='paid' and invoice['total']==10000 and invoice['captured_amount']==7500
        entries=context.request.get(url+'/v1/ledger/entries',headers=auth).json()
        assert len(entries)==2 and {e['amount'] for e in entries}=={7500}
        assert not errors,errors
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    finally:
        context.close()

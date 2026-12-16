from pathlib import Path
from playwright.sync_api import sync_playwright


def test_date_currency_and_expiry_boundaries():
    with sync_playwright() as p:
        browser=p.chromium.launch()
        page=browser.new_page(timezone_id='America/New_York')
        page.add_script_tag(path=str(Path('backend/ui/presentation.js').resolve()))
        assert page.evaluate("VeltraUI.absolute('2030-11-16T04:09:00Z')") == 'November 16, 2030 at 12:09 PM (Philippine Time)'
        assert page.evaluate("VeltraUI.absolute('2030-11-16T04:09:00')") == 'November 16, 2030 at 12:09 PM (Philippine Time)'
        assert page.evaluate("VeltraUI.date('2028-02-29T23:00:00Z')") == 'March 1, 2028'
        assert page.evaluate("VeltraUI.currency(100000)") == '\u20b11,000.00'
        assert page.evaluate("VeltraUI.expiry('never','',0)") is None
        for days in [1,7,30]:
            assert page.evaluate('(days)=>Date.parse(VeltraUI.expiry(String(days),"",0))',days)==days*86400000
        assert page.evaluate("VeltraUI.expiry('custom','2030-11-16T12:09',0)") == '2030-11-16T04:09:00.000Z'
        for value in ['2027-02-29T12:00','2030-02-30T12:00','2020-01-01T12:00','bad']:
            assert page.evaluate('(v)=>{try{VeltraUI.expiry("custom",v);return false;}catch{return true;}}',value)
        assert page.evaluate("VeltraUI.relative('1970-01-01T00:00:00Z',0)") == 'Expired'
        assert page.evaluate("VeltraUI.absolute(null)") == 'Not recorded'
        assert page.evaluate("VeltraUI.absolute('invalid')") == 'Not recorded'
        assert page.evaluate("VeltraUI.relative('invalid',0)") == 'Not recorded'
        assert page.evaluate("VeltraUI.relative('1970-01-01T00:00:30Z',0)") == 'Expires in less than a minute'
        assert page.evaluate("VeltraUI.relative('1970-01-01T00:01:00Z',0)") == 'Expires in 1 minute'
        assert page.evaluate("VeltraUI.relative('1970-01-01T01:00:00Z',0)") == 'Expires in 1 hour'
        assert page.evaluate("VeltraUI.relative('1970-01-01T00:00:00Z',86400000)") == 'Expired 1 day ago'
        assert page.evaluate("VeltraUI.timestamp('2030-11-16T04:09:00')===VeltraUI.timestamp('2030-11-16T04:09:00Z')")
        browser.close()

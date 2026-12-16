"""Every new method also completes in Chromium through a restricted PostgreSQL login."""
import pytest
from test_mobile import browser_app
from test_payment_demo_postgres_browser import postgres_browser_app

pytestmark=[pytest.mark.postgres,pytest.mark.e2e,pytest.mark.mobile,pytest.mark.financial]


@pytest.mark.parametrize('method',['card','ewallet','qr','bank_transfer','virtual_account','bank_redirect'])
def test_restricted_postgres_method_browser(postgres_browser_app,method):
    from test_payment_methods_browser import test_real_method_checkout
    browser,url=postgres_browser_app
    test_real_method_checkout((browser,url,None),390,844,method)

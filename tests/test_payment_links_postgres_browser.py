import pytest
from test_mobile import browser_app
from test_payment_demo_postgres_browser import postgres_browser_app
from test_payment_links_browser import test_merchant_links_checkout as run_link_journey


@pytest.mark.postgres
def test_restricted_postgres_link_browser(postgres_browser_app):
    browser,url=postgres_browser_app
    run_link_journey((browser,url,None),390,844)

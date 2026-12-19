"""Scheduled cancellation regression on a restricted, migrated PostgreSQL role."""
import pytest
from test_postgres_concurrency import postgres_api, _register
from test_billing import test_past_due_subscription_cancels_before_retry_at_period_end as cancellation_journey

pytestmark = [pytest.mark.postgres, pytest.mark.integration, pytest.mark.financial]


def test_overdue_scheduled_cancellation_preserves_unpaid_history(postgres_api):
    cancellation_journey(postgres_api, _register(postgres_api))

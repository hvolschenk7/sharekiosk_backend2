from io import StringIO
from unittest import mock

import pytest
from django.core.management import call_command, CommandError

from atrade_backend.brokers.tests.factories import BrokerFactory
from atrade_backend.clients.tests.factories import IndividualClientFactory


class TestPullHoldings:
    def test_pull_holdings_all_existing(self, get_holdings_sample):
        with mock.patch(
            "atrade_backend.registry.tasks.coreapi.Client.action",
            autospec=True,
            return_value=get_holdings_sample,
        ):
            IndividualClientFactory.create(account_id="3724631")

            out = StringIO()
            call_command("pull_holdings", stdout=out)
            assert out.getvalue() == "Holdings updated!\n"

    def test_pull_holdings_by_account_id(self, get_holdings_sample):
        with mock.patch(
            "atrade_backend.registry.tasks.coreapi.Client.action",
            autospec=True,
            return_value=get_holdings_sample,
        ):
            IndividualClientFactory.create(account_id="3724631")

            out = StringIO()
            call_command("pull_holdings", account_id=["3724631"], stdout=out)
            assert out.getvalue() == "Holdings updated!\n"

    def test_pull_holdings_by_broker_id(self, get_holdings_sample):
        with mock.patch(
            "atrade_backend.registry.tasks.coreapi.Client.action",
            autospec=True,
            return_value=get_holdings_sample,
        ):
            BrokerFactory.create(registry_id="SOME_BROKER")
            out = StringIO()
            call_command("pull_holdings", broker_id="SOME_BROKER", stdout=out)
            assert out.getvalue() == "Holdings updated!\n"

    def test_pull_holdings_invalid_broker(self):
        with pytest.raises(CommandError):
            call_command("pull_holdings", broker_id="INVALID")

    def test_pull_holdings_none_found(self):
        with mock.patch(
            "atrade_backend.registry.tasks.coreapi.Client.action",
            autospec=True,
            return_value=[],
        ):
            out = StringIO()
            call_command("pull_holdings", stdout=out)
            assert out.getvalue() == "No holdings found for the inputs provided!\n"

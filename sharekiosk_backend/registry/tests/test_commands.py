from io import StringIO
from unittest import mock

import pytest
from django.core.management import call_command, CommandError
from django.db import connection

from sharekiosk_backend.clients.tests.factories import IndividualClientFactory


class TestPullHoldings:
    @pytest.mark.skip("Test cases do not currently include a 'public' tenant")
    def test_pull_holdings_default_broker(self, get_holdings_sample):
        with mock.patch(
            "sharekiosk_backend.registry.tasks.coreapi.Client.action",
            autospec=True,
            return_value=get_holdings_sample,
        ):
            IndividualClientFactory.create(account_id="3724631")

            out = StringIO()
            call_command("pull_holdings", stdout=out)
            assert out.getvalue() == "Registry task completed successfully!\n"

    def test_pull_holdings_by_account_id(self, get_holdings_sample):
        with mock.patch(
            "sharekiosk_backend.registry.tasks.coreapi.Client.action",
            autospec=True,
            return_value=get_holdings_sample,
        ):
            IndividualClientFactory.create(account_id="3724631")
            broker = connection.tenant

            out = StringIO()
            call_command(
                "pull_holdings",
                broker_id=broker.registry_id,
                account_id=["3724631"],
                stdout=out,
            )
            assert out.getvalue() == "Registry task completed successfully!\n"

    def test_pull_holdings_by_broker_id(self, get_holdings_sample):
        with mock.patch(
            "sharekiosk_backend.registry.tasks.coreapi.Client.action",
            autospec=True,
            return_value=get_holdings_sample,
        ):
            broker = connection.tenant

            out = StringIO()
            call_command("pull_holdings", broker_id=broker.registry_id, stdout=out)
            assert out.getvalue() == "Registry task completed successfully!\n"

    def test_pull_holdings_invalid_broker(self):
        with pytest.raises(CommandError):
            call_command("pull_holdings", broker_id="INVALID")

    def test_pull_holdings_none_found(self):
        with mock.patch(
            "sharekiosk_backend.registry.tasks.coreapi.Client.action",
            autospec=True,
            return_value=[],
        ):
            broker = connection.tenant

            out = StringIO()
            call_command("pull_holdings", broker_id=broker.registry_id, stdout=out)
            assert out.getvalue() == "No records found for the inputs provided!\n"


class TestGetTransactions:
    @pytest.mark.skip("Test cases do not currently include a 'public' tenant")
    def test_get_transactions_all_existing(self, get_transactions_sample):
        with mock.patch(
            "sharekiosk_backend.registry.tasks.coreapi.Client.action",
            autospec=True,
            return_value=get_transactions_sample,
        ):
            IndividualClientFactory.create(account_id="3724631")

            out = StringIO()
            call_command("get_transactions", stdout=out)
            assert out.getvalue() == "Registry task completed successfully!\n"

    def test_get_transactions_by_account_id(self, get_transactions_sample):
        with mock.patch(
            "sharekiosk_backend.registry.tasks.coreapi.Client.action",
            autospec=True,
            return_value=get_transactions_sample,
        ):
            IndividualClientFactory.create(account_id="3724631")
            broker = connection.tenant

            out = StringIO()
            call_command(
                "get_transactions",
                broker_id=broker.registry_id,
                account_id=["3724631"],
                stdout=out,
            )
            assert out.getvalue() == "Registry task completed successfully!\n"

    def test_get_transactions_by_broker_id(self, get_transactions_sample):
        with mock.patch(
            "sharekiosk_backend.registry.tasks.coreapi.Client.action",
            autospec=True,
            return_value=get_transactions_sample,
        ):
            broker = connection.tenant
            out = StringIO()
            call_command("get_transactions", broker_id=broker.registry_id, stdout=out)
            assert out.getvalue() == "Registry task completed successfully!\n"

    def test_get_transactions_invalid_broker(self):
        with pytest.raises(CommandError):
            call_command("get_transactions", broker_id="INVALID")

    def test_get_transactions_none_found(self):
        with mock.patch(
            "sharekiosk_backend.registry.tasks.coreapi.Client.action",
            autospec=True,
            return_value=[],
        ):
            broker = connection.tenant

            out = StringIO()
            call_command("get_transactions", broker_id=broker.registry_id, stdout=out)
            assert out.getvalue() == "No records found for the inputs provided!\n"

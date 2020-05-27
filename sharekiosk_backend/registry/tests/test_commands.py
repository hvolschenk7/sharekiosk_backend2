from io import StringIO
from unittest import mock

import pytest
from django.core.management import call_command, CommandError
from django.db import connection

from sharekiosk_backend.clients.tests.factories import IndividualClientFactory
from sharekiosk_backend.registry.management.commands.base import RegistryTaskCommand


class TestRegistryTaskCommand:
    class DummyRegistryCommand(RegistryTaskCommand):
        help = "Dummy help text."
        task = "dummy_task"

    def test_get_params_defaults_to_all_broker_ids(self):
        command = self.DummyRegistryCommand()
        params = command._get_params(broker_id=None, account_id=None, max_days=None)

        assert len(params["broker_ids"]) == 1


class TestGetAccounts:
    def test_get_accounts_by_account_id(self, get_accounts_sample):
        broker = connection.tenant

        # Adapt sample data to our test broker
        for entry in get_accounts_sample["data"]:
            entry["firm_id"] = broker.registry_id

        with mock.patch(
            "sharekiosk_backend.registry.tasks.RegistryClient.request",
            autospec=True,
            return_value=get_accounts_sample,
        ):
            IndividualClientFactory.create(account_id="3724631")

            out = StringIO()
            call_command("get_accounts", account_id=["3724631"], stdout=out)
            assert out.getvalue() == "Registry task completed successfully!\n"

    def test_get_accounts_by_broker_id(self, get_accounts_sample):
        broker = connection.tenant

        # Adapt sample data to our test broker
        for entry in get_accounts_sample["data"]:
            entry["firm_id"] = broker.registry_id

        with mock.patch(
            "sharekiosk_backend.registry.tasks.RegistryClient.request",
            autospec=True,
            return_value=get_accounts_sample,
        ):

            out = StringIO()
            call_command("get_accounts", broker_id=[broker.registry_id], stdout=out)
            assert out.getvalue() == "Registry task completed successfully!\n"

    def test_get_accounts_invalid_broker(self):
        with pytest.raises(CommandError):
            call_command("get_accounts", broker_id=["INVALID"])

    def test_get_accounts_none_found(self):
        broker = connection.tenant

        with mock.patch(
            "sharekiosk_backend.registry.tasks.RegistryClient.request",
            autospec=True,
            return_value={"success": True, "data": []},
        ):
            out = StringIO()
            call_command("get_accounts", broker_id=[broker.registry_id], stdout=out)
            assert out.getvalue() == "No records found for the inputs provided!\n"


class TestGetPositions:
    def test_get_positions_by_account_id(self, get_positions_sample):
        broker = connection.tenant

        # Adapt sample data to our test broker
        for entry in get_positions_sample["data"]:
            entry["firm_id"] = broker.registry_id

        with mock.patch(
            "sharekiosk_backend.registry.tasks.RegistryClient.request",
            autospec=True,
            return_value=get_positions_sample,
        ):
            IndividualClientFactory.create(account_id="3724631")

            out = StringIO()
            call_command(
                "get_positions",
                broker_id=[broker.registry_id],
                account_id=["3724631"],
                stdout=out,
            )
            assert out.getvalue() == "Registry task completed successfully!\n"

    def test_get_positions_by_broker_id(self, get_positions_sample):
        broker = connection.tenant

        # Adapt sample data to our test broker
        for entry in get_positions_sample["data"]:
            entry["firm_id"] = broker.registry_id

        with mock.patch(
            "sharekiosk_backend.registry.tasks.RegistryClient.request",
            autospec=True,
            return_value=get_positions_sample,
        ):

            out = StringIO()
            call_command("get_positions", broker_id=[broker.registry_id], stdout=out)
            assert out.getvalue() == "Registry task completed successfully!\n"

    def test_get_positions_invalid_broker(self):
        with pytest.raises(CommandError):
            call_command("get_positions", broker_id=["INVALID"])

    def test_get_positions_none_found(self):
        broker = connection.tenant

        with mock.patch(
            "sharekiosk_backend.registry.tasks.RegistryClient.request",
            autospec=True,
            return_value={"success": True, "data": []},
        ):
            out = StringIO()
            call_command("get_positions", broker_id=[broker.registry_id], stdout=out)
            assert out.getvalue() == "No records found for the inputs provided!\n"


# TODO: Implement test case once sample response from server is available.
@pytest.mark.skip("Need sample response from registry server for tests")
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

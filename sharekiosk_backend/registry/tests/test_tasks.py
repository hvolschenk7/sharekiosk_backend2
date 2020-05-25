import json
from unittest import mock

import pytest
from django.contrib import auth
from django.core.exceptions import ValidationError
from django.db import connection
from django.utils import timezone
from dramatiq.results import ResultError

from sharekiosk_backend.clients.models import Client, CashInstruction
from sharekiosk_backend.users.tests.factories import UserFactory
from ..api.serializers.core import TransactionSerializerV2
from ..api.serializers.four_a_x import TransactionSerializer4AX
from ...registry.models import Account, Transaction, Position
from ...clients.tests.factories import IndividualClientFactory, CashInstructionFactory
from ...registry import tasks


def test_get_transactions(get_transactions_sample):
    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request",
            return_value=get_transactions_sample,
        ):
            assert Transaction.objects.count() == 0

            IndividualClientFactory.create()
            assert tasks.get_transactions(broker_id=connection.tenant.registry_id) == 1

            assert Transaction.objects.count() == 5

def test_save_registry_records_for_transactions(get_transactions_sample):
    sample = json.loads(get_transactions_sample.content)

    client_count = tasks._save_registry_records(
        sample['data'], TransactionSerializer4AX
    )

    assert client_count == 1
    assert Transaction.objects.count() == 5

# TODO: Implement test case once sample response from server is available.
@pytest.mark.skip("Need sample response from registry server for tests")
def test_save_registry_records(get_transactions_sample):
    client_count = tasks._save_registry_records(
        get_transactions_sample, TransactionSerializerV2
    )

    assert client_count == 1
    assert Transaction.objects.count() == 3


def test_get_accounts_by_broker_id(get_accounts_sample):
    with mock.patch(
        "sharekiosk_backend.registry.tasks.RegistryClient.request",
        autospec=True,
        return_value=get_accounts_sample,
    ):
        broker = connection.tenant

        # Adapt sample data to our test broker
        for entry in get_accounts_sample["data"]:
            entry["firm_id"] = broker.registry_id

        assert Account.objects.count() == 0
        assert (
            tasks.get_accounts(broker_ids=[broker.registry_id]) == 3
        )  # Saved account info for 3 clients
        assert Account.objects.count() == 3


def test_get_accounts_by_account_id(get_accounts_sample):
    with mock.patch(
        "sharekiosk_backend.registry.tasks.RegistryClient.request",
        autospec=True,
        return_value=get_accounts_sample,
    ):
        broker = connection.tenant

        # Adapt sample data to our test broker
        for entry in get_accounts_sample["data"]:
            entry["firm_id"] = broker.registry_id

        assert Account.objects.count() == 0
        assert (
            tasks.get_accounts(account_ids=[get_accounts_sample["data"][0]["id"]]) == 1
        )
        assert Account.objects.count() == 1


def test_get_positions_by_broker_id(get_positions_sample):
    with mock.patch(
        "sharekiosk_backend.registry.tasks.RegistryClient.request",
        autospec=True,
        return_value=get_positions_sample,
    ):
        broker = connection.tenant
        client = IndividualClientFactory.create()

        # Adapt sample data to our test broker
        for entry in get_positions_sample["data"]:
            entry["firm_id"] = broker.registry_id

        for entry in get_positions_sample["data"][-2:]:
            entry["account_id"] = client.account_id
            entry["security_holder_id"] = client.client_id

        assert Position.objects.count() == 0
        assert (
            tasks.get_positions(broker_ids=[broker.registry_id]) == 2
        )  # Saved positions for 2 clients
        assert Position.objects.count() == 3


def test_get_positions_by_account_id(get_positions_sample):
    with mock.patch(
        "sharekiosk_backend.registry.tasks.RegistryClient.request",
        autospec=True,
        return_value=get_positions_sample,
    ):
        broker = connection.tenant
        client = IndividualClientFactory.create()

        # Adapt sample data to our test broker
        for entry in get_positions_sample["data"]:
            entry["firm_id"] = broker.registry_id

        for entry in get_positions_sample["data"][-2:]:
            entry["account_id"] = client.account_id
            entry["security_holder_id"] = client.client_id

        assert Position.objects.count() == 0
        assert (
            tasks.get_positions(
                account_ids=[get_positions_sample["data"][1]["account_id"]]
            )
            == 1
        )
        assert Position.objects.count() == 2


def test_sync_required_inactive():
    client = IndividualClientFactory.build()

    assert client.registry_sync_active is False
    assert tasks._sync_required(client) is False


def test_sync_required_already_synced():
    client = IndividualClientFactory.create()
    sync_timestamp = timezone.now()

    client.registry_sync_time = sync_timestamp
    client.save(update_fields=["registry_sync_time"])

    # Get fresh instance to reset cached property
    client = Client.objects.get(id=client.id)

    assert client.has_been_synced is True
    assert tasks._sync_required(client) is False


def test_validate_registry_links_success(security_holders_response_success):
    client = IndividualClientFactory.create(client_id="123")

    results = json.loads(security_holders_response_success.content)
    results["data"]["account_id"] = client.account_id

    try:
        tasks._validate_registry_links(client, results["data"])
    except ValidationError:
        pytest.fail(f"_validate_registry_links raised an unexpected exception")


def test_validate_registry_links_wrong_client_id_raises_exception(
    security_holders_response_success,
):
    client = IndividualClientFactory.create(client_id="456")

    results = json.loads(security_holders_response_success.content)
    results["data"]["account_id"] = client.account_id

    with pytest.raises(ValidationError):
        tasks._validate_registry_links(client, results["data"])


def test_validate_registry_links_wrong_account_id_raises_exception(
    security_holders_response_success,
):
    client = IndividualClientFactory.create(client_id="123")

    results = json.loads(security_holders_response_success.content)
    results["data"]["account_id"] = "456"

    with pytest.raises(ValidationError):
        tasks._validate_registry_links(client, results["data"])


def test_sync_registry_client_record_first_sync_sets_client_id_and_sync_time(
    security_holders_response_success, client_group_fixtures, identifier_type_fixtures
):
    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request",
            return_value=security_holders_response_success,
        ):
            with mock.patch.object(
                auth.get_user_model(), "has_perm", return_value=True
            ):

                # New client that has never been synced.
                client = IndividualClientFactory.create(
                    client_id=None, registry_sync_active=True
                )

                # Inject the Client's 'account_id' for validation
                content = json.loads(security_holders_response_success.content)
                content["data"]["initial_account"] = client.account_id
                security_holders_response_success.content = json.dumps(content).encode(
                    "UTF-8"
                )

                assert client.client_id is None
                assert client.registry_sync_time is None

                tasks.sync_registry_client_record(
                    client.id, connection.tenant.registry_id, do_create=True
                )

                client.refresh_from_db()

                assert client.client_id == "123"
                assert client.registry_sync_time is not None
                assert client.has_been_synced is True


def test_sync_registry_client_record_subsequent_sync_updates_sync_time(
    security_holders_response_success,
):
    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request",
            return_value=security_holders_response_success,
        ):
            with mock.patch.object(
                auth.get_user_model(), "has_perm", return_value=True
            ):

                sync_time = timezone.now()

                # Existing client that needs to be synced.
                client = IndividualClientFactory.create(
                    client_id="123",
                    registry_sync_active=True,
                    registry_sync_time=sync_time,  # Simulate sync is out of date (i.e. < modified)
                )

                # Inject the Client's 'account_id' for validation
                content = json.loads(security_holders_response_success.content)
                content["data"]["account_id"] = client.account_id
                security_holders_response_success.content = json.dumps(content).encode(
                    "UTF-8"
                )

                tasks.sync_registry_client_record(
                    client.id, connection.tenant.registry_id
                )

                client.refresh_from_db()

                assert client.registry_sync_time > sync_time


# TODO: Implement test case once sample response from server is available.
@pytest.mark.skip("Need sample response from registry server for tests")
def test_submit_cash_instruction_success_sets_status_and_message(
    individual_client_with_holdings, cash_instruction_withdrawal_success
):
    with mock.patch(
        "sharekiosk_backend.registry.tasks.coreapi.Client.action",
        autospec=True,
        return_value=cash_instruction_withdrawal_success,
    ):
        instruction = CashInstructionFactory.create(
            client=individual_client_with_holdings,
            instruction_type=CashInstruction.TYPE_CHOICES.withdraw,
            amount=10.00,
            status=CashInstruction.STATUS_CHOICES.pending,
        )

        broker = connection.tenant
        user = UserFactory.create()
        tasks.submit_cash_instruction(
            instruction.id, broker.registry_id, user.broker_rep_id
        )

        instruction.refresh_from_db()
        assert instruction.status == CashInstruction.STATUS_CHOICES.processed
        assert "Successfully processed by registry" in instruction.status_message


# TODO: Implement test case once sample response from server is available.
@pytest.mark.skip("Need sample response from registry server for tests")
def test_submit_cash_instruction_fail_sets_status_and_message(
    individual_client_with_holdings, cash_instruction_withdrawal_failure
):
    with mock.patch(
        "sharekiosk_backend.registry.tasks.coreapi.Client.action",
        autospec=True,
        return_value=cash_instruction_withdrawal_failure,
    ):
        with pytest.raises(ResultError):
            instruction = CashInstructionFactory.create(
                client=individual_client_with_holdings,
                instruction_type=CashInstruction.TYPE_CHOICES.withdraw,
                amount=10.00,
                status=CashInstruction.STATUS_CHOICES.pending,
            )

            broker = connection.tenant
            user = UserFactory.create()
            tasks.submit_cash_instruction(
                instruction.id, broker.registry_id, user.broker_rep_id
            )

        instruction.refresh_from_db()
        assert instruction.status == CashInstruction.STATUS_CHOICES.failed
        assert "Some registry stated reason" in instruction.status_message

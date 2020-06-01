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
from ..api.serializers.four_a_x import TransactionSerializer4AX
from ...registry.models import Account, Transaction, Position
from ...clients.tests.factories import IndividualClientFactory, CashInstructionFactory
from ...registry import tasks


def test_get_accounts_by_broker_id(accounts_response_success):
    broker = connection.tenant
    sample = json.loads(accounts_response_success.content.decode("UTF-8"))

    # Adapt sample data to our test client and broker
    for entry in sample["data"]:
        entry["firm_id"] = broker.registry_id

    accounts_response_success.content = json.dumps(sample).encode("UTF-8")

    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request", return_value=accounts_response_success
        ):

            assert Account.objects.count() == 0
            assert (
                tasks.get_accounts(broker_ids=[broker.registry_id]) == 0
            )  # None of the clients exist
            assert Account.objects.count() == 3


def test_get_accounts_by_account_id(accounts_response_success):
    broker = connection.tenant
    sample = json.loads(accounts_response_success.content.decode("UTF-8"))

    # Adapt sample data to our test client and broker
    for entry in sample["data"]:
        entry["firm_id"] = broker.registry_id

    accounts_response_success.content = json.dumps(sample).encode("UTF-8")

    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request", return_value=accounts_response_success
        ):

            assert Account.objects.count() == 0
            assert (
                tasks.get_accounts(account_ids=[sample["data"][0]["id"]]) == 0
            )  # None of the clients exist
            assert Account.objects.count() == 1


def test_get_accounts_invalid_broker(accounts_response_success):
    broker = connection.tenant
    sample = json.loads(accounts_response_success.content.decode("UTF-8"))

    # Adapt sample data to our test broker
    for entry in sample["data"]:
        entry["firm_id"] = broker.registry_id

    accounts_response_success.content = json.dumps(sample).encode("UTF-8")

    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request", return_value=accounts_response_success
        ):
            assert tasks.get_accounts(broker_ids=["INVALID"]) == 0
            assert Account.objects.count() == 0


def test_get_accounts_none_found(accounts_response_success):
    broker = connection.tenant

    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request", return_value=accounts_response_success
        ):
            assert tasks.get_accounts(broker_ids=[broker.registry_id]) == 0
            assert Account.objects.count() == 0


def test_get_positions_by_broker_id(positions_response_success):
    broker = connection.tenant
    client = IndividualClientFactory.create()

    sample = json.loads(positions_response_success.content.decode("UTF-8"))

    # Adapt sample data to our test broker
    for entry in sample["data"]:
        entry["firm_id"] = broker.registry_id

    for entry in sample["data"][-2:]:
        entry["account_id"] = client.account_id
        entry["security_holder_id"] = client.client_id

    positions_response_success.content = json.dumps(sample).encode("UTF-8")

    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request", return_value=positions_response_success
        ):

            assert Position.objects.count() == 0
            assert (
                tasks.get_positions(broker_ids=[broker.registry_id])
                == 1  # Only one of the clients exist
            )  # Saved positions for 2 clients
            assert Position.objects.count() == 3


def test_get_positions_by_account_id(positions_response_success):
    broker = connection.tenant
    client = IndividualClientFactory.create()

    sample = json.loads(positions_response_success.content.decode("UTF-8"))

    # Adapt sample data to our test broker
    for entry in sample["data"]:
        entry["firm_id"] = broker.registry_id

    for entry in sample["data"][-2:]:
        entry["account_id"] = client.account_id
        entry["security_holder_id"] = client.client_id

    positions_response_success.content = json.dumps(sample).encode("UTF-8")

    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request", return_value=positions_response_success
        ):

            assert Position.objects.count() == 0
            assert (
                tasks.get_positions(account_ids=[sample["data"][1]["account_id"]]) == 1
            )
            assert Position.objects.count() == 2


def test_get_positions_invalid_broker(positions_response_success):
    broker = connection.tenant
    sample = json.loads(positions_response_success.content.decode("UTF-8"))

    # Adapt sample data to our test broker
    for entry in sample["data"]:
        entry["firm_id"] = broker.registry_id

    positions_response_success.content = json.dumps(sample).encode("UTF-8")

    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request", return_value=positions_response_success
        ):
            assert tasks.get_positions(broker_ids=["INVALID"]) == 0
            assert Position.objects.count() == 0


def test_get_positions_none_found(positions_response_success):
    broker = connection.tenant

    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request", return_value=positions_response_success
        ):
            assert tasks.get_positions(broker_ids=[broker.registry_id]) == 0
            assert Position.objects.count() == 0


def test_get_transactions_all_existing(transactions_response_success):
    broker = connection.tenant
    sample = json.loads(transactions_response_success.content.decode("UTF-8"))

    # Adapt sample data to our test broker
    for entry in sample["data"]:
        entry["firm_id"] = broker.registry_id

    transactions_response_success.content = json.dumps(sample).encode("UTF-8")

    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request",
            return_value=transactions_response_success,
        ):
            assert Transaction.objects.count() == 0
            assert tasks.get_transactions() == 0  # None of the clients exist
            assert Transaction.objects.count() == 5


def test_get_transactions_by_account_id(transactions_response_success):
    broker = connection.tenant
    sample = json.loads(transactions_response_success.content.decode("UTF-8"))

    client = IndividualClientFactory.create()

    # Adapt sample data to our test broker
    for entry in sample["data"]:
        entry["firm_id"] = broker.registry_id

    # Set one position for our test user
    sample["data"][0]["security_holder_id"] = client.client_id
    sample["data"][0]["account_id"] = client.account_id

    transactions_response_success.content = json.dumps(sample).encode("UTF-8")

    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request",
            return_value=transactions_response_success,
        ):
            assert Transaction.objects.count() == 0
            assert tasks.get_transactions(account_ids=[client.account_id]) == 1
            assert Transaction.objects.count() == 1


def test_get_transactions_by_broker_id(transactions_response_success, caplog):
    broker = connection.tenant
    sample = json.loads(transactions_response_success.content.decode("UTF-8"))

    # Adapt sample data to our test broker
    for entry in sample["data"][:-1]:
        entry["firm_id"] = broker.registry_id

    transactions_response_success.content = json.dumps(sample).encode("UTF-8")

    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request",
            return_value=transactions_response_success,
        ):
            assert Transaction.objects.count() == 0
            assert (
                tasks.get_transactions(broker_ids=[broker.registry_id]) == 0
            )  # None of the clients exist.
            assert Transaction.objects.count() == 4


def test_get_transactions_invalid_broker(transactions_response_success):
    broker = connection.tenant
    sample = json.loads(transactions_response_success.content.decode("UTF-8"))

    # Adapt sample data to our test client and broker
    for entry in sample["data"]:
        entry["firm_id"] = broker.registry_id

    transactions_response_success.content = json.dumps(sample).encode("UTF-8")

    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request",
            return_value=transactions_response_success,
        ):
            assert tasks.get_transactions(broker_ids=["INVALID"]) == 0
            assert Transaction.objects.count() == 0


def test_get_transactions_none_found(transactions_response_success):
    broker = connection.tenant

    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request",
            return_value=transactions_response_success,
        ):
            assert tasks.get_transactions(broker_ids=[broker.registry_id]) == 0
            assert Transaction.objects.count() == 0


def test_get_transactions_skips_update_if_transaction_date_unchanged(
    transactions_response_success,
):
    broker = connection.tenant
    sample = json.loads(transactions_response_success.content.decode("UTF-8"))

    # Adapt sample data to our test broker
    for entry in sample["data"]:
        entry["firm_id"] = broker.registry_id

        # Populate database with identical entries so that no updates will be required.
        serializer = TransactionSerializer4AX(data=entry)
        serializer.is_valid(raise_exception=True)
        serializer.save()

    transactions_response_success.content = json.dumps(sample).encode("UTF-8")

    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request",
            return_value=transactions_response_success,
        ):

            with mock.patch(
                "sharekiosk_backend.registry.tasks.TransactionSerializer4AX.save"
            ) as save_mock:
                assert Transaction.objects.count() == 5
                assert save_mock.call_count == 0
                assert tasks.get_transactions() == 0  # None of the clients exist
                assert Transaction.objects.count() == 5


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

    results = json.loads(security_holders_response_success.content.decode("UTF-8"))
    results["data"]["account_id"] = client.account_id

    try:
        tasks._validate_registry_links(client, results["data"])
    except ValidationError:
        pytest.fail(f"_validate_registry_links raised an unexpected exception")


def test_validate_registry_links_wrong_client_id_raises_exception(
    security_holders_response_success,
):
    client = IndividualClientFactory.create(client_id="456")

    results = json.loads(security_holders_response_success.content.decode("UTF-8"))
    results["data"]["account_id"] = client.account_id

    with pytest.raises(ValidationError):
        tasks._validate_registry_links(client, results["data"])


def test_validate_registry_links_wrong_account_id_raises_exception(
    security_holders_response_success,
):
    client = IndividualClientFactory.create(client_id="123")

    results = json.loads(security_holders_response_success.content.decode("UTF-8"))

    with pytest.raises(ValidationError):
        tasks._validate_registry_links(
            client, results["data"], linked_account="some_account_id"
        )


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
                content = json.loads(
                    security_holders_response_success.content.decode("UTF-8")
                )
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
    security_holders_accounts_response_success,
    identifier_type_fixtures,
    client_group_fixtures,
):
    sync_time = timezone.now()

    # Existing client that needs to be synced.
    client = IndividualClientFactory.create(
        registry_sync_active=True,
        registry_sync_time=sync_time,  # Simulate sync is out of date (i.e. < modified)
    )

    # Inject the Client's 'account_id' for validation
    content = json.loads(security_holders_response_success.content.decode("UTF-8"))
    content["data"]["id"] = client.client_id
    content["data"]["account_id"] = client.account_id
    security_holders_response_success.content = json.dumps(content).encode("UTF-8")

    # Inject the Client's 'account_id' for validation
    content = json.loads(
        security_holders_accounts_response_success.content.decode("UTF-8")
    )
    content["data"][0]["id"] = client.account_id
    security_holders_accounts_response_success.content = json.dumps(content).encode(
        "UTF-8"
    )

    with mock.patch(
        "sharekiosk_backend.registry.api.transports.RegistryHTTPTransport.get_token",
        return_value="some_token",
    ):
        with mock.patch(
            "requests.sessions.Session.request",
            side_effect=[
                security_holders_response_success,
                security_holders_accounts_response_success,
            ],
        ):
            with mock.patch.object(
                auth.get_user_model(), "has_perm", return_value=True
            ):

                tasks.sync_registry_client_record(
                    client.id, connection.tenant.registry_id
                )

                client.refresh_from_db()

                assert client.registry_sync_time > sync_time


def test_sync_registry_client_record_create_with_pre_assigned_id_raises_exception(
    security_holders_response_success, identifier_type_fixtures, client_group_fixtures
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

                # Existing client that needs to be synced.
                client = IndividualClientFactory.create(
                    registry_sync_active=True,
                    registry_sync_time=None,  # Simulate never synced.
                )

                # Inject the Client's 'account_id' for validation
                content = json.loads(
                    security_holders_response_success.content.decode("UTF-8")
                )
                content["data"]["id"] = client.client_id
                content["data"]["account_id"] = client.account_id
                security_holders_response_success.content = json.dumps(content).encode(
                    "UTF-8"
                )

                with pytest.raises(ResultError):
                    tasks.sync_registry_client_record(
                        client.id, connection.tenant.registry_id, do_create=True
                    )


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

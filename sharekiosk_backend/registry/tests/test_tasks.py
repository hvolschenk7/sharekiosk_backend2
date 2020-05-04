from unittest import mock

import pytest
from django.contrib import auth
from django.core.exceptions import ValidationError
from django.db import connection
from django.utils import timezone
from dramatiq.results import ResultError

from sharekiosk_backend.clients.models import Client, CashInstruction
from sharekiosk_backend.users.tests.factories import UserFactory
from ..api.serializers import HoldingsSerializerV1
from ...registry.models import Holdings
from ...clients.tests.factories import IndividualClientFactory, CashInstructionFactory
from ...registry import tasks


# TODO: Implement test case once sample response from server is available.
@pytest.mark.skip("Need sample response from registry server for tests")
def test_save_registry_records(get_holdings_sample):
    client_count = tasks._save_registry_records(
        get_holdings_sample, HoldingsSerializerV1
    )

    assert client_count == 1
    assert Holdings.objects.all().count() == 3


# TODO: Implement test case once sample response from server is available.
@pytest.mark.skip("Need sample response from registry server for tests")
def test_get_positions(get_holdings_sample):
    with mock.patch(
        "sharekiosk_backend.registry.tasks.coreapi.Client.action",
        autospec=True,
        return_value=get_holdings_sample,
    ):
        assert len(Holdings.objects.all()) == 0

        IndividualClientFactory.create()
        assert tasks.pull_holdings(broker_id=connection.tenant.registry_id) == 1

        assert len(Holdings.objects.all()) == len(get_holdings_sample)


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


# TODO: Implement test case once sample response from server is available.
@pytest.mark.skip("Need sample response from registry server for tests")
def test_validate_registry_links_new_client(create_update_client_success):
    client = IndividualClientFactory.create(client_id=None, account_id=None)
    registry_client = create_update_client_success["Client"]

    tasks._validate_registry_links(client, registry_client)

    assert client.client_id == registry_client["ClientID"]
    assert client.account_id == registry_client["Account"]


# TODO: Implement test case once sample response from server is available.
@pytest.mark.skip("Need sample response from registry server for tests")
def test_validate_registry_links_existing_client(create_update_client_success):
    registry_client = create_update_client_success["Client"]
    client = IndividualClientFactory.create(
        client_id=registry_client["ClientID"], account_id=registry_client["Account"]
    )

    tasks._validate_registry_links(client, registry_client)

    assert client.client_id == registry_client["ClientID"]
    assert client.account_id == registry_client["Account"]


# TODO: Implement test case once sample response from server is available.
@pytest.mark.skip("Need sample response from registry server for tests")
def test_validate_registry_links_existing_client_mismatch(create_update_client_success):
    with pytest.raises(ValidationError):
        registry_client = create_update_client_success["Client"]
        client = IndividualClientFactory.create(
            client_id="123456", account_id=registry_client["Account"]
        )

        tasks._validate_registry_links(client, registry_client)


# TODO: Implement test case once sample response from server is available.
@pytest.mark.skip("Need sample response from registry server for tests")
def test_sync_registry_client_record_first_sync(create_update_client_success):
    with mock.patch(
        "sharekiosk_backend.registry.tasks.coreapi.Client.action",
        autospec=True,
        return_value=create_update_client_success,
    ):
        with mock.patch.object(auth.get_user_model(), "has_perm", return_value=True):
            registry_client = create_update_client_success["Client"]

            # New client that has never been synced.
            client = IndividualClientFactory.create(
                client_id=None, account_id=None, registry_sync_active=True
            )

            assert client.client_id is None
            assert client.account_id is None
            assert client.registry_sync_time is None

            tasks.sync_registry_client_record(client.id, connection.tenant.registry_id)

            client.refresh_from_db()

            assert client.client_id == registry_client["ClientID"]
            assert client.account_id == registry_client["Account"]
            assert client.registry_sync_time is not None
            assert client.has_been_synced is True


# TODO: Implement test case once sample response from server is available.
@pytest.mark.skip("Need sample response from registry server for tests")
def test_sync_registry_client_record_subsequent_sync(create_update_client_success):
    with mock.patch(
        "sharekiosk_backend.registry.tasks.coreapi.Client.action",
        autospec=True,
        return_value=create_update_client_success,
    ):
        with mock.patch.object(auth.get_user_model(), "has_perm", return_value=True):

            registry_client = create_update_client_success["Client"]

            sync_time = timezone.now()

            # Existing client that needs to be synced.
            client = IndividualClientFactory.create(
                client_id=registry_client["ClientID"],
                account_id=registry_client["Account"],
                registry_sync_active=True,
                registry_sync_time=sync_time,  # Simulate sync is out of date (i.e. < modified)
            )

            tasks.sync_registry_client_record(client.id, connection.tenant.registry_id)

            client.refresh_from_db()

            assert client.registry_sync_time > sync_time


# TODO: Implement test case once sample response from server is available.
@pytest.mark.skip("Need sample response from registry server for tests")
def test_submit_cash_instruction_success_sets_status_and_message(
    proto_client_individual_with_holdings, cash_instruction_withdrawal_success
):
    with mock.patch(
        "sharekiosk_backend.registry.tasks.coreapi.Client.action",
        autospec=True,
        return_value=cash_instruction_withdrawal_success,
    ):
        instruction = CashInstructionFactory.create(
            client=proto_client_individual_with_holdings,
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
    proto_client_individual_with_holdings, cash_instruction_withdrawal_failure
):
    with mock.patch(
        "sharekiosk_backend.registry.tasks.coreapi.Client.action",
        autospec=True,
        return_value=cash_instruction_withdrawal_failure,
    ):
        with pytest.raises(ResultError):
            instruction = CashInstructionFactory.create(
                client=proto_client_individual_with_holdings,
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

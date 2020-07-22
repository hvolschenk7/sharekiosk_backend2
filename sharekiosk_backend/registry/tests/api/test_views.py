import json

import pytest
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from rest_framework.test import force_authenticate

from sharekiosk_backend.clients.models import CashInstruction
from sharekiosk_backend.clients.tests.factories import (
    CashInstructionFactory,
    IndividualFactory,
)
from sharekiosk_backend.registry.api.views import AccountDetailAPIViewV2

from ...models import Transaction, Account
from ...tests.factories import TransactionFactory, AccountFactory
from ...api.views import (
    AccountsViewV2,
    RegistryConnectionStatusAPIViewV2,
    TransactionsAPIViewV2,
)
from ....core.models import ConnectionStatus
from ....core.tests.factories import ConnectionStatusFactory
from ....clients.tests.factories import IndividualClientFactory


class TestAccountViewV2:
    def test_get_unauthorized(self, rf, logged_in_user):
        request = rf.get("/api/v2/registry/accounts/")
        request.user = logged_in_user
        response = AccountsViewV2.as_view()(
            request, account_id=AccountFactory.create().id
        )
        assert response.status_code == 403

    def test_get_authorized_view(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Account)
        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_account", content_type=content_type)
        )

        account = AccountFactory.create()
        request = rf.get(f"/api/v2/registry/accounts/")
        request.user = logged_in_user
        response = AccountsViewV2.as_view()(request, account_id=account.id)
        assert response.status_code == 200

    def test_get_404(self, rf, admin_user):
        request = rf.get(f"/api/v2/registry/accounts/12345/")
        request.user = admin_user
        response = AccountsViewV2.as_view()(request, account_id="1234")
        assert response.status_code == 404


class TestTransactionsAPIViewV2:
    def test_get_unauthorized(self, rf, logged_in_user):
        request = rf.get("/api/v2/registry/transactions/")
        request.user = logged_in_user
        response = TransactionsAPIViewV2.as_view()(
            request, account_id=AccountFactory.create().id
        )
        assert response.status_code == 403

    def test_get_authorized_view(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Transaction)
        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="view_transaction", content_type=content_type
            )
        )

        transaction = TransactionFactory.create()
        request = rf.get(f"/api/v2/registry/transactions/")
        request.user = logged_in_user
        response = TransactionsAPIViewV2.as_view()(
            request, account_id=transaction.account_id
        )
        assert response.status_code == 200

    def test_get_404(self, rf, admin_user):
        request = rf.get(f"/api/v2/registry/transactions/")
        request.user = admin_user
        response = TransactionsAPIViewV2.as_view()(request, account_id="1234")
        assert response.status_code == 404


class TestRegistryConnectionStatusAPIViewV2:
    @pytest.mark.django_db(transaction=True)
    def test_get_404(self, rf, admin_user, request):

        ConnectionStatus.objects.all().delete()

        connection = ConnectionStatusFactory.create(
            status=ConnectionStatus.STATUS_CHOICES.online
        )
        request.addfinalizer(connection.delete)

        request = rf.get(f"/api/v2/registry/connection_status/")
        request.user = admin_user
        response = RegistryConnectionStatusAPIViewV2.as_view()(request)
        assert response.status_code == 404

    @pytest.mark.django_db(transaction=True)
    def test_get_online(self, rf, admin_user, request):
        connection = ConnectionStatusFactory.create(
            host=RegistryConnectionStatusAPIViewV2.host,
            port=RegistryConnectionStatusAPIViewV2.port,
            status=ConnectionStatus.STATUS_CHOICES.online,
        )
        request.addfinalizer(connection.delete)

        request = rf.get(f"/api/v2/registry/connection_status/")
        request.user = admin_user
        response = RegistryConnectionStatusAPIViewV2.as_view()(request)
        result = json.loads(response.rendered_content.decode("utf-8"))
        assert result["status"].lower() == "online"

    @pytest.mark.django_db(transaction=True)
    def test_get_offline(self, rf, admin_user, request):
        connection = ConnectionStatusFactory.create(
            host=RegistryConnectionStatusAPIViewV2.host,
            port=RegistryConnectionStatusAPIViewV2.port,
            status=ConnectionStatus.STATUS_CHOICES.offline,
        )
        request.addfinalizer(connection.delete)

        request = rf.get(f"/api/v2/registry/connection_status/")
        request.user = admin_user
        response = RegistryConnectionStatusAPIViewV2.as_view()(request)
        result = json.loads(response.rendered_content.decode("utf-8"))
        assert result["status"].lower() == "offline"

    @pytest.mark.django_db(transaction=True)
    def test_get_timeout(self, rf, admin_user, request):
        connection = ConnectionStatusFactory.create(
            host=RegistryConnectionStatusAPIViewV2.host,
            port=RegistryConnectionStatusAPIViewV2.port,
            status=ConnectionStatus.STATUS_CHOICES.timeout,
        )
        request.addfinalizer(connection.delete)

        request = rf.get(f"/api/v2/registry/connection_status/")
        request.user = admin_user
        response = RegistryConnectionStatusAPIViewV2.as_view()(request)
        result = json.loads(response.rendered_content.decode("utf-8"))
        assert result["status"].lower() == "timeout"


class TestAccountDetailAPIViewV2:
    def test_get_unauthorized(self, api_rf, api_user):
        request = api_rf.get(f"/api/v2/account_detail/")
        response = AccountDetailAPIViewV2.as_view()(request)

        assert response.status_code == 401

    def test_get_no_client_assigned_to_user_results_in_failure(self, api_rf, api_user):
        request = api_rf.get(f"/api/v2/account_detail/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = AccountDetailAPIViewV2.as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "no_clients_assigned_to_user"

    @pytest.mark.django_db
    def test_get_client_not_fica_compliant_results_in_failure(
        self, api_rf, api_user, request
    ):
        individual = IndividualFactory.create(fica_compliant=False)
        client = IndividualClientFactory.create(
            user=api_user, juristic_person_individual_id=individual.id
        )
        account = AccountFactory.create(client=client)
        request.addfinalizer(account.client.delete)
        request.addfinalizer(account.delete)

        request = api_rf.get(f"/api/v2/account_detail/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = AccountDetailAPIViewV2.as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "client_not_fica_compliant"

    @pytest.mark.django_db
    def test_no_registry_account_available_returns_zero_balances(
        self, api_rf, api_user, request
    ):
        individual = IndividualFactory.create(fica_compliant=True)
        client = IndividualClientFactory.create(
            user=api_user, juristic_person_individual_id=individual.id
        )
        account = AccountFactory.create(client=client)
        request.addfinalizer(account.client.delete)
        request.addfinalizer(account.delete)

        request = api_rf.get(f"/api/v2/account_detail/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = AccountDetailAPIViewV2.as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is True
        assert result["data"]["cash_balance"] == "0.00"
        assert result["data"]["cash_available_to_trade"] == "0.00"
        assert result["data"]["broker"]["balance"] == "0.00"
        assert result["data"]["registry"]["balance"] == "0.00"

    def test_get_retrieves_registry_account_and_unreconciled_backend_cash(
        self, api_rf, api_user, client_individual_with_account_and_positions, request
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        withdrawal = CashInstructionFactory.create(  # Add new un-reconciled withdrawal
            account=client_individual_with_account_and_positions.account,
            type=CashInstruction.TYPE_CHOICES.withdraw,
            amount=10.00,
            status=CashInstruction.STATUS_CHOICES.new,
        )
        request.addfinalizer(withdrawal.delete)

        deposit = CashInstructionFactory.create(  # Add pending un-reconciled deposit
            account=client_individual_with_account_and_positions.account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            amount=1000.00,
            status=CashInstruction.STATUS_CHOICES.pending,
        )
        request.addfinalizer(deposit.delete)

        request = api_rf.get(f"/api/v2/account_detail/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = AccountDetailAPIViewV2.as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is True
        assert result["data"]["cash_balance"] == "1090.00"
        assert result["data"]["cash_available_to_trade"] == "40.00"

        assert result["data"]["registry"]["balance"] == "100.00"
        assert result["data"]["registry"]["locked"] == "50.00"
        assert result["data"]["registry"]["available"] == "50.00"

        assert result["data"]["broker"]["balance"] == "100.00"
        assert result["data"]["broker"]["locked"] == "0.00"
        assert result["data"]["broker"]["available"] == "50.00"

        assert result["data"]["cash_movement"]["unreconciled_deposits"] == "1000.00"
        assert result["data"]["cash_movement"]["unreconciled_withdrawals"] == "-10.00"
        assert result["data"]["cash_movement"]["unreconciled_balance"] == "990.00"

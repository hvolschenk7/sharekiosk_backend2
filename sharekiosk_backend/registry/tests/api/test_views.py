import json

from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from rest_framework.test import force_authenticate

from sharekiosk_backend.clients.models import CashInstruction
from sharekiosk_backend.clients.tests.factories import (
    CashInstructionFactory,
    IndividualFactory,
)
from sharekiosk_backend.registry.api.views import HoldingsDetailAPIViewV2

from ...models import Holdings, Transaction
from ...tests.factories import HoldingsFactory, TransactionFactory
from ...api.views import (
    AccountHoldingsViewV2,
    RegistryConnectionStatusAPIViewV2,
    TransactionsAPIViewV2,
)
from ....core.models import ConnectionStatus
from ....core.tests.factories import ConnectionStatusFactory
from ....clients.tests.factories import IndividualClientFactory


class TestAccountHoldingsViewV2:
    def test_get_unauthorized(self, rf, logged_in_user):
        request = rf.get("/api/v2/registry/holdings/")
        request.user = logged_in_user
        response = AccountHoldingsViewV2.as_view()(
            request, account_id=IndividualClientFactory.create().account_id
        )
        assert response.status_code == 403

    def test_get_authorized_view(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Holdings)
        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_holdings", content_type=content_type)
        )

        holdings = HoldingsFactory.create()
        request = rf.get(f"/api/v2/registry/holdings/")
        request.user = logged_in_user
        response = AccountHoldingsViewV2.as_view()(
            request, account_id=holdings.account_id
        )
        assert response.status_code == 200

    def test_get_404(self, rf, admin_user, get_holdings_sample):
        request = rf.get(f"/api/v2/registry/holdings/12345/")
        request.user = admin_user
        response = AccountHoldingsViewV2.as_view()(request, account_id="1234")
        assert response.status_code == 404


class TestTransactionsAPIViewV2:
    def test_get_unauthorized(self, rf, logged_in_user):
        request = rf.get("/api/v2/registry/transactions/")
        request.user = logged_in_user
        response = TransactionsAPIViewV2.as_view()(
            request, account_id=IndividualClientFactory.create().account_id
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

    def test_get_404(self, rf, admin_user, get_transactions_sample):
        request = rf.get(f"/api/v2/registry/transactions/")
        request.user = admin_user
        response = TransactionsAPIViewV2.as_view()(request, account_id="1234")
        assert response.status_code == 404


class TestRegistryConnectionStatusAPIViewV2:
    def test_get_404(self, rf, admin_user):
        ConnectionStatusFactory.create(status=ConnectionStatus.STATUS_CHOICES.online)
        request = rf.get(f"/api/v2/registry/connection_status/")
        request.user = admin_user
        response = RegistryConnectionStatusAPIViewV2.as_view()(request)
        assert response.status_code == 404

    def test_get_online(self, rf, admin_user):
        ConnectionStatusFactory.create(
            host=RegistryConnectionStatusAPIViewV2.host,
            port=RegistryConnectionStatusAPIViewV2.port,
            status=ConnectionStatus.STATUS_CHOICES.online,
        )
        request = rf.get(f"/api/v2/registry/connection_status/")
        request.user = admin_user
        response = RegistryConnectionStatusAPIViewV2.as_view()(request)
        result = json.loads(response.rendered_content.decode("utf-8"))
        assert result["status"].lower() == "online"

    def test_get_offline(self, rf, admin_user):
        ConnectionStatusFactory.create(
            host=RegistryConnectionStatusAPIViewV2.host,
            port=RegistryConnectionStatusAPIViewV2.port,
            status=ConnectionStatus.STATUS_CHOICES.offline,
        )
        request = rf.get(f"/api/v2/registry/connection_status/")
        request.user = admin_user
        response = RegistryConnectionStatusAPIViewV2.as_view()(request)
        result = json.loads(response.rendered_content.decode("utf-8"))
        assert result["status"].lower() == "offline"

    def test_get_timeout(self, rf, admin_user):
        ConnectionStatusFactory.create(
            host=RegistryConnectionStatusAPIViewV2.host,
            port=RegistryConnectionStatusAPIViewV2.port,
            status=ConnectionStatus.STATUS_CHOICES.timeout,
        )
        request = rf.get(f"/api/v2/registry/connection_status/")
        request.user = admin_user
        response = RegistryConnectionStatusAPIViewV2.as_view()(request)
        result = json.loads(response.rendered_content.decode("utf-8"))
        assert result["status"].lower() == "timeout"


class TestHoldingsDetailAPIViewV2:
    def test_get_unauthorized(self, api_rf, api_user):
        request = api_rf.get(f"/api/v2/holdings_detail/")
        response = HoldingsDetailAPIViewV2.as_view()(request)

        assert response.status_code == 401

    def test_get_no_client_assigned_to_user_results_in_failure(self, api_rf, api_user):
        request = api_rf.get(f"/api/v2/holdings_detail/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = HoldingsDetailAPIViewV2.as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "no_clients_assigned_to_user"

    def test_no_registry_holdings_available_returns_zero_balances(
        self, api_rf, api_user
    ):
        individual = IndividualFactory.create()
        IndividualClientFactory.create(
            user=api_user, juristic_person_individual_id=individual.id
        )
        request = api_rf.get(f"/api/v2/holdings_detail/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = HoldingsDetailAPIViewV2.as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is True
        assert result["data"]["cash_balance"] == "0.00"
        assert result["data"]["cash_available_to_trade"] == "0.00"
        assert result["data"]["broker"]["balance"] == "0.00"
        assert result["data"]["registry"]["balance"] == "0.00"

    def test_get_retrieves_registry_holdings_and_unreconciled_backend_cash(
        self, api_rf, api_user, proto_client_individual_with_holdings
    ):
        proto_client_individual_with_holdings.user = api_user
        proto_client_individual_with_holdings.save()

        CashInstructionFactory.create(  # Add new un-reconciled withdrawal
            client=proto_client_individual_with_holdings,
            instruction_type=CashInstruction.TYPE_CHOICES.withdraw,
            amount=10.00,
            status=CashInstruction.STATUS_CHOICES.new,
        )

        CashInstructionFactory.create(  # Add pending un-reconciled deposit
            client=proto_client_individual_with_holdings,
            instruction_type=CashInstruction.TYPE_CHOICES.deposit,
            amount=1000.00,
            status=CashInstruction.STATUS_CHOICES.pending,
        )

        request = api_rf.get(f"/api/v2/holdings_detail/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = HoldingsDetailAPIViewV2.as_view()(request)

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

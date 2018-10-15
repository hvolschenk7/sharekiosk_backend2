import json

from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType

from ...models import Holdings, Transaction
from ...tests.factories import HoldingsFactory, TransactionFactory
from ...api.views import (
    AccountHoldingsViewV1,
    RegistryConnectionStatusViewV1,
    TransactionsViewV1,
)
from ....core.models import ConnectionStatus
from ....core.tests.factories import ConnectionStatusFactory
from ....clients.tests.factories import IndividualClientFactory


class TestAccountHoldingsViewV1:
    def test_get_unauthorized(self, rf, logged_in_user):
        request = rf.get("/api/v1/registry/holdings/")
        request.user = logged_in_user
        response = AccountHoldingsViewV1.as_view()(
            request, account_id=IndividualClientFactory.create().account_id
        )
        assert response.status_code == 403

    def test_get_authorized_view(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Holdings)
        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_holdings", content_type=content_type)
        )

        holdings = HoldingsFactory.create()
        request = rf.get(f"/api/v1/registry/holdings/")
        request.user = logged_in_user
        response = AccountHoldingsViewV1.as_view()(
            request, account_id=holdings.account_id
        )
        assert response.status_code == 200

    def test_get_404(self, rf, admin_user, get_holdings_sample):
        request = rf.get(f"/api/v1/registry/holdings/12345/")
        request.user = admin_user
        response = AccountHoldingsViewV1.as_view()(request, account_id="1234")
        assert response.status_code == 404


class TestTransactionsViewV1:
    def test_get_unauthorized(self, rf, logged_in_user):
        request = rf.get("/api/v1/registry/transactions/")
        request.user = logged_in_user
        response = TransactionsViewV1.as_view()(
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
        request = rf.get(f"/api/v1/registry/transactions/")
        request.user = logged_in_user
        response = TransactionsViewV1.as_view()(
            request, account_id=transaction.account_id
        )
        assert response.status_code == 200

    def test_get_404(self, rf, admin_user, get_transactions_sample):
        request = rf.get(f"/api/v1/registry/transactions/")
        request.user = admin_user
        response = TransactionsViewV1.as_view()(request, account_id="1234")
        assert response.status_code == 404


class TestRegistryConnectionStatusView:
    def test_get_404(self, rf, admin_user):
        ConnectionStatusFactory.create(status=ConnectionStatus.STATUS_CHOICES.online)
        request = rf.get(f"/api/v1/registry/connection_status/")
        request.user = admin_user
        response = RegistryConnectionStatusViewV1.as_view()(request)
        assert response.status_code == 404

    def test_get_online(self, rf, admin_user):
        ConnectionStatusFactory.create(
            host=RegistryConnectionStatusViewV1.host,
            port=RegistryConnectionStatusViewV1.port,
            status=ConnectionStatus.STATUS_CHOICES.online,
        )
        request = rf.get(f"/api/v1/registry/connection_status/")
        request.user = admin_user
        response = RegistryConnectionStatusViewV1.as_view()(request)
        result = json.loads(response.rendered_content.decode("utf-8"))
        assert result["status"].lower() == "online"

    def test_get_offline(self, rf, admin_user):
        ConnectionStatusFactory.create(
            host=RegistryConnectionStatusViewV1.host,
            port=RegistryConnectionStatusViewV1.port,
            status=ConnectionStatus.STATUS_CHOICES.offline,
        )
        request = rf.get(f"/api/v1/registry/connection_status/")
        request.user = admin_user
        response = RegistryConnectionStatusViewV1.as_view()(request)
        result = json.loads(response.rendered_content.decode("utf-8"))
        assert result["status"].lower() == "offline"

    def test_get_timeout(self, rf, admin_user):
        ConnectionStatusFactory.create(
            host=RegistryConnectionStatusViewV1.host,
            port=RegistryConnectionStatusViewV1.port,
            status=ConnectionStatus.STATUS_CHOICES.timeout,
        )
        request = rf.get(f"/api/v1/registry/connection_status/")
        request.user = admin_user
        response = RegistryConnectionStatusViewV1.as_view()(request)
        result = json.loads(response.rendered_content.decode("utf-8"))
        assert result["status"].lower() == "timeout"

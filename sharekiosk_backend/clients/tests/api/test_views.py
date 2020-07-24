import datetime
import json
from decimal import Decimal
from unittest import mock

import pytest
import uuid

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import SuspiciousOperation
from django.utils import timezone
from rest_framework.test import force_authenticate

from sharekiosk_backend.clients.api.serializers.core import (
    ClientSerializerV2,
    DocumentSerializerV2,
)
from sharekiosk_backend.core import utils
from sharekiosk_backend.market.models import Security
from sharekiosk_backend.market.tests.factories import SecurityFactory
from sharekiosk_backend.registry.tests.factories import AccountFactory
from ...models import (
    Client,
    JURISTIC_PERSON_INDIVIDUAL,
    Individual,
    CashInstruction,
    MarketOrder,
    JURISTIC_PERSON_COMPANY,
    JURISTIC_PERSON_TRUST,
)
from ..factories import (
    IndividualClientFactory,
    CompanyClientFactory,
    TrustClientFactory,
    DocumentFactory,
    DocumentTypeFactory,
    IndividualFactory,
    MarketOrderFactory,
)
from ...api.views import (
    RetrieveClientNameAPIViewV2,
    RetrieveUpdateUserClientAPIViewV2,
    FicaUploadAPIViewV2,
    CreateCashInstructionAPIViewV2,
    CashAvailableToTradeAPIViewV2,
    ClientPortfolioAPIViewV2,
    ListClientOrdersAPIViewV2,
    CancelClientOrderAPIViewV2,
    RetrieveClientOrderDetailAPIViewV2,
    RetrieveGoodTillDateChoicesAPIViewV2,
    CreateMarketOrderAPIViewV2,
    AvailableToSellAPIViewV2,
    ClientPortfolioAssetAllocationAPIViewV2,
    CreateClientAPIViewV2,
    RetrieveClientAPIViewV2,
)


class TestCancelClientOrderAPIViewV2:
    @pytest.mark.django_db
    def test_get_not_allowed(
        self, api_rf, api_user, client_individual_with_account_and_positions
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        request = api_rf.get(f"/api/v2/orders/cancel/{uuid.uuid4().hex}/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CancelClientOrderAPIViewV2.as_view()(request)

        assert response.status_code == 405

    def test_post_unauthorized(self, api_rf, api_user):
        uuid_ = uuid.uuid4().hex
        request = api_rf.post(f"/api/v2/orders/cancel/{uuid_}/", data={})
        response = CancelClientOrderAPIViewV2.as_view()(request, id=uuid_)

        assert response.status_code == 401

    def test_post_no_client_account(self, api_rf, api_user):
        uuid_ = uuid.uuid4().hex
        request = api_rf.post(f"/api/v2/orders/cancel/{uuid_}/", data={})
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CancelClientOrderAPIViewV2.as_view()(request, uuid_)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200
        assert result["success"] is False
        assert (
            result["message"] == "Could not find a Client record linked to this User."
        )

    @pytest.mark.django_db
    def test_post_order_does_not_exist(
        self, api_rf, api_user, client_individual_with_account_and_positions
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        uuid_ = uuid.uuid4().hex
        request = api_rf.post(f"/api/v2/orders/cancel/{uuid_}/", data={})

        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CancelClientOrderAPIViewV2.as_view()(request, id=uuid_)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200
        assert result["success"] is False
        assert result["message"] == "No MarketOrder matches the given query."
        assert result["data"][0]["detail"] == uuid_

    @pytest.mark.django_db
    def test_post_order_does_not_belong_to_user_raises_exception(
        self,
        api_rf,
        api_user,
        client_individual_with_account_and_positions,
        fee_fixtures,
        request,
    ):
        with pytest.raises(SuspiciousOperation):
            client_individual_with_account_and_positions.user = api_user
            client_individual_with_account_and_positions.save()

            order = MarketOrderFactory.create()
            request.addfinalizer(order.delete)

            request = api_rf.post(f"/api/v2/orders/cancel/{order.id}/", data={})

            force_authenticate(request, user=api_user, token=api_user.auth_token)

            CancelClientOrderAPIViewV2.as_view()(request, id=order.id)

    @pytest.mark.django_db
    def test_post_cancels_order(
        self,
        api_rf,
        api_user,
        client_individual_with_account_and_positions,
        fee_fixtures,
        request,
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        order = MarketOrderFactory.create(
            account=client_individual_with_account_and_positions.account,
            status=MarketOrder.STATUS_CHOICES.booked,
        )
        request.addfinalizer(order.delete)

        request = api_rf.post(f"/api/v2/orders/cancel/{order.id}/", data={})

        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CancelClientOrderAPIViewV2.as_view()(request, id=order.id)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200

        assert result["success"] is True
        assert result["message"] == "Order has been cancelled!"


class TestCreateCashInstructionAPIViewV2:
    @pytest.mark.django_db
    def test_post_unauthorized(
        self, api_rf, api_user, client_individual_with_account_and_positions
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        request = api_rf.post(
            f"/api/v2/cash/instruction/create/",
            data={},
            content_type="application/json",
        )
        response = CreateCashInstructionAPIViewV2.as_view()(request)

        assert response.status_code == 401

    def test_post_invalid_account_id_results_in_failure(self, api_rf, api_user):
        data = {
            "account": "1234567890",
            "type": CashInstruction.TYPE_CHOICES.deposit,
            "amount": "123.45",
        }

        request = api_rf.post(
            f"/api/v2/cash/instruction/create/",
            data=json.dumps(data),
            content_type="application/json",
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CreateCashInstructionAPIViewV2.as_view()(request)
        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "no_clients_assigned_to_user"

    def test_post_deposit_creates_instance_and_returns_correct_data_structure(
        self, api_rf, api_user
    ):
        client = CompanyClientFactory.create(
            user=api_user, juristic_person_company__fica_compliant=True
        )
        account = AccountFactory.create(client=client)

        data = {
            "account": account.id,
            "type": CashInstruction.TYPE_CHOICES.deposit,
            "amount": "123.45",
        }

        request = api_rf.post(
            f"/api/v2/cash/instruction/create/",
            data=json.dumps(data),
            content_type="application/json",
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CreateCashInstructionAPIViewV2.as_view()(request)
        assert response.status_code == 200

        assert CashInstruction.objects.filter(account_id=account.id).exists()

        result = json.loads(response.content)
        assert result["success"] is True

        assert result["data"]["account"] == account.id
        assert result["data"]["type"] == CashInstruction.TYPE_CHOICES[1]
        assert result["data"]["amount"] == "123.45"

    @pytest.mark.django_db
    def test_post_withdrawal_fails_if_amount_exceeds_cash_available(
        self,
        transactional_db,
        api_rf,
        api_user,
        client_individual_with_account_and_positions,
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        data = {
            "account": client_individual_with_account_and_positions.account_id,
            "type": CashInstruction.TYPE_CHOICES.withdraw,
            "amount": "123.45",
        }

        request = api_rf.post(
            f"/api/v2/cash/instruction/create/",
            data=json.dumps(data),
            content_type="application/json",
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CreateCashInstructionAPIViewV2.as_view()(request)
        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False

        assert result["data"][0]["code"] == "insufficient_funds"


class TestCashAvailableToTradeAPIViewV2:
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

        request = api_rf.get(f"/api/v2/cash/available_to_trade/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CashAvailableToTradeAPIViewV2.as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "client_not_fica_compliant"


class TestCreateMarketOrderAPIViewV2:
    def test_post_unauthorized(self, api_rf, api_user):
        request = api_rf.post(
            f"/api/v2/market/order/", data={}, content_type="application/json"
        )
        response = CreateMarketOrderAPIViewV2.as_view()(request)

        assert response.status_code == 401

    @pytest.mark.django_db
    def test_post_creates_instance_and_returns_correct_data_structure(
        self,
        api_rf,
        api_user,
        fee_fixtures,
        client_individual_with_account_and_positions,
        request,
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        security = SecurityFactory.create()
        data = {
            "account": client_individual_with_account_and_positions.account_id,
            "security": security.id,
            "price": "1.00",
            "quantity": "1",
            "side": MarketOrder.SIDE_CHOICES.buy,
        }

        api_request = api_rf.post(
            f"/api/v2/market/order/create/",
            data=json.dumps(data),
            content_type="application/json",
        )
        force_authenticate(api_request, user=api_user, token=api_user.auth_token)

        response = CreateMarketOrderAPIViewV2.as_view()(api_request)
        assert response.status_code == 200

        order = MarketOrder.objects.get(
            account_id=client_individual_with_account_and_positions.account_id
        )
        request.addfinalizer(order.delete)

        result = json.loads(response.content)
        assert result["success"] is True

        assert (
            result["data"]["account"]
            == client_individual_with_account_and_positions.account_id
        )
        assert result["data"]["side"] == MarketOrder.SIDE_CHOICES.buy
        assert result["data"]["price"] == "1.00"
        assert result["data"]["quantity"] == "1.00"

    def test_post_buy_fails_if_value_exceeds_cash_available(
        self,
        api_rf,
        api_user,
        fee_fixtures,
        client_individual_with_account_and_positions,
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        security = SecurityFactory.create()
        data = {
            "account": client_individual_with_account_and_positions.account_id,
            "security": security.id,
            "price": utils.render_value(
                client_individual_with_account_and_positions.cash_available_to_trade
                + Decimal(1.00)
            ),
            "quantity": "100",
            "side": MarketOrder.SIDE_CHOICES.buy,
        }

        request = api_rf.post(
            f"/api/v2/market/order/create/",
            data=json.dumps(data),
            content_type="application/json",
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CreateMarketOrderAPIViewV2.as_view()(request)
        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "insufficient_cash"

    def test_post_sell_fails_if_quantity_exceeds_holdings_available(
        self, api_rf, api_user, client_individual_with_account_and_positions
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        positions = client_individual_with_account_and_positions.positions[0]

        data = {
            "account": client_individual_with_account_and_positions.account_id,
            "security": positions.security_id,
            "price": "3.75",
            "quantity": utils.render_value(positions.available + Decimal(1.00)),
            "side": MarketOrder.SIDE_CHOICES.sell,
        }

        request = api_rf.post(
            f"/api/v2/market/order/create/",
            data=json.dumps(data),
            content_type="application/json",
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CreateMarketOrderAPIViewV2.as_view()(request)
        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "insufficient_position"

    @pytest.mark.django_db
    def test_post_sell_fails_if_security_not_held(
        self, api_rf, api_user, client_individual_with_account_and_positions, request
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        security = SecurityFactory.create()
        request.addfinalizer(security.delete)
        data = {
            "account": client_individual_with_account_and_positions.account_id,
            "security": security.id,
            "price": "3.75",
            "quantity": "100",
            "side": MarketOrder.SIDE_CHOICES.sell,
        }

        request = api_rf.post(
            f"/api/v2/market/order/create/",
            data=json.dumps(data),
            content_type="application/json",
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CreateMarketOrderAPIViewV2.as_view()(request)
        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "no_position_available"


class TestAvailableToSellAPIViewV2:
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

        security = SecurityFactory.create()
        request.addfinalizer(security.delete)

        request = api_rf.get(f"/api/v2/market/available_to_sell/{security.id}")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = AvailableToSellAPIViewV2.as_view()(request, security_id=security.id)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "client_not_fica_compliant"


class TestsCreateClientAPIViewV2:
    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_post_creates_instance_and_returns_correct_data_structure(
        self, api_rf, api_user, client_factories
    ):
        with mock.patch.object(get_user_model(), "has_perm", return_value=True):
            factory_params = {}
            if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
                factory_params[
                    "juristic_person_individual__identifier"
                ] = "7703175014085"

            client = client_factories.build(**factory_params)
            serializer = ClientSerializerV2(client)

            form_data = serializer.flat_data
            form_data["password"] = "test123!!!"

            request = api_rf.post(
                f"/api/v2/client/create/",
                data=json.dumps(form_data),
                content_type="application/json",
            )

            response = CreateClientAPIViewV2.as_view()(request)
            assert response.status_code == 200

            result = json.loads(response.content)
            assert result["success"] is True

            if client.is_individual:
                assert Client.objects.filter(
                    juristic_person_individual__identifier=client.juristic_person.identifier
                ).exists()

            elif client.is_company:
                assert Client.objects.filter(
                    juristic_person_company__registration_number=client.juristic_person.identifier
                ).exists()

            elif client.is_trust:
                assert Client.objects.filter(
                    juristic_person_trust__trust_number=client.juristic_person.identifier
                ).exists()

            result_data = result["data"][0]

            # Don't compare read-only fields
            read_only_fields = [
                "uuid",
                "client_id",
                "account_id",
                "created",
                "created_by",
                "modified",
                "modified_by",
            ]

            for field_name in list(result_data.keys()):
                if any(
                    field_name.endswith(read_only_field)
                    for read_only_field in read_only_fields
                ):
                    del result_data[field_name]

            flat_data = serializer.flat_data
            # Don't compare read-only fields
            for field_name in list(flat_data.keys()):
                if any(
                    field_name.endswith(read_only_field)
                    for read_only_field in read_only_fields
                ):
                    del flat_data[field_name]

            assert result_data == flat_data


class TestFicaUploadAPIViewV2:
    def test_post_creates_document_and_saves_file(self, api_rf, fica_document_data):
        document_type = DocumentTypeFactory()
        document_type.juristic_person_type.add(
            ContentType.objects.get_for_model(Individual)
        )

        document = DocumentFactory.build(
            type=document_type, juristic_person_individual=IndividualFactory.create()
        )
        serializer = DocumentSerializerV2(document)

        data = serializer.data
        data = {**data, **fica_document_data}

        request = api_rf.post(
            f"/api/v2/fica/upload/",
            data=json.dumps(data),
            content_type="application/json",
        )

        response = FicaUploadAPIViewV2.as_view()(request)
        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is True


class TestRetrieveClientAPIViews:
    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_get_unauthorized(self, api_rf, api_user, client_factories):
        factory_params = {}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client = client_factories.create(**factory_params)

        request = api_rf.get(f"/api/v2/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientAPIViewV2.as_view()(request, uuid=client.uuid)

        assert response.status_code == 403

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_get_authorized_view(self, api_rf, api_user, client_factories):
        factory_params = {}
        if isinstance(client_factories, IndividualClientFactory):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client = client_factories.create(**factory_params)

        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        request = api_rf.get(f"/api/v2/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientAPIViewV2.as_view()(request, uuid=client.uuid)

        assert response.status_code == 200

    def test_get_404(self, api_rf, api_user):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        request = api_rf.get(f"/api/v2/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientAPIViewV2.as_view()(request, uuid="1234")

        assert response.status_code == 404

    def test_get(self, api_rf, api_user):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        client = IndividualClientFactory.create()

        request = api_rf.get(f"/api/v2/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientAPIViewV2.as_view()(request, uuid=client.uuid)

        assert (
            response.data["juristic_person"]["identifier"]
            == client.juristic_person.identifier
        )


class TestListClientOrdersAPIViewV2:
    @pytest.mark.djanog_db
    def test_get_not_allowed(
        self, api_rf, api_user, client_individual_with_account_and_positions
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        request = api_rf.get("/api/v2/orders/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ListClientOrdersAPIViewV2.as_view()(request)

        assert response.status_code == 405

    def test_post_unauthorized(self, api_rf, api_user):
        request = api_rf.post(
            "/api/v2/orders/", data={}, content_type="application/json"
        )
        response = ListClientOrdersAPIViewV2.as_view()(request)

        assert response.status_code == 401

    def test_post_authorized_view(self, api_rf, api_user):
        request = api_rf.post(
            "/api/v2/orders/", data={}, content_type="application/json"
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ListClientOrdersAPIViewV2.as_view()(request)

        assert response.status_code == 200

    def test_post_no_client_account(self, api_rf, api_user):
        request = api_rf.post(
            "/api/v2/orders/", data={}, content_type="application/json"
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ListClientOrdersAPIViewV2.as_view()(request)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200
        assert result["success"] is False
        assert (
            result["message"] == "Could not find a Client record linked to this User."
        )

    @pytest.mark.django_db
    def test_post_no_orders(
        self,
        api_rf,
        api_user,
        fee_fixtures,
        client_individual_with_account_and_positions,
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        request = api_rf.post(
            "/api/v2/orders/", data={}, content_type="application/json"
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ListClientOrdersAPIViewV2.as_view()(request)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200
        assert result["success"] is True
        assert result["message"] == "Successfully retrieved orders for client."
        assert len(result["data"]) == 0

    @pytest.mark.django_db
    def test_post_orders_all(
        self,
        api_rf,
        api_user,
        fee_fixtures,
        client_individual_with_account_and_positions,
        request,
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        orders = MarketOrderFactory.create_batch(
            3, account=client_individual_with_account_and_positions.account
        )

        for order in orders:
            request.addfinalizer(order.delete)

        request = api_rf.post(
            "/api/v2/orders/", data={}, content_type="application/json"
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ListClientOrdersAPIViewV2.as_view()(request)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200

        assert result["success"] is True
        data = result["data"]

        assert len(data) == 3

    @pytest.mark.django_db
    def test_post_orders_filter(
        self,
        api_rf,
        api_user,
        fee_fixtures,
        client_individual_with_account_and_positions,
        request,
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        now = timezone.now()
        transact_time = now + datetime.timedelta(seconds=1)

        start_date = now.strftime("%Y-%m-%dT%H:%M:%S.%f%z")

        booked = MarketOrderFactory.create_batch(
            2,
            status=MarketOrder.STATUS_CHOICES.booked,
            account=client_individual_with_account_and_positions.account,
        )
        for instance in booked:
            request.addfinalizer(instance.delete)

        new = MarketOrderFactory.create(
            status=MarketOrder.STATUS_CHOICES.new,
            account=client_individual_with_account_and_positions.account,
            transact_time=transact_time,
        )
        request.addfinalizer(new.delete)

        request = api_rf.post(
            "/api/v2/orders/",
            data=json.dumps(
                {"status": MarketOrder.STATUS_CHOICES.new, "start_date": start_date}
            ),
            content_type="application/json",
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ListClientOrdersAPIViewV2.as_view()(request)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200

        assert result["success"] is True
        data = result["data"]

        assert len(data) == 1


class TestRetrieveUpdateUserClientAPIViews:
    def test_get_unauthorized_view(self, api_rf):
        request = api_rf.get(f"/api/v2/user/")
        response = RetrieveUpdateUserClientAPIViewV2.as_view()(request)

        assert response.status_code == 401

    def test_put_unauthorized_view_fails_if_user_does_not_exist(self, api_rf):
        request = api_rf.put(f"/api/v2/user/", data={})
        response = RetrieveUpdateUserClientAPIViewV2.as_view()(request)

        assert response.status_code == 401

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_get_authorized_view(self, api_rf, api_user, client_factories):
        factory_params = {"user": api_user}
        if isinstance(client_factories, IndividualClientFactory):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client_factories.create(**factory_params)

        request = api_rf.get(f"/api/v2/user/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = RetrieveUpdateUserClientAPIViewV2.as_view()(request)

        assert response.status_code == 200

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_put_authorized_view_create_creates_instance_and_returns_correct_data_structure(
        self, api_rf, api_user, client_factories
    ):
        factory_params = {}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params["juristic_person_individual__identifier"] = "7703175014085"

        client = client_factories.build(**factory_params)

        if client.is_individual:
            assert not Client.objects.filter(
                juristic_person_individual__identifier=client.juristic_person.identifier
            ).exists()
        elif client.is_company:
            assert not Client.objects.filter(
                juristic_person_company__registration_number=client.juristic_person.identifier
            ).exists()
        elif client.is_trust:
            assert not Client.objects.filter(
                juristic_person_trust__trust_number=client.juristic_person.identifier
            ).exists()

        serializer = RetrieveUpdateUserClientAPIViewV2.serializer_class(client)
        request = api_rf.put(
            f"/api/v2/user/",
            data=json.dumps(serializer.data),
            content_type="application/json",
        )

        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = RetrieveUpdateUserClientAPIViewV2.as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is True

        if client.is_individual:
            assert Client.objects.filter(
                juristic_person_individual__identifier=client.juristic_person.identifier
            ).exists()
            identifier = result["data"]["juristic_person"]["identifier"]

        elif client.is_company:
            assert Client.objects.filter(
                juristic_person_company__registration_number=client.juristic_person.identifier
            ).exists()
            identifier = result["data"]["juristic_person"]["registration_number"]

        elif client.is_trust:
            assert Client.objects.filter(
                juristic_person_trust__trust_number=client.juristic_person.identifier
            ).exists()
            identifier = result["data"]["juristic_person"]["trust_number"]

        assert identifier == client.juristic_person.identifier

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_put_authorized_view_update_updates_instance_and_returns_correct_data_structure(
        self, api_rf, api_user, client_factories
    ):
        factory_params = {"user": api_user}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client = client_factories.create(**factory_params)
        assert client.juristic_person.contact.first_name != "SomeUnusualFirstName"
        assert client.juristic_person.contact.last_name != "SomeUnusualLastName"

        serializer = RetrieveUpdateUserClientAPIViewV2.serializer_class(client)

        updated_data = serializer.data

        first_name_label = "first_name"
        last_name_label = "last_name"

        updated_data["juristic_person"]["contact"][
            first_name_label
        ] = "SomeUnusualFirstName"
        updated_data["juristic_person"]["contact"][
            last_name_label
        ] = "SomeUnusualLastName"

        request = api_rf.put(
            f"/api/v2/user/",
            data=json.dumps(updated_data),
            content_type="application/json",
        )

        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = RetrieveUpdateUserClientAPIViewV2.as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is True
        assert (
            result["data"]["juristic_person"]["contact"][first_name_label]
            == "SomeUnusualFirstName"
        )

        if client.is_individual:
            db_client = Client.objects.get(
                juristic_person_individual__identifier=client.juristic_person.identifier
            )
            identifier = result["data"]["juristic_person"]["identifier"]

        elif client.is_company:
            db_client = Client.objects.get(
                juristic_person_company__registration_number=client.juristic_person.identifier
            )
            identifier = result["data"]["juristic_person"]["registration_number"]

        elif client.is_trust:
            db_client = Client.objects.get(
                juristic_person_trust__trust_number=client.juristic_person.identifier
            )
            identifier = result["data"]["juristic_person"]["trust_number"]

        assert identifier == client.juristic_person.identifier
        assert db_client.juristic_person.contact.first_name == "SomeUnusualFirstName"
        assert db_client.juristic_person.contact.last_name == "SomeUnusualLastName"

    def test_get_no_linked_client(self, api_rf, api_user):
        request = api_rf.get(f"/api/v2/user/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = RetrieveUpdateUserClientAPIViewV2.as_view()(request)

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "no_linked_client"

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_get(self, api_rf, api_user, client_factories):
        factory_params = {"user": api_user}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params["juristic_person_individual__identifier"] = "7703175014085"

        elif hasattr(client_factories, JURISTIC_PERSON_COMPANY):
            factory_params[
                "juristic_person_company__registration_number"
            ] = "123/456/78/9"

        elif hasattr(client_factories, JURISTIC_PERSON_TRUST):
            factory_params["juristic_person_trust__trust_number"] = "987/654/32/1"

        client = client_factories.create(**factory_params)

        request = api_rf.get(f"/api/v2/user/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = RetrieveUpdateUserClientAPIViewV2.as_view()(request)

        result = json.loads(response.content)
        assert result["success"] is True

        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            assert (
                result["data"]["juristic_person"]["identifier"]
                == client.juristic_person.identifier
            )

        elif hasattr(client_factories, JURISTIC_PERSON_COMPANY):
            assert (
                result["data"]["juristic_person"]["registration_number"]
                == client.juristic_person.identifier
            )

        elif hasattr(client_factories, JURISTIC_PERSON_TRUST):
            assert (
                result["data"]["juristic_person"]["trust_number"]
                == client.juristic_person.identifier
            )


class TestRetrieveGoodTillDateChoicesV2:
    def test_get_unauthorized(self, api_rf, api_user):
        request = api_rf.get("/api/v2/orders/good_till_date_choices/")
        response = RetrieveGoodTillDateChoicesAPIViewV2.as_view()(request)

        assert response.status_code == 401

    def test_get_authorized_view(self, api_rf, api_user):
        request = api_rf.get("/api/v2/good_till_date_choices/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveGoodTillDateChoicesAPIViewV2.as_view()(request)
        assert response.status_code == 200

    def test_get(self, api_rf, api_user):
        request = api_rf.get("/api/v2/good_till_date_choices/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveGoodTillDateChoicesAPIViewV2.as_view()(request)
        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is True
        assert len(result["data"]) == len(MarketOrder.GOOD_TILL_DATE_CHOICES)


class TestRetrieveClientNameAPIViewV2:
    def test_get_unauthorized(self, transactional_db, api_rf, api_user):
        request = api_rf.get("/api/v2/client_name/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientNameAPIViewV2.as_view()(
            request,
            account_id=IndividualClientFactory.create(
                juristic_person_individual__fica_compliant=True,
            ).account_id,
        )

        assert response.status_code == 403

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_get_authorized_view(
        self, transactional_db, api_rf, api_user, client_factories
    ):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        factory_params = {}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params["juristic_person_individual__identifier"] = "7703175014085"

        client = client_factories.create(**factory_params)
        client.juristic_person.fica_compliant = True
        client.save()

        request = api_rf.get("/api/v2/client_name/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientNameAPIViewV2.as_view()(
            request, account_id=client.account_id
        )

        assert response.status_code == 200

    def test_get_404(self, api_rf, api_user):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        request = api_rf.get("/api/v2/client_name/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientNameAPIViewV2.as_view()(request, uuid="1234")

        assert response.status_code == 404

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_get(self, transactional_db, api_rf, api_user, client_factories):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        factory_params = {}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params["juristic_person_individual__identifier"] = "7703175014085"

        client = client_factories.create(**factory_params)
        client.juristic_person.fica_compliant = True
        client.save()

        request = api_rf.get("/api/v2/client_name/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientNameAPIViewV2.as_view()(request, uuid=client.uuid)

        result = json.loads(response.content.decode("utf-8"))

        assert result["data"]["uuid"] == str(client.uuid)


class TestRetrieveClientOrderDetailViewV2:
    def test_get_unauthorized(self, api_rf, api_user):
        uuid_ = uuid.uuid4().hex
        request = api_rf.get(f"/api/v2/orders/detail/{uuid_}/")
        response = RetrieveClientOrderDetailAPIViewV2.as_view()(request, id=uuid_)

        assert response.status_code == 401

    @pytest.mark.django_db
    def test_get_order_does_not_exist(
        self, api_rf, api_user, client_individual_with_account_and_positions
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        uuid_ = uuid.uuid4().hex
        request = api_rf.get(f"/api/v2/orders/detail/{uuid_}/")

        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientOrderDetailAPIViewV2.as_view()(request, id=uuid_)
        assert response.status_code == 200

        result = json.loads(response.content.decode("utf-8"))
        assert result["success"] is False
        assert result["message"] == "No MarketOrder matches the given query."

    @pytest.mark.django_db
    def test_get_retrieves_order_details(
        self,
        api_rf,
        api_user,
        client_individual_with_account_and_positions,
        fee_fixtures,
        request,
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        positions = client_individual_with_account_and_positions.positions[0]
        security = Security.objects.get(id=positions.security_id)
        order = MarketOrderFactory.create(
            account=client_individual_with_account_and_positions.account,
            security=security,
        )
        request.addfinalizer(order.delete)

        request = api_rf.get(f"/api/v2/orders/detail/{order.id}/")

        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientOrderDetailAPIViewV2.as_view()(request, id=order.id)
        assert response.status_code == 200

        result = json.loads(response.content.decode("utf-8"))
        assert result["success"] is True


class TestClientPortfolioAPIViewV2:
    def test_get_unauthorized(self, api_rf, api_user):
        request = api_rf.get("/api/v2/portfolio/")
        response = ClientPortfolioAPIViewV2.as_view()(request)

        assert response.status_code == 401

    def test_get_authorized_view(self, api_rf, api_user):
        request = api_rf.get("/api/v2/portfolio/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ClientPortfolioAPIViewV2.as_view()(request)

        assert response.status_code == 200

    def test_get_no_client_account(self, api_rf, api_user):
        request = api_rf.get("/api/v2/portfolio/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ClientPortfolioAPIViewV2.as_view()(request)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200
        assert result["success"] is False
        assert (
            result["message"] == "Could not find a Client record linked to this User."
        )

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

        request = api_rf.get(f"/api/v2/portfolio/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ClientPortfolioAPIViewV2.as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "client_not_fica_compliant"

    @pytest.mark.skip("Weird client object creation inconsistency causes test to flake")
    def test_get_no_portfolio_holdings(self, api_rf, api_user):
        CompanyClientFactory.create(user=api_user)

        request = api_rf.get("/api/v2/portfolio/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ClientPortfolioAPIViewV2.as_view()(request)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200
        assert result["success"] is True
        data = result["data"]

        assert len(data["holdings"]) == 0
        assert data["base_cost"] == "0.00"
        assert data["valuation"] == "0.00"
        assert data["cash"] == "0.00"
        assert data["total_value"] == "0.00"

    @pytest.mark.django_db
    def test_get_portfolio_holdings(
        self, api_rf, api_user, client_individual_with_account_and_positions
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        request = api_rf.get("/api/v2/portfolio/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ClientPortfolioAPIViewV2.as_view()(request)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200

        assert result["success"] is True
        data = result["data"]

        assert len(data["holdings"]) == 1
        assert data["totals"]["base_cost"] == "0.00"
        assert data["totals"]["valuation"] == "0.00"
        assert data["cash"] == "100.00"
        assert data["totals"]["total_value"] == "100.00"


class TestClientPortfolioAssetAllocationAPIViewV2:
    def test_get_unauthorized(self, api_rf, api_user):
        request = api_rf.get("/api/v2/portfolio/asset_allocation/")
        response = ClientPortfolioAssetAllocationAPIViewV2.as_view()(request)

        assert response.status_code == 401

    def test_get_authorized_view(self, api_rf, api_user):
        request = api_rf.get("/api/v2/portfolio/asset_allocation/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ClientPortfolioAssetAllocationAPIViewV2.as_view()(request)

        assert response.status_code == 200

    def test_get_no_client_account(self, api_rf, api_user):
        request = api_rf.get("/api/v2/portfolio/asset_allocation/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ClientPortfolioAssetAllocationAPIViewV2.as_view()(request)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200
        assert result["success"] is False
        assert (
            result["message"] == "Could not find a Client record linked to this User."
        )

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

        request = api_rf.get(f"/api/v2/portfolio/asset_allocation/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ClientPortfolioAssetAllocationAPIViewV2.as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "client_not_fica_compliant"

    @pytest.mark.django_db
    def test_get_portfolio_asset_allocation(
        self, api_rf, api_user, client_individual_with_account_and_positions
    ):
        client_individual_with_account_and_positions.user = api_user
        client_individual_with_account_and_positions.save()

        request = api_rf.get("/api/v2/portfolio/asset_allocation/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ClientPortfolioAssetAllocationAPIViewV2.as_view()(request)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200

        assert result["success"] is True
        data = result["data"]

        assert len(data["holdings"]) == 2
        assert data["valuation"] == "0.00"
        assert data["total_value"] == "100.00"

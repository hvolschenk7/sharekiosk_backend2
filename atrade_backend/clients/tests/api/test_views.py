import datetime
import json
from decimal import Decimal

import pytest
import uuid
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import SuspiciousOperation
from django.utils import timezone
from rest_framework.test import force_authenticate

from atrade_backend.clients.api.serializers import (
    ClientSerializerV1,
    DocumentSerializerV1,
)
from atrade_backend.core import utils
from atrade_backend.fees.tests.factories import (
    VATFactory,
    STTFactory,
    BrokerCommissionFactory,
    ExchangeFeeFactory,
)
from atrade_backend.market.models import Security
from atrade_backend.market.tests.factories import SecurityFactory
from atrade_backend.registry.models import Holdings
from ...models import (
    Client,
    JURISTIC_PERSON_INDIVIDUAL,
    JURISTIC_PERSON_COMPANY,
    JURISTIC_PERSON_TRUST,
    Individual,
    CashInstruction,
    MarketOrder,
)
from ..factories import (
    IndividualClientFactory,
    CompanyClientFactory,
    TrustClientFactory,
    DocumentFactory,
    DocumentTypeFactory,
    IndividualFactory,
    CashInstructionFactory,
    MarketOrderFactory,
)
from ...api.views import (
    RetrieveClientAPIViewV1,
    RetrieveClientAPIViewV2,
    RetrieveClientNameAPIViewV1,
    RetrieveUpdateUserClientAPIViewV1,
    RetrieveUpdateUserClientAPIViewV2,
    CreateClientAPIViewV1,
    FicaUploadAPIViewV1,
    ClientCashPositionAPIViewV1,
    CreateCashInstructionAPIViewV1,
    RetrieveClientPortfolioAPIViewV1,
    ListClientOrdersAPIViewV1,
    CancelClientOrderAPIViewV1,
    RetrieveClientOrderDetailViewV1,
    RetrieveGoodTillDateChoicesV1,
    CreateMarketOrderAPIViewV1,
)


class TestCancelClientOrderAPIViewV1:
    def test_get_not_allowed(self, api_rf, api_user):
        request = api_rf.get(f"/api/v1/orders/cancel/{uuid.uuid4().hex}/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CancelClientOrderAPIViewV1.as_view()(request)

        assert response.status_code == 405

    def test_post_unauthorized(self, api_rf, api_user):
        uuid_ = uuid.uuid4().hex
        request = api_rf.post(f"/api/v1/orders/cancel/{uuid_}/", data={})
        response = CancelClientOrderAPIViewV1.as_view()(request, id=uuid_)

        assert response.status_code == 401

    def test_post_no_client_account(self, api_rf, api_user):
        uuid_ = uuid.uuid4().hex
        request = api_rf.post(f"/api/v1/orders/cancel/{uuid_}/", data={})
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CancelClientOrderAPIViewV1.as_view()(request, uuid_)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200
        assert result["success"] is False
        assert result["message"] == "Could not find orders for client."

    def test_post_order_does_not_exist(
        self, api_rf, api_user, proto_client_individual_with_holdings
    ):
        proto_client_individual_with_holdings.user = api_user
        proto_client_individual_with_holdings.save()

        uuid_ = uuid.uuid4().hex
        request = api_rf.post(f"/api/v1/orders/cancel/{uuid_}/", data={})

        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CancelClientOrderAPIViewV1.as_view()(request, id=uuid_)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200
        assert result["success"] is False
        assert result["message"] == "No MarketOrder matches the given query."
        assert result["data"][0]["detail"] == uuid_

    def test_post_order_does_not_belong_to_user_raises_exception(
        self, api_rf, api_user, proto_client_individual_with_holdings
    ):
        with pytest.raises(SuspiciousOperation):
            proto_client_individual_with_holdings.user = api_user
            proto_client_individual_with_holdings.save()

            order = MarketOrderFactory.create()
            request = api_rf.post(f"/api/v1/orders/cancel/{order.id}/", data={})

            force_authenticate(request, user=api_user, token=api_user.auth_token)

            CancelClientOrderAPIViewV1.as_view()(request, id=order.id)

    def test_post_cancels_order(
        self, api_rf, api_user, proto_client_individual_with_holdings
    ):
        proto_client_individual_with_holdings.user = api_user
        proto_client_individual_with_holdings.save()

        order = MarketOrderFactory.create(
            client=proto_client_individual_with_holdings,
            status=MarketOrder.STATUS_CHOICES.booked,
        )

        request = api_rf.post(f"/api/v1/orders/cancel/{order.id}/", data={})

        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CancelClientOrderAPIViewV1.as_view()(request, id=order.id)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200

        assert result["success"] is True
        assert result["message"] == "Order has been cancelled!"


class TestClientCashPositionAPIViewV1:
    def test_get_unauthorized(self, api_rf, api_user):
        request = api_rf.get(f"/api/v1/cash_position/")
        response = ClientCashPositionAPIViewV1.as_view()(request)

        assert response.status_code == 401

    def test_get_no_client_assigned_to_user_results_in_failure(self, api_rf, api_user):
        request = api_rf.get(f"/api/cash_position")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ClientCashPositionAPIViewV1.as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "no_clients_assigned_to_user"

    def test_no_registry_holdings_available_returns_zero_balances(
        self, api_rf, api_user
    ):
        client = IndividualClientFactory.create(
            user=api_user, juristic_person_individual__identifier="7703175014085"
        )
        request = api_rf.get(f"/api/cash_position")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ClientCashPositionAPIViewV1.as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is True
        assert result["data"]["balance"] == "0.00"
        assert result["data"]["available_to_trade"] == "0.00"

    def test_get_retrieves_registry_holdings_and_unreconciled_backend_cash(
        self, api_rf, api_user, proto_client_individual_with_holdings
    ):
        proto_client_individual_with_holdings.user = api_user
        proto_client_individual_with_holdings.save()

        CashInstructionFactory.create(  # Add new un-reconciled withdrawal
            client=proto_client_individual_with_holdings,
            instruction_type=CashInstruction.TYPE_CHOICES.withdraw,
            amount=Decimal(10.00),
            status=CashInstruction.STATUS_CHOICES.new,
        )

        CashInstructionFactory.create(  # Add pending un-reconciled deposit
            client=proto_client_individual_with_holdings,
            instruction_type=CashInstruction.TYPE_CHOICES.deposit,
            amount=Decimal(1000.00),
            status=CashInstruction.STATUS_CHOICES.pending,
        )

        request = api_rf.get(f"/api/cash_position/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ClientCashPositionAPIViewV1.as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is True
        assert result["data"]["balance"] == "1090.00"
        assert result["data"]["available_to_trade"] == "40.00"

        assert result["data"]["registry"]["balance"] == "100.00"
        assert result["data"]["registry"]["locked"] == "-50.00"
        assert result["data"]["registry"]["available"] == "50.00"

        assert result["data"]["backend"]["unreconciled_deposits"] == "1000.00"
        assert result["data"]["backend"]["unreconciled_withdrawals"] == "-10.00"
        assert result["data"]["backend"]["unreconciled_balance"] == "990.00"


class TestCreateCashInstructionAPIViewV1:
    def test_post_unauthorized(self, api_rf, api_user):
        request = api_rf.post(
            f"/api/v1/cash_instruction/create/",
            data={},
            content_type="application/json",
        )
        response = CreateCashInstructionAPIViewV1.as_view()(request)

        assert response.status_code == 401

    def test_post_invalid_account_id_results_in_failure(self, api_rf, api_user):
        data = {
            "account_id": "1234567890",
            "instruction_type": CashInstruction.TYPE_CHOICES.deposit,
            "amount": "123.45",
        }

        request = api_rf.post(
            f"/api/v1/cash_instruction/create/",
            data=json.dumps(data),
            content_type="application/json",
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CreateCashInstructionAPIViewV1.as_view()(request)
        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "invalid_account_id"

    def test_post_deposit_creates_instance_and_returns_correct_data_structure(
        self, api_rf, api_user
    ):
        client = CompanyClientFactory.create(user=api_user)

        data = {
            "account_id": client.account_id,
            "instruction_type": CashInstruction.TYPE_CHOICES.deposit,
            "amount": "123.45",
        }

        request = api_rf.post(
            f"/api/v1/cash_instruction/create/",
            data=json.dumps(data),
            content_type="application/json",
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CreateCashInstructionAPIViewV1.as_view()(request)
        assert response.status_code == 200

        assert CashInstruction.objects.filter(client=client).exists()

        result = json.loads(response.content)
        assert result["success"] is True

        assert result["data"]["account_id"] == str(client.account_id)
        assert result["data"]["instruction_type"] == CashInstruction.TYPE_CHOICES[1]
        assert result["data"]["amount"] == "123.45"

    def test_post_withdrawal_fails_if_amount_exceeds_cash_available(
        self, api_rf, api_user, proto_client_individual_with_holdings
    ):
        proto_client_individual_with_holdings.user = api_user
        proto_client_individual_with_holdings.save()

        data = {
            "account_id": proto_client_individual_with_holdings.account_id,
            "instruction_type": CashInstruction.TYPE_CHOICES.withdraw,
            "amount": "123.45",
        }

        request = api_rf.post(
            f"/api/v1/cash_instruction/create/",
            data=json.dumps(data),
            content_type="application/json",
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CreateCashInstructionAPIViewV1.as_view()(request)
        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False

        assert result["data"][0]["code"] == "insufficient_funds"


class TestCreateMarketOrderAPIViewV1:

    def test_post_unauthorized(self, api_rf, api_user):
        request = api_rf.post(
            f"/api/v1/market_order/", data={}, content_type="application/json"
        )
        response = CreateMarketOrderAPIViewV1.as_view()(request)

        assert response.status_code == 401

    def test_post_creates_instance_and_returns_correct_data_structure(
        self, api_rf, api_user, fee_fixtures, proto_client_individual_with_holdings
    ):
        security = SecurityFactory.create()
        data = {
            "account_id": proto_client_individual_with_holdings.account_id,
            "security": security.id,
            "price": "1.00",
            "quantity": "1",
            "side": MarketOrder.SIDE_CHOICES.buy,
        }

        request = api_rf.post(
            f"/api/v1/market_order/create/",
            data=json.dumps(data),
            content_type="application/json",
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CreateMarketOrderAPIViewV1.as_view()(request)
        assert response.status_code == 200

        assert MarketOrder.objects.filter(
            client_id=proto_client_individual_with_holdings.id
        ).exists()

        result = json.loads(response.content)
        assert result["success"] is True

        assert result["data"]["account_id"] == str(
            proto_client_individual_with_holdings.account_id
        )
        assert result["data"]["side"] == MarketOrder.SIDE_CHOICES.buy
        assert result["data"]["price"] == "1.00"
        assert result["data"]["quantity"] == "1.00"

    def test_post_buy_fails_if_value_exceeds_cash_available(
        self, api_rf, api_user, fee_fixtures, proto_client_individual_with_holdings
    ):
        security = SecurityFactory.create()
        data = {
            "account_id": proto_client_individual_with_holdings.account_id,
            "security": security.id,
            "price": utils.render_value(
                proto_client_individual_with_holdings.available_to_trade + Decimal(1.00)
            ),
            "quantity": "100",
            "side": MarketOrder.SIDE_CHOICES.buy,
        }

        request = api_rf.post(
            f"/api/v1/market_order/create/",
            data=json.dumps(data),
            content_type="application/json",
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CreateMarketOrderAPIViewV1.as_view()(request)
        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "insufficient_cash"

    def test_post_sell_fails_if_quantity_exceeds_holdings_available(
        self, api_rf, api_user, proto_client_individual_with_holdings
    ):
        security = Security.objects.get(id=proto_client_individual_with_holdings.holdings[0].security_id)
        data = {
            "account_id": proto_client_individual_with_holdings.account_id,
            "security": security.id,
            "price": "3.75",
            "quantity": utils.render_value(
                proto_client_individual_with_holdings.holdings[0].available_security
                + Decimal(1.00)
            ),
            "side": MarketOrder.SIDE_CHOICES.sell,
        }

        request = api_rf.post(
            f"/api/v1/market_order/create/",
            data=json.dumps(data),
            content_type="application/json",
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CreateMarketOrderAPIViewV1.as_view()(request)
        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "insufficient_holdings"

    def test_post_sell_fails_if_security_not_held(
        self, api_rf, api_user, proto_client_individual_with_holdings
    ):
        security = SecurityFactory.create()
        data = {
            "account_id": proto_client_individual_with_holdings.account_id,
            "security": security.id,
            "price": "3.75",
            "quantity": utils.render_value(
                proto_client_individual_with_holdings.holdings[0].available_security
                + Decimal(1.00)
            ),
            "side": MarketOrder.SIDE_CHOICES.sell,
        }

        request = api_rf.post(
            f"/api/v1/market_order/create/",
            data=json.dumps(data),
            content_type="application/json",
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = CreateMarketOrderAPIViewV1.as_view()(request)
        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "no_holdings"


@pytest.fixture(
    params=[("v1", RetrieveClientAPIViewV1), ("v2", RetrieveClientAPIViewV2)]
)
def retrieve_client_view_class(request):
    return request.param


class TestsCreateClientAPIViewV1:
    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_post_creates_instance_and_returns_correct_data_structure(
        self, api_rf, api_user, client_factories
    ):
        factory_params = {}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params["juristic_person_individual__identifier"] = "7703175014085"

        client = client_factories.build(**factory_params)
        serializer = ClientSerializerV1(client)

        request = api_rf.post(
            f"/api/v1/client/create/",
            data=json.dumps(serializer.flat_data),
            content_type="application/json",
        )

        response = CreateClientAPIViewV1.as_view()(request)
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
        result_data.pop("uuid")

        flat_data = serializer.flat_data
        flat_data.pop("uuid")

        assert result_data == flat_data


class TestFicaUploadAPIViewV1:
    def test_post_creates_document_and_saves_file(self, api_rf, fica_document_data):
        document_type = DocumentTypeFactory()
        document_type.juristic_person_type.add(
            ContentType.objects.get_for_model(Individual)
        )

        document = DocumentFactory.build(
            type=document_type, juristic_person_individual=IndividualFactory.create()
        )
        serializer = DocumentSerializerV1(document)

        data = serializer.data
        data = {**data, **fica_document_data}

        request = api_rf.post(
            f"/api/v1/fica/upload/",
            data=json.dumps(data),
            content_type="application/json",
        )

        response = FicaUploadAPIViewV1.as_view()(request)
        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is True


class TestRetrieveClientAPIViews:
    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_get_unauthorized(
        self, api_rf, api_user, client_factories, retrieve_client_view_class
    ):
        factory_params = {}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client = client_factories.create(**factory_params)

        request = api_rf.get(f"/api/{retrieve_client_view_class[0]}/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = retrieve_client_view_class[1].as_view()(request, uuid=client.uuid)

        assert response.status_code == 403

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_get_authorized_view(
        self, api_rf, api_user, client_factories, retrieve_client_view_class
    ):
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

        request = api_rf.get(f"/api/{retrieve_client_view_class[0]}/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = retrieve_client_view_class[1].as_view()(request, uuid=client.uuid)

        assert response.status_code == 200

    def test_get_404(self, api_rf, api_user, retrieve_client_view_class):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        request = api_rf.get(f"/api/{retrieve_client_view_class[0]}/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = retrieve_client_view_class[1].as_view()(request, uuid="1234")

        assert response.status_code == 404

    def test_get(self, api_rf, api_user, retrieve_client_view_class):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        client = IndividualClientFactory.create()
        client_field = client.juristic_person_field_name

        request = api_rf.get(f"/api/{retrieve_client_view_class[0]}/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = retrieve_client_view_class[1].as_view()(request, uuid=client.uuid)

        if retrieve_client_view_class[0] == "v1":
            assert response.data["identifier"] == client.juristic_person.identifier
        else:
            assert (
                response.data[client_field]["identifier"]
                == client.juristic_person.identifier
            )


class TestListClientOrdersAPIViewV1:
    def test_get_not_allowed(self, api_rf, api_user):
        request = api_rf.get("/api/v1/orders/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ListClientOrdersAPIViewV1.as_view()(request)

        assert response.status_code == 405

    def test_post_unauthorized(self, api_rf, api_user):
        request = api_rf.post(
            "/api/v1/orders/", data={}, content_type="application/json"
        )
        response = ListClientOrdersAPIViewV1.as_view()(request)

        assert response.status_code == 401

    def test_post_authorized_view(self, api_rf, api_user):
        request = api_rf.post(
            "/api/v1/orders/", data={}, content_type="application/json"
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ListClientOrdersAPIViewV1.as_view()(request)

        assert response.status_code == 200

    def test_post_no_client_account(self, api_rf, api_user):
        request = api_rf.post(
            "/api/v1/orders/", data={}, content_type="application/json"
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ListClientOrdersAPIViewV1.as_view()(request)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200
        assert result["success"] is False
        assert result["message"] == "Could not find orders for client."

    def test_post_no_orders(
        self, api_rf, api_user, fee_fixtures, proto_client_individual_with_holdings
    ):
        proto_client_individual_with_holdings.user = api_user
        proto_client_individual_with_holdings.save()

        request = api_rf.post(
            "/api/v1/orders/", data={}, content_type="application/json"
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ListClientOrdersAPIViewV1.as_view()(request)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200
        assert result["success"] is True
        assert result["message"] == "Successfully retrieved orders for client."
        assert len(result["data"]) == 0

    def test_post_orders_all(
        self, api_rf, api_user, fee_fixtures, proto_client_individual_with_holdings
    ):
        proto_client_individual_with_holdings.user = api_user
        proto_client_individual_with_holdings.save()

        MarketOrderFactory.create_batch(3, client=proto_client_individual_with_holdings)

        request = api_rf.post(
            "/api/v1/orders/", data={}, content_type="application/json"
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ListClientOrdersAPIViewV1.as_view()(request)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200

        assert result["success"] is True
        data = result["data"]

        assert len(data) == 3

    def test_post_orders_filter(
        self, api_rf, api_user, fee_fixtures, proto_client_individual_with_holdings
    ):
        proto_client_individual_with_holdings.user = api_user
        proto_client_individual_with_holdings.save()

        now = timezone.now()
        transact_time = now + datetime.timedelta(seconds=1)

        start_date = now.strftime("%Y-%m-%dT%H:%M:%S.%f%z")

        MarketOrderFactory.create_batch(
            2,
            status=MarketOrder.STATUS_CHOICES.booked,
            client=proto_client_individual_with_holdings,
        )

        MarketOrderFactory.create(
            status=MarketOrder.STATUS_CHOICES.new,
            client=proto_client_individual_with_holdings,
            transact_time=transact_time,
        )

        request = api_rf.post(
            "/api/v1/orders/",
            data=json.dumps(
                {"status": MarketOrder.STATUS_CHOICES.new, "start_date": start_date}
            ),
            content_type="application/json",
        )
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = ListClientOrdersAPIViewV1.as_view()(request)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200

        assert result["success"] is True
        data = result["data"]

        assert len(data) == 1


@pytest.fixture(
    params=[
        ("v1", RetrieveUpdateUserClientAPIViewV1),
        ("v2", RetrieveUpdateUserClientAPIViewV2),
    ]
)
def retrieve_update_user_client_view_class(request):
    return request.param


class TestRetrieveUpdateUserClientAPIViews:
    def test_get_unauthorized_view(
        self, api_rf, retrieve_update_user_client_view_class
    ):
        request = api_rf.get(f"/api/{retrieve_update_user_client_view_class[0]}/user/")
        response = retrieve_update_user_client_view_class[1].as_view()(request)

        assert response.status_code == 401

    def test_put_unauthorized_view_fails_if_user_does_not_exist(
        self, api_rf, retrieve_update_user_client_view_class
    ):
        request = api_rf.put(
            f"/api/{retrieve_update_user_client_view_class[0]}/user/", data={}
        )
        response = retrieve_update_user_client_view_class[1].as_view()(request)

        assert response.status_code == 401

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_get_authorized_view(
        self, api_rf, api_user, client_factories, retrieve_update_user_client_view_class
    ):
        factory_params = {"user": api_user}
        if isinstance(client_factories, IndividualClientFactory):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client_factories.create(**factory_params)

        request = api_rf.get(f"/api/{retrieve_update_user_client_view_class[0]}/user/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = retrieve_update_user_client_view_class[1].as_view()(request)

        assert response.status_code == 200

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_put_authorized_view_create_creates_instance_and_returns_correct_data_structure(
        self, api_rf, api_user, retrieve_update_user_client_view_class, client_factories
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

        serializer = retrieve_update_user_client_view_class[1].serializer_class(client)
        request = api_rf.put(
            f"/api/{retrieve_update_user_client_view_class[0]}/user/",
            data=json.dumps(serializer.data),
            content_type="application/json",
        )

        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = retrieve_update_user_client_view_class[1].as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is True
        if retrieve_update_user_client_view_class[0] == "v1":
            identifier = result["data"]["identifier"]

        if client.is_individual:
            assert Client.objects.filter(
                juristic_person_individual__identifier=client.juristic_person.identifier
            ).exists()
            if retrieve_update_user_client_view_class[0] == "v2":
                identifier = result["data"][JURISTIC_PERSON_INDIVIDUAL]["identifier"]

        elif client.is_company:
            assert Client.objects.filter(
                juristic_person_company__registration_number=client.juristic_person.identifier
            ).exists()
            if retrieve_update_user_client_view_class[0] == "v2":
                identifier = result["data"][JURISTIC_PERSON_COMPANY][
                    "registration_number"
                ]

        elif client.is_trust:
            assert Client.objects.filter(
                juristic_person_trust__trust_number=client.juristic_person.identifier
            ).exists()
            if retrieve_update_user_client_view_class[0] == "v2":
                identifier = result["data"][JURISTIC_PERSON_TRUST]["trust_number"]

        assert identifier == client.juristic_person.identifier

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_put_authorized_view_update_updates_instance_and_returns_correct_data_structure(
        self, api_rf, api_user, retrieve_update_user_client_view_class, client_factories
    ):
        factory_params = {"user": api_user}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client = client_factories.create(**factory_params)
        assert client.juristic_person.contact.first_name != "SomeUnusualFirstName"
        assert client.juristic_person.contact.last_name != "SomeUnusualLastName"

        client_field = client.juristic_person_field_name

        serializer = retrieve_update_user_client_view_class[1].serializer_class(client)

        updated_data = serializer.data

        if retrieve_update_user_client_view_class[0] == "v1":
            first_name_label = "firstName"
            last_name_label = "lastName"
        else:
            first_name_label = "first_name"
            last_name_label = "last_name"

        updated_data[client_field]["contact"][first_name_label] = "SomeUnusualFirstName"
        updated_data[client_field]["contact"][last_name_label] = "SomeUnusualLastName"

        request = api_rf.put(
            f"/api/{retrieve_update_user_client_view_class[0]}/user/",
            data=json.dumps(updated_data),
            content_type="application/json",
        )

        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = retrieve_update_user_client_view_class[1].as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is True
        if retrieve_update_user_client_view_class[0] == "v1":
            identifier = result["data"]["identifier"]

        if client.is_individual:
            db_client = Client.objects.get(
                juristic_person_individual__identifier=client.juristic_person.identifier
            )
            if retrieve_update_user_client_view_class[0] == "v2":
                identifier = result["data"][JURISTIC_PERSON_INDIVIDUAL]["identifier"]

        elif client.is_company:
            db_client = Client.objects.get(
                juristic_person_company__registration_number=client.juristic_person.identifier
            )
            if retrieve_update_user_client_view_class[0] == "v2":
                identifier = result["data"][JURISTIC_PERSON_COMPANY][
                    "registration_number"
                ]

        elif client.is_trust:
            db_client = Client.objects.get(
                juristic_person_trust__trust_number=client.juristic_person.identifier
            )
            if retrieve_update_user_client_view_class[0] == "v2":
                identifier = result["data"][JURISTIC_PERSON_TRUST]["trust_number"]

        assert identifier == client.juristic_person.identifier
        assert db_client.juristic_person.contact.first_name == "SomeUnusualFirstName"
        assert db_client.juristic_person.contact.last_name == "SomeUnusualLastName"

    def test_get_no_linked_client(
        self, api_rf, api_user, retrieve_update_user_client_view_class
    ):
        request = api_rf.get(f"/api/{retrieve_update_user_client_view_class[0]}/user/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = retrieve_update_user_client_view_class[1].as_view()(request)

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "no_linked_client"

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_get(
        self, api_rf, api_user, client_factories, retrieve_update_user_client_view_class
    ):
        factory_params = {"user": api_user}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params["juristic_person_individual__identifier"] = "7703175014085"

        client = client_factories.create(**factory_params)
        client_field = client.juristic_person_field_name

        request = api_rf.get(f"/api/{retrieve_update_user_client_view_class[0]}/user/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = retrieve_update_user_client_view_class[1].as_view()(request)

        result = json.loads(response.content)
        assert result["success"] is True

        if retrieve_update_user_client_view_class[0] == "v1":
            assert result["data"]["identifier"] == client.juristic_person.identifier
        else:
            assert (
                result["data"][client_field]["identifier"]
                == client.juristic_person.identifier
            )


class TestRetrieveGoodTillDateChoicesV1:
    def test_get_unauthorized(self, api_rf, api_user):
        request = api_rf.get("/api/v1/orders/good_till_date_choices/")
        response = RetrieveGoodTillDateChoicesV1.as_view()(request)

        assert response.status_code == 401

    def test_get_authorized_view(self, api_rf, api_user):
        request = api_rf.get("/api/v1/good_till_date_choices/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveGoodTillDateChoicesV1.as_view()(request)
        assert response.status_code == 200

    def test_get(self, api_rf, api_user):
        request = api_rf.get("/api/v1/good_till_date_choices/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveGoodTillDateChoicesV1.as_view()(request)
        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is True
        assert len(result["data"]) == len(MarketOrder.GOOD_TILL_DATE_CHOICES)


class TestRetrieveClientNameAPIViewV1:
    def test_get_unauthorized(self, api_rf, api_user):
        request = api_rf.get("/api/v1/client_name/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientNameAPIViewV1.as_view()(
            request, account_id=IndividualClientFactory.create().account_id
        )

        assert response.status_code == 403

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_get_authorized_view(self, api_rf, api_user, client_factories):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        factory_params = {}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params["juristic_person_individual__identifier"] = "7703175014085"

        client = client_factories.create(**factory_params)

        request = api_rf.get("/api/v1/client_name/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientNameAPIViewV1.as_view()(
            request, account_id=client.account_id
        )

        assert response.status_code == 200

    def test_get_404(self, api_rf, api_user):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        request = api_rf.get("/api/v1/client_name/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientNameAPIViewV1.as_view()(request, uuid="1234")

        assert response.status_code == 404

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_get(self, api_rf, api_user, client_factories):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        factory_params = {}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params["juristic_person_individual__identifier"] = "7703175014085"

        client = client_factories.create(**factory_params)

        request = api_rf.get("/api/v1/client_name/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientNameAPIViewV1.as_view()(request, uuid=client.uuid)

        result = json.loads(response.content.decode("utf-8"))

        assert result["data"]["uuid"] == str(client.uuid)


class TestRetrieveClientOrderDetailViewV1:
    def test_get_unauthorized(self, api_rf, api_user):
        uuid_ = uuid.uuid4().hex
        request = api_rf.get(f"/api/v1/orders/detail/{uuid_}/")
        response = RetrieveClientOrderDetailViewV1.as_view()(request, id=uuid_)

        assert response.status_code == 401

    def test_get_order_does_not_exist(self, api_rf, api_user):
        uuid_ = uuid.uuid4().hex
        request = api_rf.get(f"/api/v1/orders/detail/{uuid_}/")

        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientOrderDetailViewV1.as_view()(request, id=uuid_)
        assert response.status_code == 200

        result = json.loads(response.content.decode("utf-8"))
        assert result["success"] is False
        assert result["message"] == "No MarketOrder matches the given query."

    def test_get_retrieves_order_details(
        self, api_rf, api_user, proto_client_individual_with_holdings
    ):
        proto_client_individual_with_holdings.user = api_user
        proto_client_individual_with_holdings.save()

        security = None
        for holdings in proto_client_individual_with_holdings.holdings:
            if holdings.symbol != Holdings.CASH_SYMBOL:
                security = Security.objects.get(id=holdings.security_id)
                break

        VATFactory.create(start=None, end=None, rate=15.00)
        STTFactory.create(start=None, end=None, rate=0.25)

        BrokerCommissionFactory.create(rate=0.60, lower_limit=None, upper_limit=None)

        ExchangeFeeFactory.create(rate=0.42, lower_limit=None, upper_limit=None)

        order = MarketOrderFactory.create(
            client=proto_client_individual_with_holdings, security=security
        )

        request = api_rf.get(f"/api/v1/orders/detail/{order.id}/")

        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientOrderDetailViewV1.as_view()(request, id=order.id)
        assert response.status_code == 200

        result = json.loads(response.content.decode("utf-8"))
        assert result["success"] is True


class TestRetrieveClientPortfolioAPIViewV1:
    def test_get_unauthorized(self, api_rf, api_user):
        request = api_rf.get("/api/v1/portfolio/")
        response = RetrieveClientPortfolioAPIViewV1.as_view()(request)

        assert response.status_code == 401

    def test_get_authorized_view(self, api_rf, api_user):
        request = api_rf.get("/api/v1/portfolio/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientPortfolioAPIViewV1.as_view()(request)

        assert response.status_code == 200

    def test_get_no_client_account(self, api_rf, api_user):
        request = api_rf.get("/api/v1/portfolio/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientPortfolioAPIViewV1.as_view()(request)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200
        assert result["success"] is False
        assert result["message"] == "Could not determine portfolio holdings for client."

    @pytest.mark.skip("Weird client object creation inconsistency causes test to flake")
    def test_get_no_portfolio_holdings(self, api_rf, api_user):
        client = CompanyClientFactory.create(user=api_user)

        request = api_rf.get("/api/v1/portfolio/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientPortfolioAPIViewV1.as_view()(request)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200
        assert result["success"] is True
        data = result["data"]

        assert len(data["holdings"]) == 0
        assert data["base_cost"] == "0.00"
        assert data["valuation"] == "0.00"
        assert data["cash"] == "0.00"
        assert data["total_value"] == "0.00"

    def test_get_portfolio_holdings(
        self, api_rf, api_user, proto_client_individual_with_holdings
    ):
        proto_client_individual_with_holdings.user = api_user
        proto_client_individual_with_holdings.save()

        request = api_rf.get("/api/v1/portfolio/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientPortfolioAPIViewV1.as_view()(request)

        result = json.loads(response.content.decode("utf-8"))

        assert response.status_code == 200

        assert result["success"] is True
        data = result["data"]

        assert len(data["holdings"]) == 1
        assert data["base_cost"] == "0.00"
        assert data["valuation"] == "0.00"
        assert data["cash"] == "100.00"
        assert data["total_value"] == "100.00"

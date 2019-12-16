import abc
import decimal
from collections import defaultdict
from decimal import Decimal
import datetime

from django.utils import timezone
from weasyprint import HTML

from allauth.account.adapter import get_adapter
from django.db import connection
from django.db.models import QuerySet
from django.http import Http404, HttpResponse
from django.template.loader import render_to_string
from django.utils.translation import ugettext_lazy as _
from django.core.exceptions import (
    ValidationError as DjangoValidationError,
    SuspiciousOperation,
)
from django.views.generic.base import ContextMixin

from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import ValidationError
from rest_framework.generics import (
    RetrieveAPIView,
    get_object_or_404,
    GenericAPIView,
    RetrieveUpdateAPIView,
    ListAPIView,
)
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView


from sharekiosk_backend.core import utils
from sharekiosk_backend.core.api import serializers
from sharekiosk_backend.core.api.permissions import ModelPermissionsWithView
from sharekiosk_backend.core.views import JsonResultResponse
from sharekiosk_backend.market.models import MarketData, MarketDataEntry, Security
from sharekiosk_backend.market.models_import_conflicts import ExecutionReport, Fee
from sharekiosk_backend.registry.models import Holdings, Transaction

from .permissions import ClientViewPermission
from .serializers import (
    ClientSerializerV2,
    ClientSerializerV1,
    DocumentSerializerV1,
    CashInstructionSerializerV1,
    MarketOrderListInputSerializerV1,
    MarketOrderSerializerV1,
    MarketOrderListSerializerV1,
)
from ..models import Client, CashInstruction, MarketOrder


class CancelClientOrderAPIViewV1(GenericAPIView):
    """
    Version 1 of the API for cancelling one of the logged-in clients' orders.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    client = None

    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        # TODO: Cater for situation where user has more than one clients assigned.
        self.client = self.request.user.clients.first()

        if self.client is None:
            # No client assigned to this user
            return JsonResultResponse(
                False,
                _("Could not find orders for client."),
                [
                    {
                        "code": "no_clients_assigned_to_user",
                        "detail": self.request.user.username,
                    }
                ],
            )

        id_ = kwargs["id"]

        try:
            if (
                MarketOrder.objects.values_list("client_id", flat=True).get(id=id_)
                != self.client.id
            ):
                raise SuspiciousOperation(
                    f"Order with UUID {id_} does not belong to client {self.client}. Cannot cancel order! "
                )

            message = MarketOrder.cancel(id_)

            return JsonResultResponse(True, message, [])

        except MarketOrder.DoesNotExist:
            return JsonResultResponse(
                False,
                _("No MarketOrder matches the given query."),
                [{"code": "order_does_not_exist", "detail": id_}],
            )


client_orders_cancel_view_v1 = CancelClientOrderAPIViewV1.as_view()


class CreateCashInstructionAPIViewV1(GenericAPIView):
    """
    Version 1 of the API for submitting a new cash instruction.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    model = CashInstruction
    serializer_class = CashInstructionSerializerV1

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.serializer = None

    def create(self, request, *args, **kwargs):

        self.serializer = self.get_serializer(data=request.data)
        self.serializer.is_valid(raise_exception=True)

        self.perform_create(self.serializer)

    def perform_create(self, serializer):
        serializer.save()

    def post(self, request, *args, **kwargs):
        try:
            self.create(request, *args, **kwargs)

            return JsonResultResponse(
                True,
                _("New cash instruction submitted successfully!"),
                self.serializer.data,
            )
        except ValidationError as e:  # Validation error on serializer.
            return JsonResultResponse(
                False,
                _("Could not create cash instruction."),
                serializers.get_error_details(e.detail),
            )
        except DjangoValidationError as e:  # Validation error on Django model.
            # This Django ValidationError seems overly complex, but we need it to get field-level details
            # TODO: extract this into a generic ValidationError parser for API views?
            errors = []
            for error_list in e.error_dict.values():
                for error in error_list:
                    errors += [
                        {
                            "code": field_error.code,
                            "detail": " ".join(field_error.messages),
                        }
                        for field_error in error.error_list
                    ]

            return JsonResultResponse(
                False, _("Could not create cash instruction."), errors
            )
        except Client.DoesNotExist:  # Client does not exist
            return JsonResultResponse(
                False,
                _("No client could be found for the specified account_id."),
                [{"code": "invalid_account_id", "detail": request.data["account_id"]}],
            )


cash_instruction_create_view_v1 = CreateCashInstructionAPIViewV1.as_view()


class CashAvailableToTradeAPIViewV1(APIView):
    """
    Version 1 of the API for retrieving the cash that this client has available to trade.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, *args, **kwargs):
        # TODO: Cater for situation where user has more than one clients assigned.
        client = self.request.user.clients.first()

        if client is None:
            # No client assigned to this user
            return JsonResultResponse(
                False,
                _("Could not determine holdings detail for client."),
                [
                    {
                        "code": "no_clients_assigned_to_user",
                        "detail": self.request.user.username,
                    }
                ],
            )

        return JsonResultResponse(
            True,
            _("Successfully calculated the cash available to trade"),
            utils.round_decimal(client.cash_available_to_trade),
        )


client_cash_available_to_trade_view_v1 = CashAvailableToTradeAPIViewV1.as_view()


class CreateClientAPIViewV1(GenericAPIView):
    """
    Version 1 of the API for creating clients replicates the data structure produced by the legacy Zanibal system.
    """

    permission_classes = (AllowAny,)
    renderer_classes = (JSONRenderer,)

    model = Client
    serializer_class = ClientSerializerV1

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.serializer = None

    def create(self, request, *args, **kwargs):

        self.serializer = self.get_serializer(data=request.data)
        self.serializer.is_valid(raise_exception=True)

        return self.perform_create(self.serializer)

    def perform_create(self, serializer):
        return serializer.save()

    def post(self, request, *args, **kwargs):
        try:
            client = self.create(request, *args, **kwargs)
            # TODO: Add password validator API
            # We assume that there will be no password validation errors at this point, having performed the
            # necessary checks on the front-end. It might be better to provide an API for checking passwords
            # beforehand explicitly.
            get_adapter(request).set_password(
                client.user, request.data["portalPassword"]
            )

            return JsonResultResponse(
                True,
                _("New client account registered successfully!"),
                [self.serializer.flat_data],
            )
        except ValidationError as e:
            return JsonResultResponse(
                False,
                _("Could not register new client account."),
                serializers.get_error_details(e.detail),
            )


client_create_view_v1 = CreateClientAPIViewV1.as_view()


class CreateMarketOrderAPIViewV1(GenericAPIView):
    """
    Version 1 of the API for submitting a new market order.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    model = MarketOrder
    serializer_class = MarketOrderSerializerV1

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.serializer = None

    def create(self, request, *args, **kwargs):

        self.serializer = self.get_serializer(data=request.data)
        self.serializer.is_valid(raise_exception=True)

        self.perform_create(self.serializer)

    def perform_create(self, serializer):
        serializer.save()

    def post(self, request, *args, **kwargs):
        try:
            self.create(request, *args, **kwargs)

            return JsonResultResponse(
                True,
                _("New market order submitted successfully!"),
                self.serializer.data,
            )
        except ValidationError as e:  # Validation error on serializer.
            return JsonResultResponse(
                False,
                _("Could not submit market order."),
                serializers.get_error_details(e.detail),
            )
        except DjangoValidationError as e:  # Validation error on Django model.
            # This Django ValidationError seems overly complex, but we need it to get field-level details
            # TODO: extract this into a generic ValidationError parser for API views?
            errors = []
            for error_list in e.error_dict.values():
                for error in error_list:
                    errors += [
                        {
                            "code": field_error.code,
                            "detail": " ".join(field_error.messages),
                        }
                        for field_error in error.error_list
                    ]

            return JsonResultResponse(
                False, _("Could not submit market order."), errors
            )
        except Client.DoesNotExist:  # Client does not exist
            return JsonResultResponse(
                False,
                _("No client could be found for the specified account_id."),
                [{"code": "invalid_account_id", "detail": request.data["account_id"]}],
            )


market_order_create_view_v1 = CreateMarketOrderAPIViewV1.as_view()


class AvailableToSellAPIViewV1(APIView):
    """
    Version 1 of the API for retrieving the quantity of shares that this client has available to sell.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, security_id, *args, **kwargs):
        # TODO: Cater for situation where user has more than one clients assigned.
        client = self.request.user.clients.first()

        if client is None:
            # No client assigned to this user
            return JsonResultResponse(
                False,
                _("Could not determine share holdings for client."),
                [
                    {
                        "code": "no_clients_assigned_to_user",
                        "detail": self.request.user.username,
                    }
                ],
            )

        try:
            symbol = Security.objects.values_list("symbol", flat=True).get(
                id=security_id
            )
            holdings = client.holdings.get(symbol=symbol)

            return JsonResultResponse(
                True,
                _("Successfully determined quantity of shares available for sale"),
                utils.round_decimal(holdings.broker_available),
            )

        except Security.DoesNotExist:
            return JsonResultResponse(
                False,
                _("No Security matches the given query."),
                [{"code": "unknown_security_id", "detail": self.request.user.username}],
            )
        except Holdings.DoesNotExist:
            return JsonResultResponse(
                True,
                _("No securities available to sell."),
                utils.round_decimal(Decimal(0.00)),
            )


market_available_to_sell_view_v1 = AvailableToSellAPIViewV1.as_view()


class FicaUploadAPIViewV1(GenericAPIView):
    """
    Upload a juristic person's FICA documents.

    The legacy V1 of the API assumes that file content will be base64 encoded.
    """

    permission_classes = (AllowAny,)

    serializer_class = DocumentSerializerV1

    def create(self, request, *args, **kwargs):

        self.serializer = self.get_serializer(data=request.data)
        self.serializer.is_valid(raise_exception=True)

        self.perform_create(self.serializer)

    def perform_create(self, serializer):
        serializer.save()

    def post(self, request, *args, **kwargs):
        try:
            self.create(request, *args, **kwargs)

            return JsonResultResponse(
                True,
                _("New client account registered successfully!"),
                [self.serializer.data],
            )
        except ValidationError as e:
            return JsonResultResponse(
                False,
                _("Could not register new client account."),
                serializers.get_error_details(e.detail),
            )


fica_upload_doc_view_v1 = FicaUploadAPIViewV1.as_view()


class RetrieveClientAPIViewV1(RetrieveAPIView):
    """
    Version 1 of the API for retrieving clients replicates the data structure produced by the legacy Zanibal system.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (ModelPermissionsWithView,)
    renderer_classes = (JSONRenderer,)

    model = Client
    serializer_class = ClientSerializerV1

    lookup_field = lookup_url_kwarg = "uuid"
    queryset = model.objects.all()

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)

        return Response(serializer.flat_data)


client_view_v1 = RetrieveClientAPIViewV1.as_view()


class RetrieveClientAPIViewV2(RetrieveAPIView):
    """
    Version 2 of the API for retrieving clients reproduces the data structure directly from the database.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (ModelPermissionsWithView,)
    renderer_classes = (JSONRenderer,)

    model = Client
    serializer_class = ClientSerializerV2

    lookup_field = lookup_url_kwarg = "uuid"
    queryset = Client.objects.all()


client_view_v2 = RetrieveClientAPIViewV2.as_view()


class UserClientAPIView(abc.ABC, GenericAPIView):
    """
    Abstract base class for all client APIs related to operations for the currently logged in user.
    """

    authentication_classes = (TokenAuthentication,)

    # Implementation ensures that only the authenticated user's own client instance can be retrieved.
    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    model = Client

    lookup_field = "user__id"
    lookup_url_kwarg = None

    queryset = model.objects.all()

    token = None

    def get_object(self):
        queryset = self.filter_queryset(self.get_queryset())

        filter_kwargs = {self.lookup_field: self.request.user.id}
        try:
            obj = queryset.get(**filter_kwargs)
        except self.model.DoesNotExist:
            return None

        # May raise a permission denied
        self.check_object_permissions(self.request, obj)

        return obj


class RetrieveUpdateUserClientAPIViewBase(RetrieveUpdateAPIView, UserClientAPIView):
    """
    Retrieves the client for an associated user based on the user's AuthenticationToken.
    """

    serializer_class = None
    serializer_data_accessor = (
        "data"
    )  # Attribute to use for serializing instances: usually 'data' or 'flat_data'.

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance is None:
            return JsonResultResponse(
                False,
                _("No client record found for user"),
                [{"code": "no_linked_client", "detail": self.request.user.username}],
            )

        serializer = self.get_serializer(instance)

        return JsonResultResponse(
            True, _("Found client"), getattr(serializer, self.serializer_data_accessor)
        )

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)

        instance = self.get_object()

        serializer = self.get_serializer(instance, data=request.data, partial=partial)

        if serializer.is_valid():

            try:
                self.perform_update(serializer)
            except ValidationError as e:
                return JsonResultResponse(
                    False,
                    _(
                        "A form validation error occurred while trying to save the client record."
                    ),
                    serializers.get_error_details(e.detail),
                )

            if getattr(instance, "_prefetched_objects_cache", None):
                # If 'prefetch_related' has been applied to a queryset, we need to
                # forcibly invalidate the prefetch cache on the instance.
                instance._prefetched_objects_cache = {}

            return JsonResultResponse(
                True,
                _("Client record saved!"),
                getattr(serializer, self.serializer_data_accessor),
            )
        else:
            return JsonResultResponse(
                False,
                _(
                    "A serializer validation error occurred while trying to save the client record."
                ),
                serializers.get_error_details(serializer.errors),
            )


class RetrieveUpdateUserClientAPIViewV1(RetrieveUpdateUserClientAPIViewBase):

    serializer_class = ClientSerializerV1
    serializer_data_accessor = (
        "flat_data"
    )  # noqa E501: V1 of serializer outputs flattened JSON for Zanibal backwards compatibility.


user_client_view_v1 = RetrieveUpdateUserClientAPIViewV1.as_view()


class RetrieveUpdateUserClientAPIViewV2(RetrieveUpdateUserClientAPIViewBase):

    serializer_class = ClientSerializerV2


user_client_view_v2 = RetrieveUpdateUserClientAPIViewV2.as_view()


class RetrieveClientNameAPIViewV1(APIView):
    """
    API for retrieving basic client information: UUID, name, and account ID.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (ClientViewPermission,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, uuid, *args, **kwargs):
        client = get_object_or_404(Client, uuid=uuid)
        return JsonResultResponse(
            True,
            f"Successfully retrieved client with uuid '{uuid}'.",
            {"uuid": client.uuid, "account_id": client.account_id, "name": str(client)},
        )


client_name_view_v1 = RetrieveClientNameAPIViewV1.as_view()


class RetrieveClientOrderDetailViewV1(RetrieveAPIView):
    """
    Version 1 of the API for retrieving client order details.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    model = MarketOrder
    serializer_class = MarketOrderSerializerV1

    client = None

    lookup_field = lookup_url_kwarg = "id"
    queryset = model.objects.all()

    def get(self, request, *args, **kwargs):
        # TODO: Cater for situation where user has more than one clients assigned.
        self.client = self.request.user.clients.first()

        if self.client is None:
            # No client assigned to this user
            return JsonResultResponse(
                False,
                _("Could not determine portfolio holdings for client."),
                [
                    {
                        "code": "no_clients_assigned_to_user",
                        "detail": self.request.user.username,
                    }
                ],
            )

        return super().get(request, *args, **kwargs)

    def retrieve(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
        except Http404:
            return JsonResultResponse(
                False,
                _("No MarketOrder matches the given query."),
                [{"code": "order_does_not_exist", "detail": kwargs[self.lookup_field]}],
            )

        if instance.client_id != self.client.id:
            raise SuspiciousOperation(
                f"Order with UUID {instance.id} does not belong to client {self.client}. Cannot cancel order! "
            )

        serializer = self.get_serializer(instance)

        return JsonResultResponse(
            True, "Successfully retrieved order details.", serializer.data
        )


client_order_detail_view_v1 = RetrieveClientOrderDetailViewV1.as_view()


class ClientPortfolioAPIViewV1(APIView):
    """
    Version 1 of the API for retrieving client portfolio information.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, *args, **kwargs):
        # TODO: Cater for situation where user has more than one clients assigned.
        client = self.request.user.clients.first()

        if client is None:
            # No client assigned to this user
            return JsonResultResponse(
                False,
                _("Could not determine portfolio holdings for client."),
                [
                    {
                        "code": "no_clients_assigned_to_user",
                        "detail": self.request.user.username,
                    }
                ],
            )

        portfolio = {}
        base_cost = Decimal(0.00)
        valuation = Decimal(0.00)

        total_quantity = Decimal(0.00)
        total_gain = Decimal(0.00)
        total_gain_perc = Decimal(0.00)

        if client.cash_holdings is not None:
            cash = utils.round_decimal(client.cash_holdings.balance)
        else:
            cash = Decimal(0.00)

        for holdings in client.holdings.order_by("symbol"):
            try:
                previous_close = (
                    MarketDataEntry.objects.values_list("price", flat=True).get(
                        security_id=holdings.security_id,
                        entry_type=MarketDataEntry.TYPE_CHOICES.previous_close,
                    )
                    / 100
                )
                current_value = holdings.security_balance * previous_close
            except MarketDataEntry.DoesNotExist:
                previous_close = Decimal(0.00)
                current_value = Decimal(0.00)

            vwap = (
                ExecutionReport.vwap(holdings.security_id, client.id) / 100
            )  # Convert to Rands

            total_quantity += holdings.security_balance

            cost_value = holdings.balance * vwap

            gain = current_value - cost_value
            total_gain += gain

            gain_perc = Decimal(0.00)

            if cost_value > Decimal(0.00):
                gain_perc = gain / cost_value * 100

            portfolio[holdings.symbol] = {
                "id": holdings.security_id,
                "quantity": holdings.security_balance,
                "available_for_sale": holdings.broker_available,
                "cost": utils.round_decimal(vwap, rounding=decimal.ROUND_HALF_UP),
                "cost_value": utils.round_decimal(cost_value),
                "current": utils.round_decimal(previous_close),
                "current_value": utils.round_decimal(current_value),
                "gain": utils.round_decimal(gain),
                "gain_perc": utils.round_decimal(gain_perc),
            }

            base_cost += cost_value
            valuation += current_value
        else:

            if base_cost > Decimal(0.00):
                total_gain_perc = total_gain / base_cost * 100

            totals = {
                "total_quantity": total_quantity,
                "base_cost": utils.round_decimal(base_cost),
                "valuation": utils.round_decimal(valuation),
                "total_value": utils.round_decimal(cash + valuation),
                "total_gain": utils.round_decimal(total_gain),
                "total_gain_perc": utils.round_decimal(total_gain_perc),
            }

        return JsonResultResponse(
            True,
            _("Successfully retrieved portfolio for client."),
            {
                "client_name": client.get_full_name(),
                "client_id": client.client_id,
                "account_id": client.account_id,
                "holdings": portfolio,
                "cash": utils.round_decimal(cash),
                "totals": totals,
            },
        )


client_portfolio_view_v1 = ClientPortfolioAPIViewV1.as_view()


class ClientPortfolioAssetAllocationAPIViewV1(APIView):
    """
    Version 1 of the API for retrieving client portfolio asset allocation information.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, *args, **kwargs):
        # TODO: Cater for situation where user has more than one clients assigned.
        client = self.request.user.clients.first()

        if client is None:
            # No client assigned to this user
            return JsonResultResponse(
                False,
                _("Could not determine portfolio holdings for client."),
                [
                    {
                        "code": "no_clients_assigned_to_user",
                        "detail": self.request.user.username,
                    }
                ],
            )

        asset_allocation = defaultdict(Decimal)
        valuation = Decimal(0.00)

        for holdings in client.holdings:
            try:
                previous_close = (
                    MarketDataEntry.objects.values_list("price", flat=True).get(
                        security_id=holdings.security_id,
                        entry_type=MarketDataEntry.TYPE_CHOICES.previous_close,
                    )
                    / 100
                )
                current_value = holdings.security_balance * previous_close
            except MarketDataEntry.DoesNotExist:
                current_value = Decimal(0.00)

            industry = Security.objects.values_list("industry_sector", flat=True).get(
                symbol=holdings.symbol
            )
            asset_allocation[industry] += utils.round_decimal(current_value)

            valuation += current_value

        if client.cash_holdings is not None:
            cash = utils.round_decimal(client.cash_holdings.balance)
        else:
            cash = Decimal(0.00)

        asset_allocation["Cash"] = cash

        return JsonResultResponse(
            True,
            _("Successfully retrieved portfolio for client."),
            {
                "client_name": client.get_full_name(),
                "client_id": client.client_id,
                "account_id": client.account_id,
                "holdings": [(k, v) for k, v in asset_allocation.items()],
                "valuation": utils.round_decimal(valuation),
                "total_value": utils.round_decimal(cash + valuation),
            },
        )


client_portfolio_asset_allocation_view_v1 = (
    ClientPortfolioAssetAllocationAPIViewV1.as_view()
)


class ListClientOrdersAPIViewV1(ListAPIView):
    """
    Version 1 of the API for retrieving the order history for a client.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    client = None

    model = MarketOrder
    serializer_class = MarketOrderListSerializerV1

    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        # TODO: Cater for situation where user has more than one clients assigned.
        self.client = self.request.user.clients.first()

        if self.client is None:
            # No client assigned to this user
            return JsonResultResponse(
                False,
                _("Could not find orders for client."),
                [
                    {
                        "code": "no_clients_assigned_to_user",
                        "detail": self.request.user.username,
                    }
                ],
            )

        return self.list(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet:
        input_serializer = MarketOrderListInputSerializerV1(data=self.request.data)
        input_serializer.is_valid(raise_exception=True)

        return MarketOrder.objects.filter_client_orders_by_status_and_date(
            self.client.id,
            input_serializer.validated_data["status"],
            input_serializer.validated_data["start"],
            input_serializer.validated_data["end"],
        )

    def list(self, request, *args, **kwargs):
        try:
            queryset = self.filter_queryset(self.get_queryset())
        except ValidationError as e:
            return JsonResultResponse(
                False,
                _("Could not retrieve client orders."),
                serializers.get_error_details(e.detail),
            )

        serializer = self.get_serializer(queryset, many=True)

        return JsonResultResponse(
            True, _("Successfully retrieved orders for client."), serializer.data
        )


client_orders_view_v1 = ListClientOrdersAPIViewV1.as_view()


class ContractGeneratorMixin:
    """
    Mixin class for generating contracts, based on execution reports, on the fly.
    """

    @classmethod
    def _generate_contracts_for_reports(cls, report_ids):
        """
        Generate contract note API output for the given IDs.

        :param report_ids: A mapping of ExecutionReport.ids and ExecutionReport.client_order_ids to generate the
        contract for.
        :return: A dictionary containing the contract details.
        """

        contracts = []
        fees = Fee.get_aggregate_fees(report_ids)

        for order_id, fee_breakdown in fees.items():
            # Prepare the contract note structure
            contract = MarketOrder.objects.values(
                "id",
                "order_id",
                "client_id",
                "transact_time",
                "security__id",
                "security__symbol",
                "side",
                "quantity_filled",
                "average_price",
                "status",
            ).get(id=order_id)

            # Used to disable/enable the 'generate note' button on the frontend
            contract["active"] = not (
                (
                    contract["status"] in MarketOrder.INACTIVE_STATES
                    or contract["status"] == MarketOrder.STATUS_CHOICES.filled
                )
                and contract["quantity_filled"] > 0
            )

            # Rewrite keys to produce more useful API output
            contract["security_id"] = contract["security__id"]
            del contract["security__id"]

            contract["symbol"] = contract["security__symbol"]
            del contract["security__symbol"]

            contract["side_display"] = MarketOrder.SIDE_CHOICES[contract["side"]]

            contract["trade_value"] = (
                contract["quantity_filled"] * contract["average_price"]
            )
            contract["fees"] = fee_breakdown
            if contract["side"] == MarketOrder.SIDE_CHOICES.sell:
                contract["amount"] = utils.round_decimal(
                    contract["trade_value"] - fee_breakdown["total"][1]
                )
            else:
                contract["amount"] = utils.round_decimal(
                    contract["trade_value"] + fee_breakdown["total"][1]
                )

            contracts.append(contract)

        return contracts


class ListClientContractsAPIViewV1(ContractGeneratorMixin, APIView):
    """
    Version 1 of the API for retrieving contracts for all completed orders for a client.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    client = None
    serializer_class = MarketOrderListSerializerV1

    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        # TODO: Cater for situation where user has more than one clients assigned.
        self.client = self.request.user.clients.first()

        if self.client is None:
            # No client assigned to this user
            return JsonResultResponse(
                False,
                _("Could not find contracts for client."),
                [
                    {
                        "code": "no_clients_assigned_to_user",
                        "detail": self.request.user.username,
                    }
                ],
            )

        return self.list(request, *args, **kwargs)

    def get_execution_reports(self) -> QuerySet:
        input_serializer = MarketOrderListInputSerializerV1(data=self.request.data)
        input_serializer.is_valid(raise_exception=True)

        report_ids = ExecutionReport.objects.values("id", "client_order_id").cleared(
            client_id=self.client.id,
            start=input_serializer.validated_data["start"],
            end=input_serializer.validated_data["end"],
        )

        return report_ids

    def list(self, request, *args, **kwargs):

        try:
            report_ids = self.get_execution_reports()
        except ValidationError as e:
            return JsonResultResponse(
                False,
                _("Could not retrieve client contracts."),
                serializers.get_error_details(e.detail),
            )

        contracts = self._generate_contracts_for_reports(report_ids)

        return JsonResultResponse(
            True, _("Successfully retrieved contracts for client."), contracts
        )


client_contracts_view_v1 = ListClientContractsAPIViewV1.as_view()


class ClientContractDetailViewV1(ContractGeneratorMixin, APIView):
    """
    Version 1 of the API for retrieving client contract details.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    client = None

    def get(self, request, order_id, *args, **kwargs):
        # TODO: Cater for situation where user has more than one clients assigned.
        self.client = self.request.user.clients.first()

        if self.client is None:
            # No client assigned to this user
            return JsonResultResponse(
                False,
                _("Could not find contracts for client."),
                [
                    {
                        "code": "no_clients_assigned_to_user",
                        "detail": self.request.user.username,
                    }
                ],
            )

        return self.generate_contract_details(order_id)

    def generate_contract_details(self, order_id):

        reports = ExecutionReport.objects.values("id", "client_order_id").filter(
            # Selection criteria must be the same as ExecutionReport.queries.cleared
            client_order_id=order_id,
            status__in=[
                ExecutionReport.STATUS_CHOICES.filled,
                ExecutionReport.STATUS_CHOICES.partially_filled,
            ],
            exec_type=ExecutionReport.EXEC_TYPE_CHOICES.cleared,  # Only generate contract notes for 'cleared' trades
        )

        if reports.count() == 0:
            return JsonResultResponse(
                False,
                _("Could not retrieve contract details for order."),
                [{"code": "no_execution_reports_found", "detail": order_id}],
            )
        try:
            contract = self._generate_contracts_for_reports(reports)[0]
        except KeyError:
            return JsonResultResponse(
                False,
                _("Could not retrieve contract details for order."),
                [{"code": "error_generating_contract", "detail": order_id}],
            )

        if contract["client_id"] != self.client.id:
            raise SuspiciousOperation(
                f"Order with UUID {order_id} does not belong to client {self.client}. Cannot view details! "
            )

        return JsonResultResponse(
            True, _("Successfully retrieved details for contract."), contract
        )


client_contract_detail_view_v1 = ClientContractDetailViewV1.as_view()


class RetrieveGoodTillDateChoicesV1(APIView):
    """
    Version 1 of the API for retrieving the 'good till date' choices that have been configured.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, *args, **kwargs):
        choices = []
        for choice in MarketOrder.GOOD_TILL_DATE_CHOICES:
            choices.append({"id": choice[0], "text": choice[1]})
        return JsonResultResponse(
            True,
            _("The following 'good till date' choices have been configured"),
            choices,
        )


client_orders_good_till_date_choices_view_v1 = RetrieveGoodTillDateChoicesV1.as_view()


class StatementViewV1(APIView, ContextMixin):

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)

    def _get_holdings_summary(self, account_id, start_date, end_date):
        opening_balances = Holdings.get_opening_holdings_balances(account_id)

        securities_summary = {}

        for security_id, opening_balance in opening_balances.items():
            prices = (
                MarketData.objects.filter(security_id=security_id, date__lte=end_date)
                .order_by("-date")
                .values_list("closing_price", flat=True)
            )

            closing_price = prices.first() or Decimal(0.00)
            opening_price = prices.filter(date__lte=start_date).first() or Decimal(0.00)

            if opening_price is None:
                # No price information for statement start period - use oldest available
                opening_price = prices.last()

            opening_quantity = Holdings.get_holdings_balance_at_date(
                account_id, security_id, start_date
            )

            closing_quantity = Holdings.get_holdings_balance_at_date(
                account_id, security_id, end_date
            )

            if opening_quantity == closing_quantity == Decimal(0.00):
                # Don't show securities that have zero opening and closing balances in the summary.
                continue

            opening_price = utils.round_decimal(opening_price / 100)
            closing_price = utils.round_decimal(closing_price / 100)

            securities_summary[security_id] = {
                "description": Security.objects.values_list(
                    "security_desc", flat=True
                ).get(id=security_id),
                "opening_quantity": opening_quantity,
                "opening_price": opening_price,
                "opening_market_value": utils.round_decimal(
                    opening_price * opening_quantity
                ),
                "closing_quantity": closing_quantity,
                "closing_price": closing_price,
                "closing_market_value": utils.round_decimal(
                    closing_price * closing_quantity
                ),
            }

        return securities_summary

    def _get_cash_transactions(
        self, account_id, start_date, end_date, opening_balance=Decimal(0.00)
    ):
        if opening_balance is None:
            opening_balance = Decimal(0.00)

        all_transactions = (
            Transaction.objects.filter(
                account_id=account_id, date__range=(start_date, end_date)
            )
            .order_by("date")
            .values("date", "symbol", "description", "price", "quantity", "trade_id")
        )

        cash_transactions = all_transactions.filter(symbol=Transaction.CASH_SYMBOL)

        balance = opening_balance

        for cash_transaction in cash_transactions:
            balance += cash_transaction["quantity"]
            cash_transaction["balance"] = utils.round_decimal(balance)

            description = cash_transaction["description"].lower()
            if description == "vat":
                # Fix stupid registry label while we are here
                cash_transaction["description"] = description.upper()

            elif any(
                security_transaction in description
                for security_transaction in ["purchase", "sale"]
            ):
                # Add name of share to purchase / sale line items
                symbol = (
                    all_transactions.values_list("symbol", flat=True)
                    .filter(trade_id=cash_transaction["trade_id"])
                    .exclude(symbol=Transaction.CASH_SYMBOL)
                    .first()
                )

                cash_transaction[
                    "description"
                ] = f"{cash_transaction['description']} - {symbol}"

        return cash_transactions

    def _get_security_transactions(self, account_id, start_date, end_date):

        security_transactions = (
            Transaction.objects.filter(
                account_id=account_id, date__range=(start_date, end_date)
            )
            .exclude(symbol=Transaction.CASH_SYMBOL)
            .order_by("symbol", "date")
            .values("date", "symbol", "description", "price", "quantity")
        )

        transactions_per_security = {}
        current_symbol = None
        current_transactions = []
        balance = Decimal(0.00)

        for transaction in security_transactions:

            if current_symbol != transaction["symbol"]:
                # Starting processing of a new security

                if current_transactions:
                    # Group the processed security's transactions
                    transactions_per_security[current_symbol] = current_transactions
                    current_transactions = []

                current_symbol = transaction["symbol"]

                security_id = Security.objects.values_list("id", flat=True).get(
                    security_desc=transaction["symbol"]
                )

                balance = Holdings.get_holdings_balance_at_date(
                    account_id, security_id, start_date
                )

            balance += transaction["quantity"]
            transaction["balance"] = balance
            transaction["value"] = transaction["quantity"] * transaction["price"]

            current_transactions.append(transaction)

        else:
            # Group the last security's transactions
            if current_transactions:
                transactions_per_security[transaction["symbol"]] = current_transactions

        return transactions_per_security

    def get_context_data(self, **kwargs):
        start_date = datetime.datetime.strptime(kwargs["start"], "%d-%m-%Y")
        start_date = timezone.make_aware(start_date)

        end_date = datetime.datetime.strptime(kwargs["end"], "%d-%m-%Y")
        end_date = end_date.replace(hour=23, minute=59, second=59, microsecond=999999)
        end_date = timezone.make_aware(end_date)

        if "uuid" in kwargs:
            client = get_object_or_404(Client, uuid=kwargs["uuid"])
        else:
            client = self.request.user.clients.get()

        opening_balance = Transaction.get_cash_balance_on_date(
            client.account_id, start_date
        ) or Decimal(0.00)

        closing_balance = Transaction.get_cash_balance_on_date(
            client.account_id, end_date
        ) or Decimal(0.00)

        holdings_summary = self._get_holdings_summary(
            client.account_id, start_date, end_date
        )
        cash_transactions = self._get_cash_transactions(
            client.account_id, start_date, end_date, opening_balance=opening_balance
        )

        security_transactions = self._get_security_transactions(
            client.account_id, start_date, end_date
        )

        self.extra_context = {
            "object": client,
            "start_date": start_date,
            "end_date": end_date,
            "opening_balance": opening_balance,
            "closing_balance": closing_balance,
            "holdings_summary": holdings_summary.values(),
            "cash_transactions": cash_transactions,
            "security_transactions": security_transactions,
        }

        return super().get_context_data(**kwargs)

    def get(self, request, *args, **kwargs):
        uuid = kwargs["uuid"]

        if not request.user.has_perm("registry.view_transaction"):

            client = self.request.user.clients.first()
            if client is None:
                # Staff user is not authorised
                self.permission_denied(request)

            if uuid != client.uuid:
                raise SuspiciousOperation(
                    f"{client} is requesting a statement for client with UUID {uuid} without the proper authorization!"
                )

        context = self.get_context_data(*args, **kwargs)

        html_string = render_to_string("clients/statement.html", context)
        html = HTML(string=html_string, base_url=request.build_absolute_uri())
        pdf = html.write_pdf()

        # Generate timestamp to ensure uniqueness between statements
        now = timezone.now()

        response = HttpResponse(pdf, content_type="application/pdf")
        response[
            "Content-Disposition"
        ] = f'attachment; filename="statement-{uuid}-{now}.pdf"'
        return response


statement_view_v1 = StatementViewV1.as_view()


class ContractNoteViewV1(APIView, ContextMixin):

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)

    order = None

    def get_context_data(self, **kwargs):
        report_ids = self.order.execution_reports.values("id", "client_order_id")
        fee_breakdown = Fee.get_aggregate_fees(report_ids)[self.order.id]
        trade_value = self.order.quantity_filled * self.order.average_price

        if self.order.side == MarketOrder.SIDE_CHOICES.sell:
            total_value = trade_value - fee_breakdown["total"][1]
        else:
            total_value = trade_value + fee_breakdown["total"][1]

        # Determine the last fill / partial fill that took place for this order
        # We don't handle any 'DoesNotExists' exceptions as it is assumed that every order that we can
        # request a contract note for will have at least one partial fill.
        last_trade_date = (
            self.order.execution_reports.order_by("transact_time")
            .values_list("transact_time", flat=True)
            .last()
        )

        self.extra_context = {
            "broker": connection.tenant,
            "order": self.order,
            "last_trade_date": last_trade_date,
            "fees": fee_breakdown,
            "trade_value": trade_value,
            "total_value": total_value,
        }

        return super().get_context_data(**kwargs)

    def get(self, request, *args, **kwargs):
        self.order = get_object_or_404(MarketOrder, id=kwargs["order_id"])

        if not request.user.has_perm("registry.view_transaction"):

            client = self.request.user.clients.first()
            if client is None:
                # Staff user is not authorised
                self.permission_denied(request)

            if self.order.client_id != client.id:

                raise SuspiciousOperation(
                    f"{client} is requesting a broker note for order ID {self.order.id} "
                    f"without the proper authorization!"
                )

        context = self.get_context_data(**kwargs)

        # Render PDF
        html_string = render_to_string("clients/contract_note.html", context)
        html = HTML(string=html_string, base_url=request.build_absolute_uri())
        pdf = html.write_pdf()

        # Generate timestamp to ensure uniqueness between contract notes
        now = timezone.now()

        response = HttpResponse(pdf, content_type="application/pdf")
        response[
            "Content-Disposition"
        ] = f'attachment; filename="contract-note-{self.order.id}-{now}.pdf"'

        return response


contract_note_view_v1 = ContractNoteViewV1.as_view()

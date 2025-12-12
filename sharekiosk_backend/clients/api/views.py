import abc
import asyncio
import decimal
import logging
from collections import defaultdict
from decimal import Decimal
import datetime
import pytz

from asgiref.sync import sync_to_async, async_to_sync
from django.utils import timezone
from weasyprint import HTML

from allauth.account.adapter import get_adapter
from django.conf import settings
from django.db import connection
from django.db import transaction
from django.db.models import QuerySet
from django_filters.rest_framework import DjangoFilterBackend
from django.http import Http404, HttpResponse, JsonResponse
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.decorators import method_decorator, classonlymethod
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import (
    ValidationError as DjangoValidationError,
    SuspiciousOperation,
)
from django.views.decorators.csrf import csrf_exempt
from django.views.generic import View
from django.views.generic.base import ContextMixin


from rest_framework.authentication import TokenAuthentication
from rest_framework.decorators import authentication_classes, permission_classes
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
from rest_framework.views import APIView
from rest_framework.viewsets import ModelViewSet

from sharekiosk_backend.auth import utils as auth_utils
from sharekiosk_backend.core import utils
from sharekiosk_backend.core.api import serializers
from sharekiosk_backend.core.api.permissions import ModelPermissionsWithView
from sharekiosk_backend.core.views import JsonResultResponse
from sharekiosk_backend.market.models import (
    MarketData,
    MarketDataEntry,
    Security,
    SecurityTradingStatus,
)
from sharekiosk_backend.market.models_import_conflicts import ExecutionReport, Fee
from sharekiosk_backend.registry.models import Transaction, Position

from .permissions import ClientViewPermission
from sharekiosk_backend.clients.api.serializers.core import (
    ClientSerializerV2,
    DocumentSerializerV2,
    CashInstructionSerializerV2,
    MarketOrderListInputSerializerV2,
    MarketOrderSerializerV2,
    MarketOrderListSerializerV2,
    ClientDocumentSerializerV2,
    CashWithdrawalInstructionInfoSerializerV2,
    BankAccountVerificationSerializerV2
)
from sharekiosk_backend.registry.api.serializers.four_a_x import AccountSerializer
from ..models import Client, CashInstruction, CashWithdrawalInstructionInfo, MarketOrder, Document, DocumentType, \
    Security, BankAccount

logger = logging.getLogger(__name__)


class NoClientForUser(Exception):
    pass


class ClientNotFICACompliant(Exception):
    pass


class IsFICACompliantAPIViewMixin:
    """
    A Mixin that can be used to ensure that only FICA'd clients can access a view
    """

    client = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.check_client_is_fica_compliant(request, *args, **kwargs)

    def check_client_is_fica_compliant(self, request, *args, **kwargs):
        # TODO: Cater for situation where user has more than one clients assigned.
        try:
            if self.client is None:
                self.client = self.request.user.clients.first()
        except AttributeError:
            if self.request.user.is_anonymous:
                # No clients available for this user - ok
                pass

        if self.client is None:
            raise NoClientForUser(f"No client linked to user '{self.request.user}'.")

        if not self.client.juristic_person.fica_compliant:
            raise ClientNotFICACompliant(
                f"Client '{self.client.juristic_person}' is not FICA compliant!"
            )

    def handle_exception(self, exc):
        if isinstance(exc, NoClientForUser):
            # No client assigned to this user
            logger.warning(f"Permission denied: {exc}")

            return JsonResultResponse(
                False,
                _("Could not find a Client record linked to this User."),
                [
                    {
                        "code": "no_clients_assigned_to_user",
                        "detail": self.request.user.username,
                    }
                ],
            )
        elif isinstance(exc, ClientNotFICACompliant):
            logger.warning(f"Permission denied: {exc}")

            return JsonResultResponse(
                False,
                _("Not allowed: Client is not FICA compliant!"),
                [
                    {
                        "code": "client_not_fica_compliant",
                        "detail": self.request.user.username,
                    }
                ],
            )

        return super().handle_exception(exc)


class IsClientViewMixin:
    """
    A Mixin that can be used to ensure that the request orginates from a client
    """

    client = None

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        self.check_if_client(request, *args, **kwargs)

    def check_if_client(self, request, *args, **kwargs):
        # TODO: Cater for situation where user has more than one clients assigned.
        try:
            if self.client is None:
                self.client = self.request.user.clients.first()
        except AttributeError:
            if self.request.user.is_anonymous:
                # No clients available for this user - ok
                pass

        if self.client is None:
            raise NoClientForUser(f"No client linked to user '{self.request.user}'.")

    def handle_exception(self, exc):
        if isinstance(exc, NoClientForUser):
            # No client assigned to this user
            logger.warning(f"Permission denied: {exc}")

            return JsonResultResponse(
                False,
                _("Could not find a Client record linked to this User."),
                [
                    {
                        "code": "no_clients_assigned_to_user",
                        "detail": self.request.user.username,
                    }
                ],
            )

        return super().handle_exception(exc)


class CancelClientOrderAPIViewV2(IsFICACompliantAPIViewMixin, GenericAPIView):
    """
    Version 2 of the API for cancelling one of the logged-in clients' orders.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        id_ = kwargs["id"]

        try:
            if (
                MarketOrder.objects.values_list("account_id", flat=True).get(id=id_)
                != self.client.account_id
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


client_orders_cancel_view_v2 = CancelClientOrderAPIViewV2.as_view()


class CreateCashInstructionAPIViewV2(IsClientViewMixin, GenericAPIView):
    """
    Version 2 of the API for submitting a new cash instruction.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    model = CashInstruction
    serializer_class = CashInstructionSerializerV2

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.serializer = None

    def create(self, request, *args, **kwargs):

        self.serializer = self.get_serializer(data=request.data)
        self.serializer.is_valid(raise_exception=True)

        self.perform_create(self.serializer)

    def perform_create(self, serializer):
        serializer.save()

    def _get_account(self, request):
        from sharekiosk_backend.registry.models import Account

        account_num = request.data.get("account", None)

        try:
            account = Account.objects.get(id=account_num)
            return account
        except Account.DoesNotExist:
            return None

    def _check_if_bank_account_verified(self, request):

        account = self._get_account(request)
        if account:
            verification_status = account.client.juristic_person.bank_account.last_verified_status
            if verification_status is None or verification_status == "rejected":
                return False, verification_status
            elif verification_status == "approved":
                return True, verification_status
        else:
            return False, None

    def _check_if_bank_verification_enabled(self):
        from sharekiosk_backend.paysoft.models import BankAccountVerificationIntegration

        verification_integration_enabled = BankAccountVerificationIntegration.objects.first()
        if verification_integration_enabled and verification_integration_enabled.enabled:
            return True
        return False

    def _create_cash_instruction(self, request, *args, **kwargs):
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

    def post(self, request, *args, **kwargs):
        verified, status = self._check_if_bank_account_verified(request)
        cash_instruction_type = request.data.get("type")
        if cash_instruction_type == CashInstruction.TYPE_CHOICES.withdraw and self._check_if_bank_verification_enabled():
            if not verified:
                if status == "submitted":
                    return JsonResultResponse(
                        False,
                        _("Cash instruction not submitted. Your account is still under verification."),
                        [{"code": "account_not_verified", "detail": request.data["account"]}],
                    )
                else:
                    try:
                        account_instance = self._get_account(request)
                        bank_account = account_instance.client.juristic_person.bank_account

                        bank_account_verification = {
                            "bank_account": bank_account.id,
                            "bank_name": bank_account.bank_name.id,
                            "account_number": bank_account.account_number,
                            "system_user_modified": True
                        }
                        acc_serializer = BankAccountVerificationSerializerV2(data=bank_account_verification)
                        acc_serializer.is_valid(raise_exception=True)
                        instance = acc_serializer.save()

                        if instance:
                            return JsonResultResponse(
                                False,
                                _("Cash instruction not submitted. Your account is not verified yet however we have instantiated "
                                  "the bank account verification process."),
                                [{"code": "account_not_verified", "detail": request.data["account"]}],
                            )
                        else:
                            return JsonResultResponse(
                                False,
                                _("Cash instruction not submitted. Your account is not verified yet, please contact the support"
                                  "team for more information."),
                                [{"code": "account_not_verified", "detail": request.data["account"]}],
                            )
                    except Exception as e:
                        return JsonResultResponse(
                            False, _("Could not create cash instruction."), e
                        )
            else:
                self._create_cash_instruction(request, *args, **kwargs)
        else:
            self._create_cash_instruction(request, *args, **kwargs)


cash_instruction_create_view_v2 = CreateCashInstructionAPIViewV2.as_view()


@method_decorator(csrf_exempt, name='dispatch')
@method_decorator(authentication_classes([TokenAuthentication]), name='dispatch')
@method_decorator(permission_classes([IsAuthenticated]), name='dispatch')
@method_decorator(transaction.non_atomic_requests, name="dispatch")
class VerifyBankAccountAPIViewV2(View):
    """
    API endpoint for verifying bank account details.
    """

    @classonlymethod
    def as_view(cls, **initkwargs):
        view = super().as_view(**initkwargs)
        view._is_coroutine = asyncio.coroutines._is_coroutine
        return view

    async def _wait_for_account_verification(self, bank_account, timeout=60):
        for i in range(timeout):
            bank_account_details = await sync_to_async(BankAccount.objects.get)(id=bank_account.id)
            if bank_account_details.last_verified_status in ("approved", "rejected"):
                return bank_account_details.last_verified_status
            if bank_account_details.last_verified_status is None and i == timeout - 1:
                return None
            await asyncio.sleep(1)
        return None

    @sync_to_async
    def _check_client_bank_account_verification(self, client):
        if client:
            verification_status = client.juristic_person.bank_account.last_verified_status
            if verification_status is None or verification_status == "rejected":
                return False, verification_status
            elif verification_status == "approved":
                return True, verification_status
        return False, None

    @sync_to_async
    def _get_bank_account_details(self, client):
        bank_account = client.juristic_person.bank_account

        return {
            "bank_account": bank_account.id,
            "bank_name": bank_account.bank_name.id,
            "account_number": bank_account.account_number,
            "system_user_modified": True
        }

    async def post(self, request, uuid, *args, **kwargs):
        client = await sync_to_async(get_object_or_404)(Client, uuid=uuid)

        status, verification = await self._check_client_bank_account_verification(client)

        if not status and not verification:
            try:

                bank_account_verification = await self._get_bank_account_details(client)

                acc_serializer = BankAccountVerificationSerializerV2(
                    data=bank_account_verification
                )

                acc_serializer.is_valid(raise_exception=True)

                instance = await sync_to_async(acc_serializer.save)()

                if instance:
                    verification_complete = await self._wait_for_account_verification(
                        client.juristic_person.bank_account, 60)
                    if verification_complete is not None and verification_complete == "approved":
                        return JsonResponse({
                            "success": True,
                            "message": (
                                "Your account is now verified."
                            ),
                        })
                    return JsonResponse({
                        "success": False,
                        "message": (
                            "Your bank account verification is unsucessful."
                        ),
                    })

            except Exception as e:
                logger.error(f"Bank acccount verification workflow failed with error {e}")
                return JsonResponse({
                    "success": False,
                    "message": (
                        "Could not create bank account verification workflow."
                    ),
                })

        return JsonResponse({
            "success": False,
            "message": (
                "Account already has verification status."
            ),
        })

    # async def post(self, request, uuid, *args, **kwargs):
    #     client = get_object_or_404(Client, uuid=uuid)
    #     if client:
    #         status, verification = self._check_client_bank_account_verification(client)
    #         if not status and not verification: # Only try reverification for accounts without any prior verification.
    #             try:
    #                 bank_account = client.juristic_person.bank_account
    #
    #                 bank_account_verification = {
    #                     "bank_account": bank_account.id,
    #                     "bank_name": bank_account.bank_name.id,
    #                     "account_number": bank_account.account_number,
    #                     "system_user_modified": True
    #                 }
    #                 acc_serializer = BankAccountVerificationSerializerV2(data=bank_account_verification)
    #                 acc_serializer.is_valid(raise_exception=True)
    #                 instance = acc_serializer.save()
    #
    #                 if instance:
    #                     verification_complete = await self._wait_for_account_verification(bank_account, 60)
    #                     if verification_complete is not None:
    #                         return JsonResultResponse(
    #                             False,
    #                             _("Cash instruction not submitted. Your account is not verified yet however we have instantiated "
    #                               "the bank account verification process."),
    #                             [{"code": "account_not_verified", "detail": request.data["account"]}],
    #                         )
    #                     return JsonResultResponse(
    #                         False,
    #                         _("Cash instruction not submitted. Your account is not verified yet however we have instantiated "
    #                           "the bank account verification process."),
    #                         [{"code": "account_not_verified", "detail": request.data["account"]}],
    #                     )
    #
    #             except Exception as e:
    #                 return JsonResultResponse(
    #                     False, _("Could not create cash bank account verification workflow."), e
    #                 )


client_verify_bank_account_view_v2 = VerifyBankAccountAPIViewV2.as_view()


class CashAvailableToTradeAPIViewV2(IsFICACompliantAPIViewMixin, APIView):
    """
    Version 2 of the API for retrieving the cash that this client has available to trade.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, *args, **kwargs):
        return JsonResultResponse(
            True,
            _("Successfully calculated the cash available to trade"),
            utils.round_decimal(self.client.cash_available_to_trade),
        )


client_cash_available_to_trade_view_v2 = CashAvailableToTradeAPIViewV2.as_view()


class CreateClientAPIViewV2(GenericAPIView):
    """
    Version 2 of the API for creating clients replicates the internal data structure.
    """

    permission_classes = (AllowAny,)
    renderer_classes = (JSONRenderer,)

    model = Client
    serializer_class = ClientSerializerV2

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.serializer = None

    def create(self, request, *args, **kwargs):

        request.data["mandate_signature_mode"] = Client.MODE_OF_MANDATE_SIGNATURE_CHOICES.Digital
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
            get_adapter(request).set_password(client.user, request.data["password"])

            # Create account if mandate_approved / mandate_signature mode and is individual / company

            if client.mandate_approved_at and client.mandate_signature_mode == 'Digital':
                account_data = {"client": client.id, "balance": Decimal(0.00), "available": Decimal(0.00),
                                "locked": Decimal(0.00),
                                "last_update_time": timezone.localtime()}

                account_serializer = AccountSerializer(data=account_data)
                account_serializer.is_valid(raise_exception=True)
                account_serializer.save()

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


client_create_view_v2 = CreateClientAPIViewV2.as_view()


class CreateMarketOrderAPIViewV2(IsFICACompliantAPIViewMixin, GenericAPIView):
    """
    Version 2 of the API for submitting a new market order.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    model = MarketOrder
    serializer_class = MarketOrderSerializerV2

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
            serializer = self.get_serializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            security_id = request.data.get("security")
            is_tradable = Security.objects.filter(
                id=security_id,
                tradable=True,
            ).exists()
            security_name = Security.objects.values_list("name", flat=True).get(id=security_id)
            if not is_tradable:
                return JsonResultResponse(
                    False,
                    _(f"Trading blocked:"),
                    [{"code": "security_not_tradable", "detail": f"This security is currently unavailable for trading. "
                                                                 f"For assistance, email general@atrade.co.za"}],
                )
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


market_order_create_view_v2 = CreateMarketOrderAPIViewV2.as_view()


class AvailableToSellAPIViewV2(IsFICACompliantAPIViewMixin, APIView):
    """
    Version 2 of the API for retrieving the quantity of shares that this client has available to sell.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, security_id, *args, **kwargs):
        try:
            symbol = Security.objects.values_list("symbol", flat=True).get(
                id=security_id
            )
            positions = self.client.positions.get(symbol=symbol)

            return JsonResultResponse(
                True,
                _("Successfully determined quantity of shares available for sale"),
                utils.round_decimal(positions.broker_available),
            )

        except Security.DoesNotExist:
            return JsonResultResponse(
                False,
                _("No Security matches the given query."),
                [{"code": "unknown_security_id", "detail": self.request.user.username}],
            )
        except Position.DoesNotExist:
            return JsonResultResponse(
                True,
                _("No securities available to sell."),
                utils.round_decimal(Decimal(0.00)),
            )


market_available_to_sell_view_v2 = AvailableToSellAPIViewV2.as_view()


class FicaUploadAPIViewV2(GenericAPIView):
    """
    Upload a juristic person's FICA documents.

    Version 2 of the API assumes that file content will be base64 encoded.
    """

    permission_classes = (AllowAny,)

    serializer_class = DocumentSerializerV2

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


fica_upload_doc_view_v2 = FicaUploadAPIViewV2.as_view()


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
    serializer_data_accessor = "data"  # Attribute to use for serializing instances: usually 'data' or 'flat_data'.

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


class RetrieveUpdateUserClientAPIViewV2(RetrieveUpdateUserClientAPIViewBase):
    serializer_class = ClientSerializerV2


user_client_view_v2 = RetrieveUpdateUserClientAPIViewV2.as_view()


class RetrieveClientNameAPIViewV2(APIView):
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
            {"uuid": client.uuid, "account_id": client.account_id, "name": str(client.get_display_name)},
        )


client_name_view_v2 = RetrieveClientNameAPIViewV2.as_view()


class RetrieveMandateApprovedAtAPIViewV2(APIView):
    """
    API endpoint for retrieving client mandate approved at status.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, uuid, *args, **kwargs):
        client = get_object_or_404(Client, uuid=uuid)
        if client.mandate_approved_at:
            return JsonResultResponse(
                True,
                f"Successfully retrieved client mandate approved at with status.",
                {"status": True},
            )

        return JsonResultResponse(
            True,
            f"Successfully retrieved client mandate approved at with status.",
            {"status": False},
        )

    def post(self, request, uuid, *args, **kwargs):

        client = get_object_or_404(Client, uuid=uuid)
        try:
            data = {"mandate_approved_at": timezone.now(),
                    "mandate_signature_mode": Client.MODE_OF_MANDATE_SIGNATURE_CHOICES.Digital}
            client_serializer = ClientSerializerV2(client, data=data, partial=True)
            if client_serializer.is_valid():
                client_serializer.save()

            return JsonResultResponse(
                True,
                _("Client mandate updated successfully!"),
                [client_serializer.data],
            )
        except ValidationError as e:
            return JsonResultResponse(
                False,
                _("Could not update mandate approved at"),
                serializers.get_error_details(e.detail),
            )

    def delete(self, request, uuid, *args, **kwargs):

        client = get_object_or_404(Client, uuid=uuid)
        try:
            data = {"mandate_approved_at": None,
                    "mandate_signature_mode": None}
            client_serializer = ClientSerializerV2(client, data=data, partial=True)
            if client_serializer.is_valid():
                client_serializer.save()

            return JsonResultResponse(
                True,
                _("Client mandate updated successfully!"),
                [client_serializer.data],
            )
        except ValidationError as e:
            return JsonResultResponse(
                False,
                _("Could not update mandate approved at"),
                serializers.get_error_details(e.detail),
            )


client_mandate_approved_at_view_v2 = RetrieveMandateApprovedAtAPIViewV2.as_view()


class RetrievePIPStatusAPIViewV2(APIView):
    """
    API endpoint for retrieving the PIP Status.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, uuid, *args, **kwargs):
        client = get_object_or_404(Client, uuid=uuid)
        return JsonResultResponse(
            True,
            f"Successfully retrieved PIP with status.",
            {"status": client.pip_status},
        )

    def post(self, request, uuid, *args, **kwargs):

        client = get_object_or_404(Client, uuid=uuid)
        try:
            data = {"pip_status": request.data["pip_status"]}
            client_serializer = ClientSerializerV2(client, data=data, partial=True)
            if client_serializer.is_valid():
                client_serializer.save()

            return JsonResultResponse(
                True,
                _("PIP status updated successfully!"),
                [client_serializer.data],
            )
        except ValidationError as e:
            return JsonResultResponse(
                False,
                _("Could not update PIP status."),
                serializers.get_error_details(e.detail),
            )


pip_status_view_v2 = RetrievePIPStatusAPIViewV2.as_view()


class RetrieveClientOrderDetailAPIViewV2(IsFICACompliantAPIViewMixin, RetrieveAPIView):
    """
    Version 2 of the API for retrieving client order details.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    model = MarketOrder
    serializer_class = MarketOrderSerializerV2

    lookup_field = lookup_url_kwarg = "id"
    queryset = model.objects.all()

    def get(self, request, *args, **kwargs):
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

        if instance.account_id != self.client.account_id:
            raise SuspiciousOperation(
                f"Order with UUID {instance.id} does not belong to client {self.client}. Cannot cancel order! "
            )

        serializer = self.get_serializer(instance)

        return JsonResultResponse(
            True, "Successfully retrieved order details.", serializer.data
        )


client_order_detail_view_v2 = RetrieveClientOrderDetailAPIViewV2.as_view()


class ClientPortfolioAPIViewV2(IsFICACompliantAPIViewMixin, APIView):
    """
    Version 2 of the API for retrieving client portfolio information.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, *args, **kwargs):
        portfolio = {}
        base_cost = Decimal(0.00)
        valuation = Decimal(0.00)

        total_quantity = Decimal(0.00)
        total_gain = Decimal(0.00)

        if self.client.account is not None:
            cash = utils.round_decimal(self.client.account.balance)
        else:
            cash = Decimal(0.00)

        for position in self.client.positions.order_by("symbol"):
            try:
                status = SecurityTradingStatus.objects.values_list(
                    "status", flat=True
                ).get(security_id=position.security_id)

                if status == SecurityTradingStatus.TRADING_STATUS.de_listed:
                    # Don't show de-listed securities in Client portfolios
                    if position.balance > 0:
                        logger.error(
                            f"Client {self.client} has a non-zero portfolio balance for de-listed "
                            f"security {position.symbol}!"
                        )
                    continue
            except SecurityTradingStatus.DoesNotExist:
                # No status defined for this security - skip de-listed check
                pass
            try:
                hour = datetime.datetime.now(pytz.timezone('Africa/Johannesburg')).hour
                market_open = int(settings.MARKET_OPEN[:2])
                market_close = int(settings.MARKET_CLOSE[:2])
                if hour < market_open:
                    try:
                        price = MarketDataEntry.objects.values_list("price", flat=True).get(
                            security_id=position.security_id,
                            entry_type=MarketDataEntry.TYPE_CHOICES.closing_price,
                        )
                    except MarketDataEntry.DoesNotExist:
                        price = MarketDataEntry.objects.values_list("price", flat=True).get(
                            security_id=position.security_id,
                            entry_type=MarketDataEntry.TYPE_CHOICES.trade,
                        )
                elif market_open <= hour < market_close:
                    price = MarketDataEntry.objects.values_list("price", flat=True).get(
                        security_id=position.security_id,
                        entry_type=MarketDataEntry.TYPE_CHOICES.trade,
                    )
                else:
                    closing_prices = MarketDataEntry.objects.values_list("price", "created", "modified").filter(
                        security_id=position.security_id,
                        entry_type=MarketDataEntry.TYPE_CHOICES.closing_price,
                    ).order_by('-modified')
                    today = timezone.now().date()
                    closing_price = closing_prices.filter(created__date=today).first() or closing_prices.filter(
                        modified__date=today).first()
                    if closing_price:
                        price = closing_price[0]
                    else:
                        price = MarketDataEntry.objects.values_list("price", flat=True).get(
                            security_id=position.security_id,
                            entry_type=MarketDataEntry.TYPE_CHOICES.trade,
                        )
                if price is None:
                    price = MarketDataEntry.objects.values_list("price", flat=True).get(
                        security_id=position.security_id,
                        entry_type=MarketDataEntry.TYPE_CHOICES.trade,
                    )
                price = price / 100
                current_value = position.balance * price
            except MarketDataEntry.DoesNotExist:
                price = Decimal(0.00)
                current_value = Decimal(0.00)

            vwap = (
                ExecutionReport.vwap(position.security_id, self.client.account_id) / 100
            )  # Convert to Rands

            total_quantity += position.balance

            cost_value = position.balance * position.avg_price

            gain = current_value - cost_value
            total_gain += gain

            gain_perc = Decimal(0.00)

            if cost_value > Decimal(0.00):
                gain_perc = gain / cost_value * 100

            portfolio[position.symbol] = {
                "id": position.security_id,
                "quantity": position.balance,
                "available_for_sale": position.broker_available,
                "cost": utils.round_decimal(position.avg_price, rounding=decimal.ROUND_HALF_UP),
                "cost_value": utils.round_decimal(cost_value),
                "encumbered": position.broker_encumbered,
                "current": utils.round_decimal(price),
                "current_value": utils.round_decimal(current_value),
                "gain": utils.round_decimal(gain),
                "gain_perc": utils.round_decimal(gain_perc),
            }

            base_cost += cost_value
            valuation += current_value
        else:

            totals = {
                "total_quantity": total_quantity,
                "base_cost": utils.round_decimal(base_cost),
                "valuation": utils.round_decimal(valuation),
                "total_value": utils.round_decimal(cash + valuation),
                "total_gain": utils.round_decimal(total_gain),
            }

        return JsonResultResponse(
            True,
            _("Successfully retrieved portfolio for self.client."),
            {
                "client_name": self.client.get_full_name(),
                "client_id": self.client.client_id,
                "account_id": self.client.account_id,
                "holdings": portfolio,
                "cash": utils.round_decimal(cash),
                "totals": totals,
            },
        )


client_portfolio_view_v2 = ClientPortfolioAPIViewV2.as_view()


class ClientPortfolioAssetAllocationAPIViewV2(IsFICACompliantAPIViewMixin, APIView):
    """
    Version 2 of the API for retrieving client portfolio asset allocation information.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, *args, **kwargs):
        asset_allocation = defaultdict(Decimal)
        valuation = Decimal(0.00)

        for positions in self.client.positions:
            try:
                hour = datetime.datetime.now(pytz.timezone('Africa/Johannesburg')).hour
                market_open = int(settings.MARKET_OPEN[:2])
                market_close = int(settings.MARKET_CLOSE[:2])
                if hour < market_open:
                    try:
                        price = MarketDataEntry.objects.values_list("price", flat=True).get(
                            security_id=positions.security_id,
                            entry_type=MarketDataEntry.TYPE_CHOICES.closing_price,
                        )
                    except MarketDataEntry.DoesNotExist:
                        price = MarketDataEntry.objects.values_list("price", flat=True).get(
                            security_id=positions.security_id,
                            entry_type=MarketDataEntry.TYPE_CHOICES.trade,
                        )
                elif market_open <= hour < market_close:
                    price = MarketDataEntry.objects.values_list("price", flat=True).get(
                        security_id=positions.security_id,
                        entry_type=MarketDataEntry.TYPE_CHOICES.trade,
                    )
                else:
                    closing_prices = MarketDataEntry.objects.values_list("price", "created", "modified").filter(
                        security_id=positions.security_id,
                        entry_type=MarketDataEntry.TYPE_CHOICES.closing_price,
                    ).order_by('-modified')

                    today = timezone.now().date()

                    closing_price = closing_prices.filter(created__date=today).first() or closing_prices.filter(
                        modified__date=today).first()
                    if closing_price:
                        price = closing_price[0]
                    else:
                        price = MarketDataEntry.objects.values_list("price", flat=True).get(
                            security_id=positions.security_id,
                            entry_type=MarketDataEntry.TYPE_CHOICES.trade,
                        )
                if price is None:
                    price = MarketDataEntry.objects.values_list("price", flat=True).get(
                        security_id=positions.security_id,
                        entry_type=MarketDataEntry.TYPE_CHOICES.trade,
                    )
                price = price / 100
                current_value = positions.balance * price
            except MarketDataEntry.DoesNotExist:
                current_value = Decimal(0.00)

            industry = Security.objects.values_list("industry_sector", flat=True).get(
                symbol=positions.symbol
            )
            asset_allocation[industry] += utils.round_decimal(current_value)

            valuation += current_value

        if self.client.account is not None:
            cash = utils.round_decimal(self.client.account.balance)
        else:
            cash = Decimal(0.00)

        asset_allocation["Cash"] = cash

        return JsonResultResponse(
            True,
            _("Successfully retrieved portfolio for self.client."),
            {
                "client_name": self.client.get_full_name(),
                "client_id": self.client.client_id,
                "account_id": self.client.account_id,
                "holdings": [(k, v) for k, v in asset_allocation.items()],
                "valuation": utils.round_decimal(valuation),
                "total_value": utils.round_decimal(cash + valuation),
            },
        )


client_portfolio_asset_allocation_view_v2 = (
    ClientPortfolioAssetAllocationAPIViewV2.as_view()
)


class ListClientOrdersAPIViewV2(IsFICACompliantAPIViewMixin, ListAPIView):
    """
    Version 2 of the API for retrieving the order history for a client.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    model = MarketOrder
    serializer_class = MarketOrderListSerializerV2

    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        return self.list(request, *args, **kwargs)

    def get_queryset(self) -> QuerySet:
        input_serializer = MarketOrderListInputSerializerV2(data=self.request.data)
        input_serializer.is_valid(raise_exception=True)

        return MarketOrder.objects.filter_client_orders_by_status_and_date(
            self.client.account_id,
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


client_orders_view_v2 = ListClientOrdersAPIViewV2.as_view()


class ListClientCashInstructionsAPIViewV2(IsFICACompliantAPIViewMixin, ListAPIView):
    """
    Version 2 of the API for retrieving the cash instructions for a client.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    model = CashInstruction
    serializer_class = CashInstructionSerializerV2

    http_method_names = ["get"]

    lookup_field = "account_id"

    queryset = CashInstruction.objects.all().order_by("-created", "-modified")

    def get(self, request, *args, **kwargs):
        return self.list(request, *args, **kwargs)

    def get_queryset(self):
        queryset = CashInstruction.objects.filter(account_id=self.client.account_id).order_by("-created", "-modified")
        status = self.request.query_params.get('status')
        type = self.request.query_params.get('type')
        if type is not None:
            queryset = CashInstruction.objects.filter(
                account_id=self.client.account_id, type=type).order_by("-created", "-modified")
        if status is not None:
            queryset = CashInstruction.objects.filter(
                account_id=self.client.account_id, status=status).order_by("-created", "-modified")
        if type and status:
            queryset = CashInstruction.objects.filter(
                account_id=self.client.account_id, status=status, type=type).order_by("-created")
        return queryset

    def list(self, request, *args, **kwargs):
        try:
            queryset = self.get_queryset()
        except ValidationError as e:
            return JsonResultResponse(
                False,
                _("Could not retrieve client cash instructions."),
                serializers.get_error_details(e.detail),
            )

        serializer = self.get_serializer(queryset, many=True)

        return JsonResultResponse(
            True, _("Successfully retrieved cash instructions for client."), serializer.data
        )


client_cash_instructions_view_v2 = ListClientCashInstructionsAPIViewV2.as_view()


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
                "account__client_id",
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


class ListClientContractsAPIViewV2(
    IsFICACompliantAPIViewMixin, ContractGeneratorMixin, APIView
):
    """
    Version 2 of the API for retrieving contracts for all completed orders for a client.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    serializer_class = MarketOrderListSerializerV2

    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        return self.list(request, *args, **kwargs)

    def get_execution_reports(self) -> QuerySet:
        input_serializer = MarketOrderListInputSerializerV2(data=self.request.data)
        input_serializer.is_valid(raise_exception=True)

        report_ids = ExecutionReport.objects.values("id", "client_order_id").cleared(
            account_id=self.client.account_id,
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


client_contracts_view_v2 = ListClientContractsAPIViewV2.as_view()


class ClientContractDetailAPIViewV2(
    IsFICACompliantAPIViewMixin, ContractGeneratorMixin, APIView
):
    """
    Version 2 of the API for retrieving client contract details.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, order_id, *args, **kwargs):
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

        if contract["account__client_id"] != self.client.id:
            raise SuspiciousOperation(
                f"Order with UUID {order_id} does not belong to client {self.client}. Cannot view details! "
            )

        return JsonResultResponse(
            True, _("Successfully retrieved details for contract."), contract
        )


client_contract_detail_view_v2 = ClientContractDetailAPIViewV2.as_view()


class RetrieveGoodTillDateChoicesAPIViewV2(APIView):
    """
    Version 2 of the API for retrieving the 'good till date' choices that have been configured.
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


client_orders_good_till_date_choices_view_v2 = (
    RetrieveGoodTillDateChoicesAPIViewV2.as_view()
)


class StatementAPIViewV2(IsFICACompliantAPIViewMixin, APIView, ContextMixin):
    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)

    def initial(self, request, *args, **kwargs):
        if "uuid" in kwargs:
            self.client = get_object_or_404(Client, uuid=kwargs["uuid"])
        else:
            self.client = self.request.user.clients.get()

        super().initial(request, *args, **kwargs)

    def _get_positions_summary(self, positions, start_date, end_date):
        securities_summary = {}

        for position in positions:
            prices = (
                MarketData.objects.filter(
                    security_id=position.security_id, date__lte=end_date

                )
                .order_by("-date")
                .values_list("closing_price", flat=True)
            )

            default_zero_value = Decimal(0)
            closing_price = prices.exclude(**{f"closing_price__exact": default_zero_value}) \
                .values_list("closing_price", flat=True).first()
            if not closing_price:
                closing_price = default_zero_value
            opening_price = prices.filter(date__lte=start_date).exclude(**{f"closing_price__exact": default_zero_value}) \
                .values_list("closing_price", flat=True).first()
            if opening_price is None:
                # No price information for statement start period - use oldest available
                opening_price = prices.last()

            opening_quantity = position.get_balance_at_date(start_date)
            closing_quantity = position.get_balance_at_date(end_date)

            if opening_quantity == closing_quantity == Decimal(0.00):
                # Don't show securities that have zero opening and closing balances in the summary.
                continue

            opening_price = utils.round_decimal(opening_price / 100)
            closing_price = utils.round_decimal(closing_price / 100)

            securities_summary[position.security_id] = {
                "description": Security.objects.values_list(
                    "security_desc", flat=True
                ).get(id=position.security_id),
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

    def _get_transactions_with_balances(
        self, account_id, start_date, end_date, opening_balance=Decimal(0.00)
    ):
        if opening_balance is None:
            opening_balance = Decimal(0.00)

        all_transactions = (
            Transaction.objects.filter(
                account_id=account_id, date__range=(start_date, end_date)
            )
            .order_by("date")
            .values(
                "date",
                "symbol",
                "type",
                "subtype",
                "amount",
                "trade_id",
            )
        )

        balance = opening_balance
        statement_transactions = []

        for transaction in all_transactions:
            if (
                Transaction.is_share_related(
                    transaction["type"], transaction["subtype"]
                )
                and not transaction["type"] == Transaction.TYPE_CHOICES.trade
            ):
                # Don't show share-related transactions that were not bought / sold on open market
                continue

            balance += transaction["amount"]
            transaction["balance"] = utils.round_decimal(balance)

            if transaction["type"] == Transaction.TYPE_CHOICES.trade:

                description = (
                    "Security Purchase"
                    if transaction["amount"] < 0
                    else "Security Sale"
                )
                description += f" - {transaction['symbol']}"

            else:
                description = Transaction.get_description(
                    transaction["type"], transaction["subtype"]
                )

            transaction["description"] = description
            statement_transactions.append(transaction)

        return statement_transactions

    def _get_withdrawal_transactions(self, account_id, start_date, end_date):

        cash_withdrawal_instructions_info = CashWithdrawalInstructionInfo.objects.filter(
            cash_withdrawal_instruction__account__id=account_id,
            created__range=(start_date, end_date),
            cash_withdrawal_instruction__status=CashInstruction.STATUS_CHOICES.reconciled
        ).order_by("-modified")

        return cash_withdrawal_instructions_info

    def _get_security_transactions(self, account_id, positions, start_date, end_date):

        security_id_mappings = {
            position.security_id: position for position in positions
        }

        transactions = (
            Transaction.objects.filter(
                account_id=account_id,
                date__range=(start_date, end_date),
                type__in=Transaction.SHARE_RELATED_TYPES,
            )
            .order_by("symbol", "date")
            .values(
                "date",
                "security_id",
                "symbol",
                "type",
                "subtype",
                "price",
                "quantity",
                "amount",
            )
        )

        transactions_per_security = {}
        current_symbol = None
        current_transactions = []
        balance = Decimal(0.00)

        for transaction in transactions:
            if not Transaction.is_share_related(
                transaction["type"], transaction["subtype"]
            ):
                continue

            if current_symbol != transaction["symbol"]:
                # Starting processing of a new security

                if current_transactions:
                    # Group the processed security's transactions
                    transactions_per_security[current_symbol] = current_transactions
                    current_transactions = []

                current_symbol = transaction["symbol"]

                balance = security_id_mappings[
                    transaction["security_id"]
                ].get_balance_at_date(start_date)

            if transaction["type"] == Transaction.TYPE_CHOICES.trade:
                description = (
                    "Security Purchase"
                    if transaction["amount"] < 0
                    else "Security Sale"
                )
            else:
                description = Transaction.get_description(
                    transaction["type"], transaction["subtype"]
                )

            description += f" - {transaction['symbol']}"

            balance += transaction["quantity"]
            transaction["balance"] = balance
            transaction["description"] = description
            transaction["value"] = abs(transaction["amount"])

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

        opening_balance = self.client.account.get_balance_at_date(start_date)
        closing_balance = self.client.account.get_balance_at_date(end_date)

        positions = Position.objects.filter(account_id=self.client.account_id)

        holdings_summary = self._get_positions_summary(positions, start_date, end_date)

        transaction_with_balances = self._get_transactions_with_balances(
            self.client.account_id,
            start_date,
            end_date,
            opening_balance=opening_balance,
        )

        security_transactions = self._get_security_transactions(
            self.client.account_id, positions, start_date, end_date
        )

        cash_withdrawal_instruction_info = self._get_withdrawal_transactions(
            self.client.account_id, start_date, end_date
        )

        self.extra_context = {
            "object": self.client,
            "start_date": start_date,
            "end_date": end_date,
            "opening_balance": opening_balance,
            "closing_balance": closing_balance,
            "holdings_summary": holdings_summary.values(),
            "cash_transactions": transaction_with_balances,
            "cash_withdrawal_instruction_info": cash_withdrawal_instruction_info,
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


statement_view_v2 = StatementAPIViewV2.as_view()


class ContractNoteAPIViewV2(IsFICACompliantAPIViewMixin, APIView, ContextMixin):
    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)

    order = None

    def initial(self, request, *args, **kwargs):
        self.order = get_object_or_404(MarketOrder, id=kwargs["order_id"])
        self.client = self.order.account.client

        super().initial(request, *args, **kwargs)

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
        if not request.user.has_perm("registry.view_transaction"):
            if self.client is None:
                # Staff user is not authorised
                self.permission_denied(request)

            if self.order.account.client.id != self.client.id:
                raise SuspiciousOperation(
                    f"{self.client} is requesting a broker note for order ID {self.order.id} "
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


contract_note_view_v2 = ContractNoteAPIViewV2.as_view()


class OutstandingClientDocumentAPIViewV2(IsClientViewMixin, APIView):
    """
    A view to retrieve outstanding client documentation.
    """
    authentication_classes = (TokenAuthentication,)
    permission_classes = (IsAuthenticated,)

    renderer_classes = (JSONRenderer,)

    def get(self, request, uuid, *args, **kwargs):
        client = get_object_or_404(Client, uuid=uuid)
        outstanding_docs = client.juristic_person.get_outstanding_document_types()
        outstanding_docs_list = []
        for val in outstanding_docs:
            outstanding_docs_list.append(val.type)
        return JsonResultResponse(
            True,
            f"Successfully retrieved outstanding client documents",
            {"outstanding_docs": outstanding_docs_list},
        )


outstanding_client_documents_view_v2 = OutstandingClientDocumentAPIViewV2.as_view()


class FicaDocumentAPIViewV2(ModelViewSet):
    """
    A view to enable a client to update their FICA Documents
    """
    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)

    lookup_field = 'type_id'

    queryset = Document.objects.all()

    serializer_class = ClientDocumentSerializerV2

    def list(self, request, uuid, type_id=None, *args, **kwargs):
        if type_id is None:
            client = get_object_or_404(Client, uuid=uuid)
            uploaded_docs, uploaded_docs_status = client.juristic_person.get_uploaded_documents()
            uploaded_docs_list = []
            for doc, status in zip(uploaded_docs, uploaded_docs_status):
                doc_dict = {}
                doc_dict["name"] = doc.type
                doc_dict["status"] = status[0]
                uploaded_docs_list.append(doc_dict)
            return JsonResultResponse(
                True,
                f"Successfully retrieved uploaded client documents",
                {"uploaded_docs": uploaded_docs_list},
            )
        else:
            client = get_object_or_404(Client, uuid=uuid)
            uploaded_docs, uploaded_docs_status = client.juristic_person.get_uploaded_documents()
            type = DocumentType.objects.get(id=type_id)
            uploaded_docs_list = {}
            for doc, status in zip(uploaded_docs, uploaded_docs_status):
                if doc.type == type.type:
                    uploaded_docs_list[doc.type] = status[0]
            return JsonResultResponse(
                True,
                f"Successfully retrieved uploaded client document",
                {"uploaded_docs": uploaded_docs_list},
            )

    def post(self, request, uuid, *args, **kwargs):
        from django.db import models, transaction, connection as db_connection
        from sharekiosk_backend.clients.models import JuristicPersonModel
        client = get_object_or_404(Client, uuid=uuid)
        request.data['status'] = 'N'
        if client.juristic_person_individual:
            request.data['juristic_person_individual'] = client.juristic_person_individual.identifier
        elif client.juristic_person_trust:
            request.data['juristic_person_trust'] = client.juristic_person_trust.trust_number
        elif client.juristic_person_company:
            request.data['juristic_person_company'] = client.juristic_person_company.registration_number
        else:
            pass
        try:
            self.serializer = self.get_serializer(data=request.data)
            self.serializer.is_valid(raise_exception=True)
            # Logic to create mandate approved at timestamp when client uploads client mandate document.
            # This applies to companies and individuals types only
            if request.data["type"] == 'Client mandate':
                if client.juristic_person_individual or client.juristic_person_company:
                    if client.mandate_approved_at is None:
                        data = {"mandate_approved_at": timezone.now(),
                                "mandate_signature_mode": Client.MODE_OF_MANDATE_SIGNATURE_CHOICES.Digital}
                        client_serializer = ClientSerializerV2(client, data=data, partial=True)
                        if client_serializer.is_valid():
                            client_serializer.save()
            self.serializer.save()

            broker = db_connection.tenant

            ctx = {"broker": broker, "client": client}

            if request.data["type"]:
                document_type = request.data["type"]
                ctx["document_type"] = document_type.lower()
            else:
                ctx["document_type"] = ' '

            email_template = "clients/email/new_document_upload_notification"

            ctx["clients_document_url"] = (
                f"{settings.STATIC_URL_PREFIX}"
                f"{reverse('clients:documents_detail', kwargs={'uuid': client.uuid})}"
            )

            users = auth_utils.get_manual_order_approval_required_notification_recipients()
            for user in users:
                user_name = user.get_short_name()
                if user_name == JuristicPersonModel.DEFAULT_NAME:
                    user_name = "team member"
                ctx["user_name"] = user_name
                get_adapter().send_mail(email_template, user.email, ctx)

            return JsonResultResponse(
                True,
                _("New document uploaded successfully!"),
                [self.serializer.data],
            )
        except ValidationError as e:
            return JsonResultResponse(
                False,
                _("Could not upload document."),
                serializers.get_error_details(e.detail),
            )


fica_document_view_v2 = FicaDocumentAPIViewV2.as_view({'get': 'list'})

import abc

from django.http import Http404
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import ValidationError
from rest_framework.generics import (
    RetrieveAPIView,
    get_object_or_404,
    GenericAPIView,
    RetrieveUpdateAPIView,
)
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView
from django.utils.translation import ugettext_lazy as _

from atrade_backend.core import utils
from atrade_backend.core.api import serializers
from atrade_backend.registry.models import Holdings
from .permissions import ClientViewPermission
from .serializers import ClientSerializerV2, ClientSerializerV1, DocumentSerializerV1
from ..models import Client, CashInstruction
from atrade_backend.core.api.permissions import ModelPermissionsWithView
from atrade_backend.core.views import JsonResultResponse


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

        self.perform_create(self.serializer)

    def perform_create(self, serializer):
        serializer.save()

    def post(self, request, *args, **kwargs):
        try:
            self.create(request, *args, **kwargs)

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
    )  # V1 of serializer outputs flattened JSON for Zanibal backwards compatibility.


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

    def get(self, request, account_id, *args, **kwargs):
        client = get_object_or_404(Client, account_id=account_id)
        return JsonResultResponse(
            True,
            f"Successfully retrieved client with account_id '{account_id}'.",
            {"uuid": client.uuid, "account_id": client.account_id, "name": str(client)},
        )


client_name_view_v1 = RetrieveClientNameAPIViewV1.as_view()


class ClientCashPositionAPIViewV1(APIView):
    """
    Retrieve's the client's current cash position (cash available, locked, and total balance).

    Also shows any un-reconciled cash instructions that are waiting on the back-end.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, *args, **kwargs):
        # TODO: Cater for situation where user has more than one clients assigned.
        client = self.request.user.clients.first()

        if client is None:
            # No client assigned to this user
            raise Http404

        registry_holdings = get_object_or_404(
            Holdings, account_id=client.account_id, security_id=Holdings.CASH_ID
        )

        registry_position = {
            "balance": utils.round_decimal(registry_holdings.cash_balance),
            "locked": utils.round_decimal(registry_holdings.locked_cash),
            "available": utils.round_decimal(registry_holdings.available_cash),
        }

        unreconciled_deposits = CashInstruction.objects.unreconciled_deposits(client)
        unreconciled_withdrawals = CashInstruction.objects.unreconciled_withdrawals(client)
        unreconciled_balance = unreconciled_deposits + unreconciled_withdrawals

        backend_position = {
            "unreconciled_deposits": utils.round_decimal(unreconciled_deposits),
            "unreconciled_withdrawals": utils.round_decimal(unreconciled_withdrawals),
            "unreconciled_balance": utils.round_decimal(unreconciled_balance),
        }

        cash_available = registry_holdings.available_cash + unreconciled_withdrawals

        return JsonResultResponse(
            True,
            f"Successfully determined cash position for '{client}'.",
            {
                "client_name": client.get_full_name(),
                "client_id": client.client_id,
                "account_id": client.account_id,
                "cash_available": utils.round_decimal(cash_available),
                "registry": registry_position,
                "backend": backend_position},
        )


client_cash_position_view_v1 = ClientCashPositionAPIViewV1.as_view()

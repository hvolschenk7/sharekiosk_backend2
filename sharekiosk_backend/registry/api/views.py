from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.http import Http404
from django.utils.translation import ugettext_lazy as _
from rest_framework.authentication import TokenAuthentication
from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.renderers import JSONRenderer
from rest_framework.views import APIView

from sharekiosk_backend.clients.models import CashInstruction
from sharekiosk_backend.core import utils

from sharekiosk_backend.core.api.permissions import ModelPermissionsWithView
from sharekiosk_backend.core.api.views import ConnectionStatusAPIViewV2
from sharekiosk_backend.core.views import JsonResultResponse

from .serializers.core import AccountSerializerV2
from .serializers.four_a_x import TransactionSerializer4AX
from ..models import Transaction, Account


class RegistryListView(ListAPIView):
    """
    Retrieves records from the database that have been synced from the registry, and makes them available in JSON
    format. The only requirement in order to use this base class should be to:

    1. Specify the model class
    2. Specify the serializer_class to use for de-serializing the objects from the database.
    3. Provide the name of the field that should be used to look up specific records (defaults to 'account_id').
    """

    permission_classes = (ModelPermissionsWithView,)
    renderer_classes = (JSONRenderer,)

    model = None
    serializer_class = None

    lookup_field = lookup_url_kwarg = "account_id"

    def __init__(self):
        super().__init__()
        if self.model is None:
            raise ImproperlyConfigured("No model provided for this registry list view.")

        if self.serializer_class is None:
            raise ImproperlyConfigured(
                "No serializer class provided for this registry list view."
            )

    def get_queryset(self):
        """
        Gets all objects for which the lookup field equals the provided URL kwarg and applies the django-filter(s)
        provided as part of the query parameters.
        :return: The list of objects that match the lookup_url_kwarg and django-filter filters.
        """
        lookup_url_kwarg = self.lookup_url_kwarg or self.lookup_field
        filter_kwargs = {self.lookup_field: self.kwargs[lookup_url_kwarg]}
        return self.model.objects.filter(**filter_kwargs)

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        if len(queryset) == 0:
            raise Http404(
                f"No matching registry records found for account ID '{kwargs[self.lookup_url_kwarg]}'."
            )

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class AccountsViewV2(RegistryListView):
    """
    Returns all Account objects for the Client with the provided 'id' in JSON format. Uses version 2 of the
    serializer.
    """

    lookup_field = "id"

    model = Account
    serializer_class = AccountSerializerV2


accounts_view_v2 = AccountsViewV2.as_view()


class AccountDetailAPIViewV2(APIView):
    """
    Retrieve's the Client's current Account details (registry and broker cash available, locked, and total balance).

    Also shows any un-reconciled cash instructions that are waiting on the back-end.
    """

    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    def _get_registry_position(self, client):

        if client.account is None:
            registry_balance = registry_locked = registry_available = "0.00"
        else:
            registry_balance = utils.round_decimal(client.account.balance)
            registry_locked = utils.round_decimal(client.account.locked)
            registry_available = utils.round_decimal(client.account.available)

        return {
            "balance": registry_balance,
            "locked": registry_locked,
            "available": registry_available,
        }

    def _get_broker_position(self, client):

        if client.account is None:
            broker_balance = broker_locked = broker_available = "0.00"
        else:
            broker_balance = utils.round_decimal(client.account.broker_balance)
            broker_locked = utils.round_decimal(client.account.broker_locked)
            broker_available = utils.round_decimal(client.account.broker_available)

        return {
            "balance": broker_balance,
            "locked": broker_locked,
            "available": broker_available,
        }

    def _get_cash_movement(self, client):

        unreconciled_deposits = CashInstruction.objects.unreconciled_deposits(
            client.account_id
        )
        unreconciled_withdrawals = CashInstruction.objects.unreconciled_withdrawals(
            client.account_id
        )
        unreconciled_balance = unreconciled_deposits + unreconciled_withdrawals

        return {
            "unreconciled_deposits": utils.round_decimal(unreconciled_deposits),
            "unreconciled_withdrawals": utils.round_decimal(unreconciled_withdrawals),
            "unreconciled_balance": utils.round_decimal(unreconciled_balance),
        }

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

        if not client.juristic_person.fica_compliant:
            return JsonResultResponse(
                False,
                _("Could not retrieve account details for client."),
                [
                    {
                        "code": "client_not_fica_compliant",
                        "detail": self.request.user.username,
                    }
                ],
            )

        return JsonResultResponse(
            True,
            _("Successfully determined cash holdings position for client."),
            {
                "client_name": client.get_full_name(),
                "client_id": client.client_id,
                "account_id": client.account_id,
                "cash_balance": utils.round_decimal(client.cash_balance),
                "cash_available_to_trade": utils.round_decimal(
                    client.cash_available_to_trade
                ),
                "registry": self._get_registry_position(client),
                "broker": self._get_broker_position(client),
                "cash_movement": self._get_cash_movement(client),
            },
        )


account_detail_view_v2 = AccountDetailAPIViewV2.as_view()


class TransactionsAPIViewV2(RegistryListView):
    """
    Returns all transaction objects for the Client with the provided 'account_id' in JSON format. Uses version 2 of the
    serializer.
    """

    model = Transaction
    serializer_class = TransactionSerializer4AX


transactions_view_v2 = TransactionsAPIViewV2.as_view()


class RegistryConnectionStatusAPIViewV2(ConnectionStatusAPIViewV2):
    """
    Returns the last known 4AX registry connection status in JSON format. The host and port information is read
    directly from the Django configuration settings via 'REGISTRY_API_HOST' and 'REGISTRY_API_PORT' respectively.
    """

    host = settings.REGISTRY_API_HOST
    port = int(settings.REGISTRY_API_PORT)


connection_status_view_v2 = RegistryConnectionStatusAPIViewV2.as_view()

from django.conf import settings
from django.http import Http404
from rest_framework.generics import ListAPIView
from rest_framework.response import Response
from rest_framework.renderers import JSONRenderer

from atrade_backend.core.api.permissions import ModelPermissionsWithView
from atrade_backend.core.api.views import ConnectionStatusAPIViewV1

from .serializers import (
    HoldingsSerializerV1,
    TransactionSerializerV1,
    HoldingsSerializerV2,
)
from ..models import Holdings, Transaction


class RegistryListView(ListAPIView):
    """
    Retrieves records from the database that have been synced from the registry, and makes them available in JSON
    format. The only requirement in order to use this base class should be to:

    1. specify the queryset (usually all objects of a specific type that have been synced from the registry before).
    2. specify the serializer_class to use for de-serializing the objects from the database.
    3. provide the name of the field that should be used to look up specific records (defaults to 'account_id').
    """
    permission_classes = (ModelPermissionsWithView,)
    renderer_classes = (JSONRenderer,)

    lookup_field = lookup_url_kwarg = "account_id"

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        account_id_filter = kwargs.get("account_id", None)
        if filter is not None:
            queryset.filter(account_id=account_id_filter)
        if len(queryset) == 0:
            raise Http404(
                f"No registry record found for account ID '{kwargs[self.lookup_url_kwarg]}'."
            )

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class AccountHoldingsViewV1(RegistryListView):
    """
    Returns all holdings objects for the Client with the provided 'account_id' in JSON format. Uses version 1 of the
    serializer.
    """

    queryset = Holdings.objects.all()
    serializer_class = HoldingsSerializerV1


holdings_view_v1 = AccountHoldingsViewV1.as_view()


class AccountHoldingsViewV2(AccountHoldingsViewV1):
    """
    Returns all holdings objects for the Client with the provided 'account_id' in JSON format. Uses version 2 of the
    serializer.
    """

    serializer_class = HoldingsSerializerV2


holdings_view_v2 = AccountHoldingsViewV2.as_view()


class TransactionsViewV1(RegistryListView):
    """
    Returns all transaction objects for the Client with the provided 'account_id' in JSON format. Uses version 1 of the
    serializer.
    """

    queryset = Transaction.objects.all()
    serializer_class = TransactionSerializerV1


transactions_view_v1 = TransactionsViewV1.as_view()


class RegistryConnectionStatusViewV1(ConnectionStatusAPIViewV1):
    """
    Returns the last known 4AX registry connection status in JSON format. The host and port information is read
    directly from the Django configuration settings via 'REGISTRY_API_HOST' and 'REGISTRY_API_PORT' respectively.
    """

    host = settings.REGISTRY_API_HOST
    port = int(settings.REGISTRY_API_PORT)


connection_status_view_v1 = RegistryConnectionStatusViewV1.as_view()

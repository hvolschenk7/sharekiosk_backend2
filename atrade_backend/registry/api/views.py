from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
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

    1. Specify the model class
    2. Specify the serializer_class to use for de-serializing the objects from the database.
    3. Provide the name of the field that should be used to look up specific records (defaults to 'account_id').
    """

    permission_classes = (ModelPermissionsWithView,)
    renderer_classes = (JSONRenderer,)

    model = None
    serializer_class = None

    lookup_field = lookup_url_kwarg = "account_id"
    filterset_fields = ("symbol",)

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


class AccountHoldingsViewV1(RegistryListView):
    """
    Returns all holdings objects for the Client with the provided 'account_id' in JSON format. Uses version 1 of the
    serializer.
    """

    model = Holdings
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

    model = Transaction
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

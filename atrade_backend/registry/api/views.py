from django.conf import settings
from rest_framework.generics import RetrieveAPIView

from ...registry.api.serializers import HoldingsSerializerV1, TransactionSerializerV1
from ...core.api.permissions import ModelPermissionsWithView
from ...registry.models import Holdings, Transaction
from ...core.api.views import ConnectionStatusAPIViewV1


class AccountHoldingsViewV1(RetrieveAPIView):
    permission_classes = (ModelPermissionsWithView,)
    lookup_field = lookup_url_kwarg = "account_id"
    queryset = Holdings.objects.all()

    serializer_class = HoldingsSerializerV1


holdings_view_v1 = AccountHoldingsViewV1.as_view()


class TransactionsViewV1(RetrieveAPIView):
    permission_classes = (ModelPermissionsWithView,)
    lookup_field = lookup_url_kwarg = "account_id"
    queryset = Transaction.objects.all()

    serializer_class = TransactionSerializerV1


transactions_view_v1 = TransactionsViewV1.as_view()


class RegistryConnectionStatusViewV1(ConnectionStatusAPIViewV1):
    host = settings.REGISTRY_API_HOST
    port = int(settings.REGISTRY_API_PORT)


connection_status_view_v1 = RegistryConnectionStatusViewV1.as_view()

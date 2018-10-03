from django.conf import settings
from rest_framework.generics import RetrieveAPIView

from ...registry.api.serializers import HoldingsSerializer
from ...common.api.permissions import ModelPermissions
from ...registry.models import Holdings
from ...common.api.views import ConnectionStatusAPIView


class AccountHoldingsView(RetrieveAPIView):
    permission_classes = (ModelPermissions,)
    lookup_field = lookup_url_kwarg = "account_id"
    queryset = Holdings.objects.all()

    serializer_class = HoldingsSerializer


holdings_view = AccountHoldingsView.as_view()


class RegistryConnectionStatusView(ConnectionStatusAPIView):
    host = settings.REGISTRY_API_HOST
    port = int(settings.REGISTRY_API_PORT)


connection_status_view = RegistryConnectionStatusView.as_view()

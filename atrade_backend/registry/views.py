import coreapi
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView

from ..clients.models import Client
from .api.documents import RegistryDocument
from .api import transports


class AccountHoldingsView(LoginRequiredMixin, PermissionRequiredMixin, APIView):

    permission_required = "clients.view_client"

    def get(self, request, uuid, *args, **kwargs):

        client = get_object_or_404(Client, uuid=uuid)
        api_client = coreapi.Client(transports=[transports.RegistryHTTPTransport()])

        data = api_client.action(
            RegistryDocument(), ["GetHoldings"], params={"Account": client.uuid}
        )
        return JsonResponse(data, safe=False)


holdings_view = AccountHoldingsView.as_view()

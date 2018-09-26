import coreapi
from django.conf import settings
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.http import JsonResponse
from rest_framework.views import APIView

from .api.documents import RegistryDocument
from .api import transports


class AccountHoldingsView(LoginRequiredMixin, PermissionRequiredMixin, APIView):

    permission_required = "clients.view_client"

    def get(self, request, *args, **kwargs):
        auth = coreapi.auth.BasicAuthentication(
            username=settings.REGISTRY_API_USERNAME,
            password=settings.REGISTRY_API_PASSWORD,
        )

        api_client = coreapi.Client(
            transports=[transports.RegistryHTTPTransport(auth=auth)]
        )

        data = api_client.action(
            RegistryDocument(),
            ["GetHoldings"],
            params={
                "Account": "3724631",
            },
        )
        return JsonResponse(data)


holdings_view = AccountHoldingsView.as_view()

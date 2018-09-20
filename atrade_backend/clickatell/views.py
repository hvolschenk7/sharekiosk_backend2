from random import randint

import coreapi
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView

from atrade_backend.comments.models import WorkflowComment
from .api.documents import ClickatellDocument
from ..clickatell.api import transports
from ..clients.models import Client


class BalanceView(LoginRequiredMixin, APIView):

    def get(self, request, *args, **kwargs):
        api_client = coreapi.Client(transports=[transports.ClickatellHTTPTransport()])
        data = api_client.action(
            ClickatellDocument(),
            ["balance"]
        )
        return JsonResponse(data)


balance_view = BalanceView.as_view()


class OTPView(LoginRequiredMixin, APIView):

    def get(self, request, uuid, **kwargs):
        client = get_object_or_404(Client, uuid=uuid)

        otp = randint(1000, 9999)

        api_client = coreapi.Client(transports=[transports.ClickatellHTTPTransport()])
        data = api_client.action(
            ClickatellDocument(),
            ["messages"],
            params={
                "content": f"A-Trade service desk: your one time pin is {otp}",
                "to": [f"{client.juristic_person.contact.cell_phone}"]
            }
        )
        result = f"Sent OTP '{otp}' to {client.juristic_person.contact.cell_phone.as_international}."
        data["result"] = result
        WorkflowComment.log_workflow_comment(request.user, client, result)
        return JsonResponse(data)


otp_view = OTPView.as_view()

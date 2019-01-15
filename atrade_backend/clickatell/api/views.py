from random import randint

import coreapi
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAdminUser
from rest_framework.views import APIView
from django.utils.translation import ugettext_lazy as _

from atrade_backend.core.views import JsonResponseResultMixin
from ...comments.models import WorkflowComment
from ..api.documents import ClickatellDocument
from ..api import transports
from ...clients.models import Client


class BalanceAPIViewV1(JsonResponseResultMixin, APIView):
    permission_classes = (IsAdminUser,)

    def get(self, request, *args, **kwargs):
        api_client = coreapi.Client(transports=[transports.ClickatellHTTPTransport()])
        data = api_client.action(ClickatellDocument(), ["balance"])
        return self.build_response(
            True, _("Successfully retrieved account balance."), data
        )


balance_view_v1 = BalanceAPIViewV1.as_view()


class OTPAPIViewV1(JsonResponseResultMixin, APIView):
    permission_classes = (IsAdminUser,)

    def get(self, request, uuid, **kwargs):
        client = get_object_or_404(Client, uuid=uuid)

        otp = randint(1000, 9999)

        api_client = coreapi.Client(transports=[transports.ClickatellHTTPTransport()])
        data = api_client.action(
            ClickatellDocument(),
            ["messages"],
            params={
                "content": f"A-Trade service desk: your one time pin is {otp}",
                "to": [f"{client.juristic_person.contact.cell_phone}"],
            },
        )
        if data["messages"][0]["accepted"] is True and data["errorCode"] is None:
            success = True
            message = f"Sent OTP '{otp}' to {client.juristic_person.contact.cell_phone.as_international}."
        else:
            success = False
            message = (
                f"Error sending message to {client.juristic_person.contact.cell_phone.as_international}: ({data['errorCode']}) f{data['error']} - "
                f"f{data['errorDescription']}."
            )
        WorkflowComment.log_workflow_comment(request.user, client, message)
        return self.build_response(success, message, data)


otp_view_v1 = OTPAPIViewV1.as_view()

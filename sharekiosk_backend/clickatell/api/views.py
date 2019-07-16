from random import randint

import coreapi
from django.db import connection
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAdminUser
from rest_framework.views import APIView
from django.utils.translation import ugettext_lazy as _

from sharekiosk_backend.clickatell import tasks
from sharekiosk_backend.clickatell.exceptions import MessageSendException
from sharekiosk_backend.core.views import JsonResultResponse
from ..api.documents import ClickatellDocument
from ..api import transports
from ...clients.models import Client


class BalanceAPIViewV1(APIView):
    permission_classes = (IsAdminUser,)

    def get(self, request, *args, **kwargs):
        api_client = coreapi.Client(transports=[transports.ClickatellHTTPTransport()])
        data = api_client.action(ClickatellDocument(), ["balance"])
        return JsonResultResponse(
            True, _("Successfully retrieved account balance."), data
        )


balance_view_v1 = BalanceAPIViewV1.as_view()


class OTPAPIViewV1(APIView):
    permission_classes = (IsAdminUser,)

    def get(self, request, uuid, **kwargs):
        client = get_object_or_404(Client, uuid=uuid)

        otp = randint(1000, 9999)
        data = None
        broker = connection.tenant
        try:
            data = tasks.send_text_message(
                client.id, f"{broker.name} service desk: your one time pin is {otp}"
            )
            success = True
            message = f"Sent OTP '{otp}' to {client.juristic_person.contact.cell_phone.as_international}."

        except MessageSendException as e:
            success = False
            message = str(e)

        return JsonResultResponse(success, message, data)


otp_view_v1 = OTPAPIViewV1.as_view()

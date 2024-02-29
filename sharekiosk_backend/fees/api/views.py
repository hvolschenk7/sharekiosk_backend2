from decimal import Decimal

from rest_framework import status
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import JSONRenderer
from rest_framework.views import APIView
from rest_framework.response import Response
from django.utils.translation import ugettext_lazy as _

from sharekiosk_backend.clients.models import MarketOrder
from sharekiosk_backend.market.models import Security
from sharekiosk_backend.core.views import JsonResultResponse
from sharekiosk_backend.fees import utils

from .serializers import FeeSerializer, WithdrawalFeeSerializer


class GetFeeEstimateAPIViewV2(APIView):
    authentication_classes = (TokenAuthentication,)
    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)
    serializer_class = FeeSerializer

    def get(self, request, *args, **kwargs):
        client = self.request.user.clients.first()
        side = self.request.query_params.get("side", None)
        quantity = self.request.query_params.get("quantity", None)
        security = self.request.query_params.get("security", None)
        price = self.request.query_params.get("price", None)

        if client is None:
            # No client assigned to this user
            return JsonResultResponse(
                False,
                _(
                    "Could not determine calculate fees that would apply for this client."
                ),
                [
                    {
                        "code": "no_clients_assigned_to_user",
                        "detail": self.request.user.username,
                    }
                ],
            )

        data = {
            "side": side,
            "quantity": quantity,
            "security": security,
            "price": price
        }
        serializer_ = FeeSerializer(data=data)
        if serializer_.is_valid():
            securities = Security.objects.values_list("id", flat=True)
            if security not in securities:
                return JsonResultResponse(
                    False,
                    _("Unknown security."),
                    [{"code": "unknown_security", "detail": security}],
                )
            if str(side) not in MarketOrder.SIDE_CHOICES:
                return JsonResultResponse(
                    False,
                    _("Unknown order side."),
                    [{"code": "unknown_side", "detail": side}],
                )

            return JsonResultResponse(
                True,
                "Fees calculated!",
                utils.calc_fee_estimate(quantity, price, side, client.client_group_id, security),
            )
        else:
            return Response(serializer_.errors, status=status.HTTP_400_BAD_REQUEST)


fee_estimate_view_v2 = GetFeeEstimateAPIViewV2.as_view()


class GetWithdrawalFeeAPIViewV2(APIView):
    authentication_classes = (TokenAuthentication,)
    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)
    serializer_class = WithdrawalFeeSerializer

    def get(self, request, *args, **kwargs):
        amount = self.request.query_params.get("amount", None)
        data = {"amount": amount}
        serializer = WithdrawalFeeSerializer(data=data)
        if serializer.is_valid():
            return JsonResultResponse(
                True,
                "Withdrawal Fees calculated!",
                utils.calculate_withdrawal_fee(Decimal(amount)),
            )
        else:
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


withdrawal_fee_view_v2 = GetWithdrawalFeeAPIViewV2.as_view()

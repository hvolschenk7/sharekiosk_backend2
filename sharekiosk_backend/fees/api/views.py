from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import JSONRenderer
from rest_framework.views import APIView
from django.utils.translation import ugettext_lazy as _

from sharekiosk_backend.clients.models import MarketOrder
from sharekiosk_backend.core.views import JsonResultResponse
from sharekiosk_backend.fees import utils


class GetFeeEstimateAPIViewV2(APIView):

    authentication_classes = (TokenAuthentication,)
    permission_classes = (IsAuthenticated,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, quantity, price, side, *args, **kwargs):
        client = self.request.user.clients.first()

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

        if str(side) not in MarketOrder.SIDE_CHOICES:
            return JsonResultResponse(
                False,
                _("Unknown order side."),
                [{"code": "unknown_side", "detail": side}],
            )

        return JsonResultResponse(
            True,
            "Fees calculated!",
            utils.calc_fee_estimate(quantity, price, side, client.client_group_id),
        )


fee_estimate_view_v2 = GetFeeEstimateAPIViewV2.as_view()

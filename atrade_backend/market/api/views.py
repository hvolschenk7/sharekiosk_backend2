from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.renderers import JSONRenderer

from atrade_backend.market.api.serializers import SecuritySerializerV1, MarketDataSerializerV1
from ..models import Security, MarketData


class SecurityListAPIViewV1(ListAPIView):
    """
    Version 1 of the API for retrieving a list of securities.
    """

    permission_classes = (AllowAny,)
    renderer_classes = (JSONRenderer,)

    model = Security
    serializer_class = SecuritySerializerV1

    queryset = Security.objects.all()


security_list_view_v1 = SecurityListAPIViewV1.as_view()


class MarketDataListAPIViewV1(ListAPIView):
    """
    Version 1 of the API for retrieving market data.
    """

    permission_classes = (AllowAny,)
    renderer_classes = (JSONRenderer,)

    model = Security
    serializer_class = MarketDataSerializerV1

    queryset = MarketData.objects.all()
    lookup_field = "id"


market_data_list_view_v1 = MarketDataListAPIViewV1.as_view()

from collections import OrderedDict
from datetime import datetime, timedelta

from rest_framework.generics import ListAPIView, GenericAPIView
from rest_framework.permissions import AllowAny
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response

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


class MarketDataListAPIViewV1(GenericAPIView):
    """
    Version 1 of the API for retrieving market data.

    Automatically fills gaps (i.e. days on which no trades took place) to make charting easier.
    """

    permission_classes = (AllowAny,)
    renderer_classes = (JSONRenderer,)

    model = Security
    serializer_class = MarketDataSerializerV1

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)

        data = serializer.data
        if len(data) == 0:
            # No data available - bail out.
            return Response(data)

        gap_filled_data = []
        prev_entry = data[0]

        for entry in data:
            gap_filled_data += self._gap_fill_dates(prev_entry, datetime.strptime(entry["date"], "%Y-%m-%d"))
            prev_entry = entry
        else:
            gap_filled_data += self._gap_fill_dates(prev_entry, datetime.utcnow())  # Process final entry

        return Response(gap_filled_data)

    def _gap_fill_dates(self, prev_entry, date):
        gap_filled_data = [prev_entry]

        prev_date = datetime.strptime(prev_entry["date"], "%Y-%m-%d")
        date_delta = (date - prev_date).days

        for days in range(1, date_delta):
            # Fill gaps in trading days in order to produce more readable charts.
            gap_fill_entry = OrderedDict(**prev_entry)
            gap_fill_entry["date"] = (prev_date + timedelta(days=days)).strftime("%Y-%m-%d")
            gap_fill_entry["total_volume"] = 0  # No actual trades occurred on gap fill dates
            gap_filled_data.append(gap_fill_entry)

        return gap_filled_data

    def get(self, request, *args, **kwargs):
        self.security_id = kwargs["security_id"]

        return self.list(request, *args, **kwargs)

    def get_queryset(self):
        return MarketData.objects.filter(security__id=self.security_id).order_by("date")


market_data_list_view_v1 = MarketDataListAPIViewV1.as_view()

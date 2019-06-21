from collections import OrderedDict
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP

from rest_framework.exceptions import NotFound
from rest_framework.generics import ListAPIView, GenericAPIView, get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.renderers import JSONRenderer
from django.utils.translation import ugettext_lazy as _
from rest_framework.views import APIView
from wtfix.conf import settings as wtfix_settings
from django.conf import settings

from atrade_backend.core import utils
from atrade_backend.core.api.views import ConnectionStatusAPIViewV1
from atrade_backend.core.views import JsonResultResponse
from atrade_backend.market.api.serializers import (
    SecuritySerializerV1,
    MarketDataSerializerV1,
)
from ..models import (
    Security,
    MarketData,
    generate_entry_type_field_name,
    SecurityTradingStatus,
)


class SecurityListAPIViewV1(ListAPIView):
    """
    Version 1 of the API for retrieving a list of securities.
    """

    permission_classes = (AllowAny,)
    renderer_classes = (JSONRenderer,)

    model = Security
    serializer_class = SecuritySerializerV1

    queryset = Security.objects.all()

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)

        return serializer.data

    def get(self, request, *args, **kwargs):
        security_list = self.list(request, *args, **kwargs)

        if len(security_list) == 0:
            raise NotFound(_("No Security matches the given query."))

        return JsonResultResponse(
            True, f"Found {len(security_list)} securities.", security_list
        )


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

        gap_filled_data = []
        data = serializer.data
        if len(data) == 0:
            # No data available - bail out.
            return gap_filled_data

        prev_entry = data[0]
        gap_filled_data.append(prev_entry)

        for entry in data[1:]:  # First entry already added to list
            gap_filled_data += self._gap_fill_dates(
                prev_entry, datetime.fromtimestamp(int(entry["ts"]) / 1_000).date()
            )
            gap_filled_data.append(entry)
            prev_entry = entry
        else:
            # Ensure that entries continue up to previous day
            today = datetime.utcnow().date()
            gap_filled_data += self._gap_fill_dates(
                prev_entry, today
            )  # Process final entry

        return gap_filled_data

    @classmethod
    def _gap_fill_dates(cls, prev_entry, date):
        gap_filled_data = []

        prev_date = datetime.fromtimestamp(int(prev_entry["ts"]) / 1_000).date()
        date_delta = (date - prev_date).days

        for days in range(1, date_delta):
            # Fill gaps in trading days in order to produce more readable charts.
            gap_fill_entry = OrderedDict(**prev_entry)
            gap_fill_entry["ts"] = (
                int((prev_date + timedelta(days=days)).strftime("%s")) * 1_000
            )
            gap_fill_entry[
                "total_volume"
            ] = 0  # No actual trades occurred on gap fill dates
            gap_filled_data.append(gap_fill_entry)

        return gap_filled_data

    def get(self, request, *args, **kwargs):
        self.security_id = kwargs["security_id"]
        security = get_object_or_404(
            Security, id=self.security_id
        )  # Make sure that security exists before we start

        market_data_list = self.list(request, *args, **kwargs)

        if len(market_data_list) == 0:
            raise NotFound(_("Failed to find any market data for this security."))

        return JsonResultResponse(
            True,
            f"Found {len(market_data_list)} price points for {self.security_id}.",
            (security.symbol, market_data_list),
        )

    def get_queryset(self):
        return MarketData.objects.filter(security__id=self.security_id).order_by("date")


market_data_list_view_v1 = MarketDataListAPIViewV1.as_view()


class SecurityOverviewAPIViewV1(GenericAPIView):
    """
    Version 1 of the API for retrieving security overview information.
    """

    permission_classes = (AllowAny,)
    renderer_classes = (JSONRenderer,)

    model = Security
    lookup_field = "id"
    lookup_url_kwarg = "security_id"

    queryset = Security.objects.all()

    def _calc_todays_change(self, data):
        prev_close_field_name = generate_entry_type_field_name("l")
        last_trade_field_name = generate_entry_type_field_name("2")

        today_change = Decimal(0.00)
        today_change_perc = Decimal(0.00)

        if prev_close_field_name in data and last_trade_field_name in data:
            today_change = (
                data[last_trade_field_name][0] - data[prev_close_field_name][0]
            )
            today_change_perc = (today_change / data[prev_close_field_name][0]) * 100

        data["today_change"] = (utils.round_decimal(today_change),)
        data["today_change_perc"] = (
            utils.round_decimal(today_change_perc, rounding=ROUND_HALF_UP),
        )

    def _get_bids_and_offers(self):
        security = self.get_object()

        return {
            "bids": [
                (bid.price, bid.size) for bid in security.bids if bid.price is not None
            ],
            "offers": [
                (offer.price, offer.size)
                for offer in security.offers
                if offer.price is not None
            ],
        }

    def get(self, request, *args, **kwargs):
        security = self.get_object()

        data = {}
        entry_types = [
            "l",  # Previous close
            "2",  # Last trade
            "7",  # Trading session high
            "8",  # Trading session low
            "B",  # Total volume traded
            "D",  # Best bid
            "F",  # Best offer
            "X",  # 52 week high
            "W",  # 52 week low
        ]

        data["id"] = security.id
        data["symbol"] = security.symbol
        data["sector"] = security.industry_sector
        data["security_desc"] = security.security_desc

        modified = None
        for entry in security.market_data_entries.all():

            if entry.entry_type in entry_types:
                data[generate_entry_type_field_name(entry.entry_type)] = (
                    entry.price,
                    entry.size,
                )

                if modified is None or modified > entry.modified:
                    # Keep most recent modification date
                    modified = entry.modified

        self._calc_todays_change(data)
        data = {**data, **self._get_bids_and_offers()}

        return JsonResultResponse(
            True, f"Session data last updated at {modified}.", data
        )


security_overview_view_v1 = SecurityOverviewAPIViewV1.as_view()


class MarketDataConnectionStatusViewV1(ConnectionStatusAPIViewV1):
    """
    Returns the last known 4AX market data connection status in JSON format. The host and port information is read
    directly from the Django configuration settings via 'HOST' and 'MARKET_DATA_PORT' respectively.
    """

    host = wtfix_settings.MARKET_DATA_SETTINGS["HOST"]
    port = int(wtfix_settings.MARKET_DATA_SETTINGS["PORT"])


market_data_connection_status_view_v1 = MarketDataConnectionStatusViewV1.as_view()


class OrderManagementConnectionStatusViewV1(ConnectionStatusAPIViewV1):
    """
    Returns the last known 4AX order management connection status in JSON format. The host and port information is read
    directly from the Django configuration settings via 'HOST' and 'ORDER_MANAGEMENT_PORT' respectively.
    """

    host = wtfix_settings.ORDER_MANAGEMENT_SETTINGS["HOST"]
    port = int(wtfix_settings.ORDER_MANAGEMENT_SETTINGS["PORT"])


order_management_connection_status_view_v1 = (
    OrderManagementConnectionStatusViewV1.as_view()
)


class MarketStatusViewV1(APIView):

    permission_classes = (AllowAny,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, *args, **kwargs):
        all_statuses = SecurityTradingStatus.objects.all()

        if len(all_statuses) == 0:
            return JsonResultResponse(
                False, "No securities available", {"status": "caution"}
            )

        if all(
            trading_status.status == SecurityTradingStatus.TRADING_STATUS.open
            for trading_status in all_statuses
        ):
            return JsonResultResponse(True, "Market is open!", {"status": "open"})

        elif any(
            trading_status.status == SecurityTradingStatus.TRADING_STATUS.open
            for trading_status in all_statuses
        ):
            return JsonResultResponse(
                True,
                "Some securities are not available!",
                {
                    **{"status": "caution"},
                    **{
                        trading_status.security.name: trading_status.status
                        for trading_status in all_statuses
                        if trading_status.status
                        != SecurityTradingStatus.TRADING_STATUS.open
                    },
                },
            )
        else:
            return JsonResultResponse(
                False,
                f"Trading hours are {settings.MARKET_OPEN} to {settings.MARKET_CLOSE} on weekdays.",
                {"status": "closed"},
            )


market_status_view_v1 = MarketStatusViewV1.as_view()

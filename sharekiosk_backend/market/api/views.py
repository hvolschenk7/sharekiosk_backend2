from decimal import Decimal, ROUND_HALF_UP

from rest_framework.exceptions import NotFound
from rest_framework.generics import ListAPIView, GenericAPIView, get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.renderers import JSONRenderer
from django.utils.translation import ugettext_lazy as _
from rest_framework.views import APIView
from wtfix.conf import settings as wtfix_settings
from django.conf import settings

from sharekiosk_backend.core import utils
from sharekiosk_backend.core.api.views import ConnectionStatusAPIViewV2
from sharekiosk_backend.core.views import JsonResultResponse
from sharekiosk_backend.market.api.serializers import (
    SecuritySerializerV2,
    MarketDataSerializerV2,
)
from ..models import (
    Security,
    MarketData,
    generate_entry_type_field_name,
    SecurityTradingStatus,
)


class SecurityListAPIViewV2(ListAPIView):
    """
    Version 2 of the API for retrieving a list of securities.
    """

    permission_classes = (AllowAny,)
    renderer_classes = (JSONRenderer,)

    model = Security
    serializer_class = SecuritySerializerV2

    queryset = Security.objects.all().exclude(
        trading_status__status=SecurityTradingStatus.TRADING_STATUS.de_listed
    ).exclude(tradable=False)

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset()).order_by("security_desc")
        serializer = self.get_serializer(queryset, many=True)

        return serializer.data

    def get(self, request, *args, **kwargs):
        security_list = self.list(request, *args, **kwargs)

        if len(security_list) == 0:
            raise NotFound(_("No Security matches the given query."))

        return JsonResultResponse(
            True, f"Found {len(security_list)} securities.", security_list
        )


security_list_view_v2 = SecurityListAPIViewV2.as_view()


class MarketDataListAPIViewV2(GenericAPIView):
    """
    Version 2 of the API for retrieving market data.
    """

    permission_classes = (AllowAny,)
    renderer_classes = (JSONRenderer,)

    model = Security
    serializer_class = MarketDataSerializerV2

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)

        return serializer.data

    def get(self, request, *args, **kwargs):
        self.security_id = kwargs["security_id"]

        security = get_object_or_404(
            Security, id=self.security_id
        )  # Make sure that security exists before we start

        market_data_list = self.list(request, *args, **kwargs)

        if len(market_data_list) == 0:
            return JsonResultResponse(
                False, f"No price history available for {security.name}.", None
            )

        return JsonResultResponse(
            True,
            f"Found {len(market_data_list)} price points for {self.security_id}.",
            (security.symbol, market_data_list),
        )

    def get_queryset(self):
        return MarketData.objects.filter(security__id=self.security_id).order_by("date")


market_data_list_view_v2 = MarketDataListAPIViewV2.as_view()


class SecurityOverviewAPIViewV2(GenericAPIView):
    """
    Version 2 of the API for retrieving security overview information.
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


security_overview_view_v2 = SecurityOverviewAPIViewV2.as_view()


class MarketDataConnectionStatusAPIViewV2(ConnectionStatusAPIViewV2):
    """
    Returns the last known 4AX market data connection status in JSON format. The host and port information is read
    directly from the Django configuration settings via 'HOST' and 'MARKET_DATA_PORT' respectively.
    """

    host = wtfix_settings.MARKET_DATA_SETTINGS["HOST"]
    port = int(wtfix_settings.MARKET_DATA_SETTINGS["PORT"])


market_data_connection_status_view_v2 = MarketDataConnectionStatusAPIViewV2.as_view()


class OrderManagementConnectionStatusAPIViewV2(ConnectionStatusAPIViewV2):
    """
    Returns the last known 4AX order management connection status in JSON format. The host and port information is read
    directly from the Django configuration settings via 'HOST' and 'ORDER_MANAGEMENT_PORT' respectively.
    """

    host = wtfix_settings.ORDER_MANAGEMENT_SETTINGS["HOST"]
    port = int(wtfix_settings.ORDER_MANAGEMENT_SETTINGS["PORT"])


order_management_connection_status_view_v2 = (
    OrderManagementConnectionStatusAPIViewV2.as_view()
)


class MarketStatusAPIViewV2(APIView):

    permission_classes = (AllowAny,)
    renderer_classes = (JSONRenderer,)

    def get(self, request, *args, **kwargs):
        all_statuses = SecurityTradingStatus.objects.all().exclude(
            status=SecurityTradingStatus.TRADING_STATUS.de_listed
        )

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


market_status_view_v2 = MarketStatusAPIViewV2.as_view()

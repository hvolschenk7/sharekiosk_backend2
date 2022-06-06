from datetime import datetime

import pytz
from django.utils.timezone import get_current_timezone
from rest_framework import serializers

from sharekiosk_backend.market import models


class SecuritySerializerV2(serializers.ModelSerializer):
    class Meta:
        model = models.Security
        fields = ("id", "symbol", "security_desc", "tradable")


class TimestampField(serializers.Field):
    def to_representation(self, value):
        dt = datetime.combine(
            value, datetime.min.time(), pytz.timezone("UTC")
        )  # Get date as UTC

        dt = get_current_timezone().normalize(dt)  # Convert to local time

        return int(dt.strftime("%s")) * 1_000


class CentsToRandField(serializers.Field):
    def to_representation(self, value):
        return float(value / 100)


class IntegerField(serializers.Field):
    def to_representation(self, value):
        return int(value)


class MarketDataSerializerV2(serializers.ModelSerializer):
    """
    Convert Fields to the JSON equivalents that we will need on the front-end.

    This will avoid having to do further (expensive) type casting in JavaScript later on.

    """

    ts = TimestampField(source="date")
    close = CentsToRandField(source="closing_price")
    volume = IntegerField(source="total_volume")

    class Meta:
        model = models.MarketData
        fields = ("ts", "close", "volume")

from rest_framework import serializers

from atrade_backend.market import models


class SecuritySerializerV1(serializers.ModelSerializer):
    class Meta:
        model = models.Security
        fields = ("id", "symbol", "security_desc")


class TimestampField(serializers.Field):
    def to_representation(self, value):
        return int(value.strftime("%s")) * 1_000


class CentsToRandField(serializers.Field):
    def to_representation(self, value):
        return float(value / 100)


class IntegerField(serializers.Field):
    def to_representation(self, value):
        return int(value)


class MarketDataSerializerV1(serializers.ModelSerializer):
    """
    Convert Fields to the JSON equivalents that we will need on the front-end.

    This will avoid having to do further (expensive) type casting in JavaScript later on.

    """

    ts = TimestampField(source="date")
    open = CentsToRandField(source="opening_price")
    close = CentsToRandField(source="closing_price")
    high = CentsToRandField(source="high_price")
    low = CentsToRandField(source="low_price")
    volume = IntegerField(source="total_volume")
    value = CentsToRandField(source="total_value")

    class Meta:
        model = models.MarketData
        fields = ("ts", "open", "close", "high", "low", "volume", "value")

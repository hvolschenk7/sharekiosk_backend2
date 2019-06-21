from rest_framework import serializers

from atrade_backend.market import models


class SecuritySerializerV1(serializers.ModelSerializer):
    class Meta:
        model = models.Security
        fields = ("id", "symbol", "security_desc")


class TimestampField(serializers.Field):
    def to_representation(self, value):
        return int(value.strftime("%s")) * 1_000


class CentsToRandsField(serializers.Field):
    def to_representation(self, value):
        return value / 100


class MarketDataSerializerV1(serializers.ModelSerializer):
    ts = TimestampField(source="date")
    open = CentsToRandsField(source="opening_price")
    close = CentsToRandsField(source="closing_price")
    high = CentsToRandsField(source="high_price")
    low = CentsToRandsField(source="low_price")

    class Meta:
        model = models.MarketData
        fields = ("ts", "open", "close", "high", "low", "total_volume", "total_value")

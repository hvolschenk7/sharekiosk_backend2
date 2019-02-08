from rest_framework import serializers

from atrade_backend.market import models


class SecuritySerializerV1(serializers.ModelSerializer):
    class Meta:
        model = models.Security
        fields = ("id", "name", "security_desc", "symbol")


class MarketDataSerializerV1(serializers.ModelSerializer):
    class Meta:
        model = models.MarketData
        fields = (
            "date",
            "opening_price",
            "closing_price",
            "high_price",
            "low_price",
            "total_volume",
            "total_value",
        )

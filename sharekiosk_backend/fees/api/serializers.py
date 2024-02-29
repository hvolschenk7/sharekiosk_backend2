from decimal import Decimal

from rest_framework import serializers


class FeeSerializer(serializers.Serializer):
    side = serializers.IntegerField(required=True)
    quantity = serializers.IntegerField(required=True)
    price = serializers.FloatField(required=True)
    security = serializers.CharField(required=True, max_length=255)


class WithdrawalFeeSerializer(serializers.Serializer):
    amount = serializers.DecimalField(required=True, max_digits=18, decimal_places=2, min_value=Decimal('0.00'))

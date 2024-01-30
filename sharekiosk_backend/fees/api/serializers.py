from rest_framework import serializers


class FeeSerializer(serializers.Serializer):
    side = serializers.IntegerField(required=True)
    quantity = serializers.IntegerField(required=True)
    price = serializers.FloatField(required=True)
    security = serializers.CharField(required=True, max_length=255)


class WithdrawalFeeSerializer(serializers.Serializer):
    amount = serializers.IntegerField(required=True)

    @staticmethod
    def validate_amount(value):
        if int(value) < 0:
            raise serializers.ValidationError("Amount must be greater than or equal to 0")
        return value

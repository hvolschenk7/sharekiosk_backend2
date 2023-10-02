from rest_framework import serializers


class FeeSerializer(serializers.Serializer):
    side = serializers.IntegerField(required=True)
    quantity = serializers.IntegerField(required=True)
    price = serializers.FloatField(required=True)
    security = serializers.CharField(required=True, max_length=255)

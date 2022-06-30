from rest_framework import serializers
from sharekiosk_backend.encumbrances.models import Encumbrance
from sharekiosk_backend.registry.models import Account


class EncumbranceSerializer(serializers.ModelSerializer):

    """
    Emcumbrance Model Serializer
    """

    class Meta:
        model = Encumbrance
        fields = (
            "id",
            "account",
            "security_id",
            "registry_id",
            "symbol",
            "quantity",
            "date_from",
            "date_to",
            "sessionary_details",
            "sessionary_phone",
            "status",
            "last_update_time",
            "symbol",
            "created_ts",
            "updated_ts",
        )
        extra_kwargs = {
            "id": {"read_only": True},
            "created": {"read_only": True},
            "modified": {"read_only": True},
        }


class EncumbranceReadSerializer(serializers.Serializer):

    """
    Encumbrance Read Serializer
    """
    account = serializers.CharField()
    security_id = serializers.CharField()
    registry_id = serializers.IntegerField()
    symbol = serializers.CharField()
    quantity = serializers.IntegerField()
    status = serializers.IntegerField()
    last_update_time = serializers.DateTimeField()


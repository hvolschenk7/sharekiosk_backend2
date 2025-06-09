from rest_framework import serializers


from sharekiosk_backend.auth.utils import get_system_user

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
            "created_ts",
            "updated_ts",
        )
        extra_kwargs = {
            "id": {"read_only": True},
            "created": {"read_only": True},
            "modified": {"read_only": True},
        }

    def create(self, validated_data): # Ensure the object history contains the user object.
        instance = self.Meta.model(**validated_data)
        if self._executed_from_task():
            instance._history_user = get_system_user()
            instance._change_reason = f"Encumbrance created from task get_encumbrances"
            instance.save()
        return instance

    def update(self, instance, validated_data):
        if self._executed_from_task():
            instance._history_user = get_system_user()
            instance._change_reason = f"Encumbrance updated from task get_encumbrances"
        return super().update(instance, validated_data)

    def _executed_from_task(self):
        executed_from_task = self.context.get("system_modified", False)
        return executed_from_task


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


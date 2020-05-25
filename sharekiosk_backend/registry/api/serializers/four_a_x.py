

from decimal import Decimal
from rest_framework import serializers

from sharekiosk_backend.registry.models import Holdings
from sharekiosk_backend.core.api.serializers import (
    FlatJSONSerializer,
    DeleteNoneSerializerMixin,
    MappedFieldsSerializerMixin,
)


class HoldingsSerializer4AX(MappedFieldsSerializerMixin, serializers.ModelSerializer, DeleteNoneSerializerMixin):
    """
    Serializer for converting holdings information received from the 4AX registry to the internal 'Holdings' model
    format.
    """

    class Meta:
        model = Holdings
        fields = (
            "account_id",
            "available_cash",
            "available_security",
            "average_price",
            "broker_id",
            "client_id",
            "last_update_time",
            "locked_cash",
            "locked_security",
            "registry_security_id",
            "security_balance",
            "symbol",
            "value",
        )

        field_mappings = {
            "available_security": "available_qty",
            "broker_id": "firm_id",
            "client_id": "security_holder_id",
            "last_update_time": "update_ts",
            "locked_security": "locked_qty",
            "registry_security_id": "security_id",
            "security_balance": "qty",
        }

    def _to_internal_value_pre(self, data):
        ret = {**data}

        # The values sent by the registry have far too many decimal places
        # There may be a better place to do this?
        decimal_keys = [
            "cash_balance",
            "available_cash",
            "locked_cash",
            "security_balance",
            "available_security",
            "locked_security",
            "average_price"
        ]

        for key in decimal_keys:
            if key in ret:
                ret[key] = Decimal(ret[key]).quantize(6)

        return super()._to_internal_value_pre(ret)

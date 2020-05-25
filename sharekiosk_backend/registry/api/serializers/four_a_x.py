from decimal import Decimal
from rest_framework import serializers

from sharekiosk_backend.core import utils
from sharekiosk_backend.registry.models import Account, Position, Transaction
from sharekiosk_backend.core.api.serializers import (
    DeleteNoneSerializerMixin,
    MappedFieldsSerializerMixin,
)


class AccountSerializer4AX(
    DeleteNoneSerializerMixin, MappedFieldsSerializerMixin, serializers.ModelSerializer
):
    """
    Serializer for converting account information received from the 4AX registry to the internal 'Account' model
    format.
    """

    class Meta:
        model = Account
        fields = (
            "account_id",
            "client_id",
            "broker_id",
            "balance",
            "available",
            "locked",
            "last_update_time",
            "status",
        )

        field_mappings = {
            "account_id": "id",
            "broker_id": "firm_id",
            "client_id": "security_holder_id",
            "available": "available_cash",
            "locked": "locked_cash",
            "last_update_time": "update_ts",
        }

    def _to_internal_value_pre(self, data):
        ret = {**data}

        # The values sent by the registry have far too many decimal places
        # There may be a better place to do this?
        decimal_keys = ["balance", "available_cash", "locked_cash"]

        for check_key in (key for key in ret.keys() if key in decimal_keys):
            ret[check_key] = utils.round_decimal(Decimal(ret[check_key]), decimals=6)

        return super()._to_internal_value_pre(ret)


class PositionSerializer4AX(
    DeleteNoneSerializerMixin, MappedFieldsSerializerMixin, serializers.ModelSerializer
):
    """
    Serializer for converting position information received from the 4AX registry to the internal 'Position' model
    format.
    """

    class Meta:
        model = Position
        fields = (
            "account_id",
            "client_id",
            "broker_id",
            "balance",
            "available",
            "locked",
            "symbol",
            "security_id",
            "value",
            "avg_price",
            "last_update_time",
        )

        field_mappings = {
            "broker_id": "firm_id",
            "client_id": "security_holder_id",
            "balance": "qty",
            "available": "available_qty",
            "locked": "locked_qty",
            "avg_price": "average_price",
            "last_update_time": "update_ts",
        }

    def _to_internal_value_pre(self, data):
        ret = {**data}

        # The values sent by the registry have far too many decimal places
        # There may be a better place to do this?
        decimal_keys = ["balance", "available_qty", "locked_qty", "average_price"]

        for check_key in (key for key in ret.keys() if key in decimal_keys):
            ret[check_key] = utils.round_decimal(Decimal(ret[check_key]), decimals=6)

        return super()._to_internal_value_pre(ret)


class TransactionSerializer4AX(MappedFieldsSerializerMixin, serializers.ModelSerializer):
    """
    Serializer for converting transaction information received from the 4AX registry to the internal 'Transaction' model
    format.
    """

    class Meta:
        model = Transaction
        fields = (
            "account_id",
            "amount",
            "broker_id",
            "client_id",
            "broker_rep_id",
            "date",
            "price",
            "quantity",
            "registry_id",
            "registry_security_id",
            "symbol",
            "trade_id",
            "transaction_subtype",
            "transaction_type",
        )

        field_mappings = {
            "broker_id": "firm_id",
            "broker_rep_id": "trader_id",
            "client_id": "security_holder_id",
            "date": "transaction_date",
            "quantity": "qty",
            "registry_id": "id",
            "registry_security_id": "security_id",
            "transaction_subtype": "sub_type",
            "transaction_type": "type",
        }

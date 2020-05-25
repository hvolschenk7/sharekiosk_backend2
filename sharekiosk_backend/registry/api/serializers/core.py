
from rest_framework import serializers

from sharekiosk_backend.registry.models import Holdings, Transaction

class HoldingsSerializerV2(serializers.ModelSerializer):
    """
    Version 2 of the Holdings serializer - outputs JSON in the same format as stored internally in for the 'Holdings'
    model.
    """

    class Meta:
        model = Holdings
        fields = (
            "client_id",
            "account_id",
            "broker_id",
            "last_update_time",
            "status",
            "cash_balance",
            "available_cash",
            "locked_cash",
            "registry_security_id",
            "symbol",
            "security_balance",
            "available_security",
            "locked_security",
        )


class TransactionSerializerV2(serializers.ModelSerializer):
    """
    Serializer for converting transaction information received from the 4AX registry to the internal 'Transaction' model
    format.
    """

    class Meta:
        model = Transaction
        fields = (
            "client_id",
            "account_id",
            "broker_id",
            "broker_rep_id",
            "last_update_time",
            "registry_security_id",
            "symbol",
            "transaction_type",
            "reporting_code",
            "description",
            "date",
            "quantity",  # Typo in registry API.
            "price",
            "trade_id",
        )

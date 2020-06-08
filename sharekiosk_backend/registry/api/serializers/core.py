from rest_framework import serializers
from sharekiosk_backend.core.api.serializers import (
    BrokerValidationSerializerMixin,
    ClientValidationSerializerMixin,
)
from sharekiosk_backend.registry.models import Transaction, Account


class AccountSerializerV2(
    ClientValidationSerializerMixin,
    BrokerValidationSerializerMixin,
    serializers.ModelSerializer,
):
    """
    Version 2 of the account serializer - outputs JSON in the same format as stored internally for the 'Account'
    model.
    """

    class Meta:
        model = Account
        fields = (
            "id",
            "client",
            "broker_id",
            "balance",
            "available",
            "locked",
            "last_update_time",
            "status",
        )


class TransactionSerializerV2(
    BrokerValidationSerializerMixin, serializers.ModelSerializer,
):
    """
    Version 2 of the transaction serializer - outputs JSON in the same format as stored internally for the 'Transaction'
    model.
    """

    class Meta:
        model = Transaction
        fields = (
            "account",
            "registry_id",
            "broker_id",
            "broker_rep_id",
            "last_update_time",
            "security_id",
            "symbol",
            "type",
            "reporting_code",
            "description",
            "date",
            "quantity",
            "price",
            "trade_id",
        )

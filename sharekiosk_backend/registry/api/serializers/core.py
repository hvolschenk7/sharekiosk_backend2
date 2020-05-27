from rest_framework import serializers

from sharekiosk_backend.registry.models import Transaction, Account


class AccountSerializerV2(serializers.ModelSerializer):
    """
    Version 2 of the account serializer - outputs JSON in the same format as stored internally for the 'Account'
    model.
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


class TransactionSerializerV2(serializers.ModelSerializer):
    """
    Version 2 of the Holdings serializer - outputs JSON in the same format as stored internally for the 'Transaction'
    model.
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
            "quantity",
            "price",
            "trade_id",
        )

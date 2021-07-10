from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from sharekiosk_backend.core.api.serializers import BrokerValidationSerializerMixin
from sharekiosk_backend.registry.models import Transaction, Account


class AccountSerializerV2(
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

    def validate(self, attrs):
        attrs = super().validate(attrs)

        if self.instance:
            client_id = self.instance.client_id

            try:
                if client_id != self.initial_data["client"]:
                    # Don't allow changing the Client via serialization
                    raise ValidationError(
                        detail={
                            "client": f"Client with ID '{self.initial_data['client']}' "
                            f"in message does not match ID '{client_id}' of the Client that is currently linked "
                            f"to this record in the database."
                        },
                        code="client_mismatch",
                    )
            except KeyError:
                # 'broker' not provided - ignore
                pass

        return attrs


class TransactionSerializerV2(
    BrokerValidationSerializerMixin,
    serializers.ModelSerializer,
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
            "subtype",
            "reporting_code",
            "description",
            "date",
            "quantity",
            "price",
            "trade_id",
        )

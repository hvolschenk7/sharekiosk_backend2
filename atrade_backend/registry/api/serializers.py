from rest_framework import serializers

from atrade_backend.core.api.serializers import UpdateOrCreateSerializer
from atrade_backend.registry.utils import get_date_from_registry_date_string
from ...registry.models import Holdings, Transaction


class HoldingsSerializerV1(UpdateOrCreateSerializer):
    """
    Serializer for converting holdings information received from the 4AX registry to the internal 'Holdings' model
    format.
    """

    ClientID = serializers.CharField(source="client_id")
    Account = serializers.CharField(source="account_id")
    BrokerID = serializers.CharField(source="broker_id")

    LastUpdateTime = serializers.CharField(source="last_update_time")
    Status = serializers.ChoiceField(source="status", choices=Holdings.STATUS_CHOICES)

    CashBalance = serializers.DecimalField(
        source="cash_balance", decimal_places=2, max_digits=18
    )
    AvailableCash = serializers.DecimalField(
        source="available_cash", decimal_places=2, max_digits=18
    )
    LockedCash = serializers.DecimalField(
        source="locked_cash", decimal_places=2, max_digits=18
    )

    SecurityID = serializers.CharField(source="security_id")
    Symbol = serializers.CharField(source="symbol")

    TotalSecurityBalance = serializers.DecimalField(
        source="security_balance", decimal_places=2, max_digits=18
    )
    AvailableSecuirtyBalance = serializers.DecimalField(
        source="available_security", decimal_places=2, max_digits=18
    )
    LockedSecurityBalance = serializers.DecimalField(
        source="locked_security", decimal_places=2, max_digits=18
    )

    class Meta:
        model = Holdings
        fields = (
            "ClientID",
            "Account",
            "BrokerID",
            "LastUpdateTime",
            "Status",
            "CashBalance",
            "AvailableCash",
            "LockedCash",
            "SecurityID",
            "Symbol",
            "TotalSecurityBalance",
            "AvailableSecuirtyBalance",  # Typo in registry API.
            "LockedSecurityBalance",
        )

    def validate_LastUpdateTime(self, value):
        return get_date_from_registry_date_string(value)


class HoldingsSerializerV2(UpdateOrCreateSerializer):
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
            "security_id",
            "symbol",
            "security_balance",
            "available_security",
            "locked_security",
        )


class TransactionSerializerV1(UpdateOrCreateSerializer):
    """
    Serializer for converting transaction information received from the 4AX registry to the internal 'Transaction' model
    format.
    """

    ClientID = serializers.CharField(source="client_id")
    Account = serializers.CharField(source="account_id")
    BrokerID = serializers.CharField(source="broker_id")
    BrokerRepID = serializers.CharField(source="broker_rep_id", allow_blank=True)

    LastUpdateTime = serializers.CharField(source="last_update_time")

    SecurityID = serializers.CharField(source="security_id")
    Symbol = serializers.CharField(source="symbol")

    TransactionTypeID = serializers.ChoiceField(
        source="transaction_type", choices=Transaction.TYPE_CHOICES
    )
    ReportingCode = serializers.ChoiceField(
        source="reporting_code", choices=Transaction.REPORTING_CODE_CHOICES
    )

    TransactionDescription = serializers.CharField(source="description")
    TransactionDate = serializers.CharField(source="date")
    TransactionQunatity = serializers.DecimalField(
        source="quantity", decimal_places=6, max_digits=18
    )
    TransactionPrice = serializers.DecimalField(
        source="price", decimal_places=6, max_digits=18
    )
    TradeID = serializers.CharField(source="trade_id")

    class Meta:
        model = Transaction
        fields = (
            "ClientID",
            "Account",
            "BrokerID",
            "BrokerRepID",
            "LastUpdateTime",
            "SecurityID",
            "Symbol",
            "TransactionTypeID",
            "ReportingCode",
            "TransactionDescription",
            "TransactionDate",
            "TransactionQunatity",  # Typo in registry API.
            "TransactionPrice",
            "TradeID",
        )

    def validate_LastUpdateTime(self, value):
        return get_date_from_registry_date_string(value)

    def validate_TransactionDate(self, value):
        return get_date_from_registry_date_string(value)

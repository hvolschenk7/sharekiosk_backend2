from sharekiosk_backend.core.api.serializers import (
    UpdateOrCreateSerializer,
    MappedFieldsSerializerMixin,
)
from sharekiosk_backend.registry.utils import get_datetime_from_registry_date_string
from ...registry.models import Holdings, Transaction


class HoldingsSerializerV1(MappedFieldsSerializerMixin, UpdateOrCreateSerializer):
    """
    Serializer for converting holdings information received from the 4AX registry to the internal 'Holdings' model
    format.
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

        field_mappings = {
            "client_id": "ClientID",
            "account_id": "Account",
            "broker_id": "BrokerID",
            "last_update_time": "LastUpdateTime",
            "status": "Status",
            "cash_balance": "CashBalance",
            "available_cash": "AvailableCash",
            "locked_cash": "LockedCash",
            "registry_security_id": "SecurityID",
            "symbol": "Symbol",
            "security_balance": "TotalSecurityBalance",
            "available_security": "AvailableSecuirtyBalance",  # Typo in registry API.
            "locked_security": "LockedSecurityBalance",
        }

    def _to_internal_value_pre(self, data):
        ret = {**data}
        ret["LastUpdateTime"] = get_datetime_from_registry_date_string(
            ret["LastUpdateTime"]
        )

        return super()._to_internal_value_pre(ret)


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
            "registry_security_id",
            "symbol",
            "security_balance",
            "available_security",
            "locked_security",
        )


class TransactionSerializerV1(MappedFieldsSerializerMixin, UpdateOrCreateSerializer):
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

        field_mappings = {
            "client_id": "ClientID",
            "account_id": "Account",
            "broker_id": "BrokerID",
            "broker_rep_id": "BrokerRepID",
            "last_update_time": "LastUpdateTime",
            "registry_security_id": "SecurityID",
            "symbol": "Symbol",
            "transaction_type": "TransactionTypeID",
            "reporting_code": "ReportingCode",
            "description": "TransactionDescription",
            "date": "TransactionDate",
            "quantity": "TransactionQunatity",  # Typo in registry API.
            "price": "TransactionPrice",
            "trade_id": "TradeID",
        }

    def _to_internal_value_pre(self, data):
        ret = {**data}
        ret["LastUpdateTime"] = get_datetime_from_registry_date_string(
            ret["LastUpdateTime"]
        )
        ret["TransactionDate"] = get_datetime_from_registry_date_string(
            ret["TransactionDate"]
        )

        return super()._to_internal_value_pre(ret)

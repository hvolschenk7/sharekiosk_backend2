from decimal import Decimal

from django.core.validators import EMPTY_VALUES
from rest_framework import serializers

from sharekiosk_backend.auth.utils import get_system_user
from sharekiosk_backend.clients.models import Client
from sharekiosk_backend.core import utils
from sharekiosk_backend.registry.models import Account, Position, Transaction
from sharekiosk_backend.core.api.serializers import (
    DeleteNoneSerializerMixin,
    MappedFieldsSerializerMixin,
    BrokerValidationSerializerMixin,
)

from rest_framework.exceptions import ValidationError as DRFValidationError


class AccountSerializer4AX(
    BrokerValidationSerializerMixin,
    DeleteNoneSerializerMixin,
    MappedFieldsSerializerMixin,
    serializers.ModelSerializer,
):
    """
    Serializer for converting account information received from the 4AX registry to the internal 'Account' model
    format.
    """

    class Meta:
        model = Account
        fields = (
            "id",
            "client",
            "balance",
            "available",
            "locked",
            "last_update_time",
            "status",
        )

        field_mappings = {
            "broker": "firm_id",  # Used by BrokerValidationSerializerMixin
            "client": "security_holder_id",
            "available": "available_cash",
            "locked": "locked_cash",
            "last_update_time": "update_ts",
        }

    def _to_internal_value_pre(self, data):
        ret = {**data}

        # The values sent by the registry have far too many decimal places
        decimal_keys = ["balance", "available_cash", "locked_cash"]

        for check_key in (key for key in ret.keys() if key in decimal_keys):
            ret[check_key] = utils.round_decimal(Decimal(ret[check_key]), decimals=2)

        # Convert security_holder_id to Client.id
        try:
            ret["security_holder_id"] = Client.objects.values_list("id", flat=True).get(
                client_id=ret["security_holder_id"]
            )
        except Client.DoesNotExist:
            raise DRFValidationError(
                detail={
                    "security_holder_id": f"Client with client_id '{ret['security_holder_id']}' does not exist!"
                },
                code="client_does_not_exist",
            )

        return super()._to_internal_value_pre(ret)

    def validate(self, attrs):
        attrs = super().validate(attrs)

        if self.instance:
            client_id = self.instance.client.client_id

            try:
                if client_id != self.initial_data["security_holder_id"]:
                    # Don't allow changing the Client via serialization
                    raise DRFValidationError(
                        detail={
                            "security_holder_id": f"Client with ID '{self.initial_data['security_holder_id']}' "
                            f"in message does not match ID '{client_id}' of the Client that is currently linked "
                            f"to this record in the database."
                        },
                        code="client_mismatch",
                    )
            except KeyError:
                # 'broker' not provided - ignore
                pass

        return attrs

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        # Convert from Client.id to Client.client_id
        ret["security_holder_id"] = instance.client.client_id

        return ret

    def create(self, validated_data): # Ensure the object history contains the user object.
        instance = self.Meta.model(**validated_data)
        if self._executed_from_task():
            instance._history_user = get_system_user()
            instance._change_reason = f"Account created from task get_accounts"
            instance.save()
        return instance

    def update(self, instance, validated_data):
        if self._executed_from_task():
            instance._history_user = get_system_user()
            instance._change_reason = f"Account updated from task get_accounts"
        return super().update(instance, validated_data)

    def _executed_from_task(self):
        executed_from_task = self.context.get("system_modified", False)
        return executed_from_task


class PositionSerializer4AX(
    BrokerValidationSerializerMixin,
    DeleteNoneSerializerMixin,
    MappedFieldsSerializerMixin,
    serializers.ModelSerializer,
):
    """
    Serializer for converting position information received from the 4AX registry to the internal 'Position' model
    format.
    """

    class Meta:
        model = Position
        fields = (
            "account",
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
            "broker": "firm_id",  # Used by BrokerValidationSerializerMixin
            "account": "account_id",
            "balance": "qty",
            "available": "available_qty",
            "locked": "locked_qty",
            "avg_price": "average_price",
            "last_update_time": "update_ts",
        }

    def _to_internal_value_pre(self, data):
        ret = {**data}

        # The values sent by the registry have far too many decimal places
        decimal_keys = ["balance", "available_qty", "locked_qty"]

        for check_key in (key for key in ret.keys() if key in decimal_keys):
            ret[check_key] = utils.round_decimal(Decimal(ret[check_key]), decimals=0)

        ret["average_price"] = utils.round_decimal(Decimal(ret["average_price"]), decimals=2)

        if "average_price" not in ret and ret["value"] == 0:
            # Can probably use `0` as a safe default here.
            # See: https://github.com/a-trade-brokerage/sharekiosk_backend/issues/297
            ret["average_price"] = 0

        return super()._to_internal_value_pre(ret)

    def validate(self, attrs):
        attrs = super().validate(attrs)

        if (
            self.instance
            and self.instance.account.client.client_id
            != self.initial_data["security_holder_id"]
        ):
            # Ensure that the juristic person that this Position is for cannot be changed.
            raise DRFValidationError(
                detail={
                    "client": f"client_id '{self.initial_data['security_holder_id']}' in message does not match "
                    f"client_id '{self.instance.account.client.client_id}' that is assigned to this position in the "
                    f"database."
                },
                code="client_mismatch",
            )

        return attrs

    def create(self, validated_data): # Ensure the object history contains the user object.
        instance = self.Meta.model(**validated_data)
        if self._executed_from_task():
            instance._history_user = get_system_user()
            instance._change_reason = f"Position created from task get_positions"
            instance.save()
        return instance

    def update(self, instance, validated_data):
        if self._executed_from_task():
            instance._history_user = get_system_user()
            instance._change_reason = f"Position updated from task get_positions"
        return super().update(instance, validated_data)

    def _executed_from_task(self):
        executed_from_task = self.context.get("system_modified", False)
        return executed_from_task


class TransactionSerializer4AX(
    BrokerValidationSerializerMixin,
    MappedFieldsSerializerMixin,
    serializers.ModelSerializer,
):
    """
    Serializer for converting transaction information received from the 4AX registry to the internal 'Transaction' model
    format.
    """

    class Meta:
        model = Transaction
        fields = (
            "account",
            "registry_id",
            "broker_rep_id",
            "security_id",
            "symbol",
            "date",
            "quantity",
            "price",
            "trade_id",
            "type",
            "subtype",
            "amount",
        )

        field_mappings = {
            "broker": "firm_id",  # Used by BrokerValidationSerializerMixin
            "account": "account_id",
            "registry_id": "id",
            "broker_rep_id": "trader_id",
            "date": "updated_at",
            "quantity": "qty",
            "subtype": "sub_type",
        }

    def _to_internal_value_pre(self, data):
        ret = {**data}

        if ret.get("trade_id", None) in EMPTY_VALUES:
            # Fall back to using a CashInstruction ID
            try:
                ret["trade_id"] = ret.pop("account_transfer_id")
            except KeyError:
                # Many transaction types provide neither of these two fields - ok.
                pass

        try:
            ret["price"] = utils.round_decimal(Decimal(str(ret["price"])))
        except KeyError:
            # Price not provided - ignore
            pass

        # TODO: Remove deriving of amount from quantity and price when registry always provides this value
        if ret["type"] in Transaction.SHARE_RELATED_TYPES and not ret.get(
            "amount", None
        ):
            # The registry does not provide the calculated `amount` value for share transfers / deposits
            try:
                ret["amount"] = utils.round_decimal(
                    Decimal(str(ret["qty"])) * Decimal(str(ret["price"]))
                )
            except KeyError:
                # TODO: Make Transaction.amount an optional field?
                # Not enough detail provided to calculate amount
                ret["amount"] = 0

        if ret["type"] not in Transaction.SUBTYPE_COICES:
            # 4AX uses subtype '0' as a placeholder, even if the type does not have any subtypes configured :(
            del ret["sub_type"]

        return super()._to_internal_value_pre(ret)

    def validate(self, attrs):
        attrs = super().validate(attrs)

        if (
            self.instance
            and self.instance.account.client.client_id
            != self.initial_data["security_holder_id"]
        ):
            # Ensure that the juristic person that this Transaction is for cannot be changed.
            raise DRFValidationError(
                detail={
                    "client": f"client_id '{self.initial_data['security_holder_id']}' in message does not match "
                    f"client_id '{self.instance.account.client.client_id}' that is assigned to this transaction in the "
                    f"database."
                },
                code="client_mismatch",
            )

        return attrs

    def create(self, validated_data): # Ensure the object history contains the user object.
        instance = self.Meta.model(**validated_data)
        if self._executed_from_task():
            instance._history_user = get_system_user()
            instance._change_reason = f"Transaction created from task get_transactions"
            instance.save()
        return instance

    def update(self, instance, validated_data):
        if self._executed_from_task():
            instance._history_user = get_system_user()
            instance._change_reason = f"Transaction updated from task get_transactions"
        return super().update(instance, validated_data)

    def _executed_from_task(self):
        executed_from_task = self.context.get("system_modified", False)
        return executed_from_task


class AccountSerializer(serializers.ModelSerializer):
    """Serializer for creating an account on A-Trade"""

    class Meta:
        model = Account
        fields = (
            "client",
            "balance",
            "available",
            "locked",
            "last_update_time",
        )

from decimal import Decimal

from django.db import connection
from rest_framework import serializers

from sharekiosk_backend.clients.models import Client
from sharekiosk_backend.core import utils
from sharekiosk_backend.registry.models import Account, Position, Transaction
from sharekiosk_backend.core.api.serializers import (
    DeleteNoneSerializerMixin,
    MappedFieldsSerializerMixin,
    DataProcessingSerializerMixin,
)

from rest_framework.exceptions import ValidationError as DRFValidationError


class BrokerSerializerMixin(DataProcessingSerializerMixin):
    """
    We rely on django-tenants to set the database schema dynamically depending on which Broker we are working with.
    Since this implies that we do not need to store the Broker explicitly as a foreign key on any of the
    broker-related models, we need to add some additional processing during serialization and de-serialization
    in order to:

        1. Validate that a Broker with the relevant registry ID exists in the database for incoming messages.

        2. Ensure that external systems do not attempt to change the Broker that is assigned to existing model
          instances. This should be done via a formal 'book over' process instead.

        3. Inject the Broker registry ID in all outgoing messages.
    """

    # A 'broker' field should not be defined for any models that this mixin is used for. This variable allows us to
    # re-use some of the field mapping functionality defined in `MappedFieldsSerializerMixin`.
    broker_field_name = "broker"

    def _get_mapped_field(self):
        try:
            return self.Meta.field_mappings[self.broker_field_name]
        except (AttributeError, KeyError):
            # No mapping defined - use broker field name as-is
            return self.broker_field_name

    def _to_internal_value_pre(self, data):
        ret = {**data}
        mapped_broker_field_name = self._get_mapped_field()

        try:
            if ret[mapped_broker_field_name] != connection.tenant.registry_id:
                raise DRFValidationError(
                    detail={
                        mapped_broker_field_name: f"Broker with registry ID '{ret[mapped_broker_field_name]}' does "
                        f"not exist!"
                    },
                    code="broker_does_not_exist",
                )
        except KeyError:
            # 'broker' not provided - ignore
            pass

        else:
            ret[self.broker_field_name] = connection.tenant.id

        return super()._to_internal_value_pre(ret)

    def validate(self, attrs):
        attrs = super().validate(attrs)

        mapped_broker_field_name = self._get_mapped_field()
        try:
            if (
                self.instance
                and connection.tenant.registry_id
                != self.initial_data[mapped_broker_field_name]
            ):
                # Don't allow changing the Broker via serialization
                raise DRFValidationError(
                    detail={
                        mapped_broker_field_name: f"Broker registry ID '{self.initial_data[mapped_broker_field_name]}' "
                        f"in message does not match ID '{connection.tenant.registry_id}' of the "
                        f"active "
                        f"database schema."
                    },
                    code="broker_mismatch",
                )
        except KeyError:
            # 'broker' not provided - ignore
            pass

        return attrs

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        # Inject the broker in the representation
        ret[self._get_mapped_field()] = connection.tenant.registry_id

        return ret


class AccountSerializer4AX(
    BrokerSerializerMixin,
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
            "broker": "firm_id",  # Used by BrokerSerializerMixin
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
            ret[check_key] = utils.round_decimal(Decimal(ret[check_key]), decimals=6)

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

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        # Convert from Client.id to Client.client_id
        ret["security_holder_id"] = instance.client.client_id

        return ret

    def validate(self, attrs):
        attrs = super().validate(attrs)

        if (
            self.instance
            and self.instance.client.client_id != attrs["client"].client_id
        ):
            # Don't allow changing the Client that this Account is linked to
            raise DRFValidationError(
                detail={
                    "client": f"client_id '{attrs['client'].client_id}' in message does not match client_id "
                    f"'{self.instance.client_id}' that is assigned to this account in the database."
                },
                code="client_mismatch",
            )

        return attrs


class PositionSerializer4AX(
    BrokerSerializerMixin,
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
            "broker": "firm_id",  # Used by BrokerSerializerMixin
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
        decimal_keys = ["balance", "available_qty", "locked_qty", "average_price"]

        for check_key in (key for key in ret.keys() if key in decimal_keys):
            ret[check_key] = utils.round_decimal(Decimal(ret[check_key]), decimals=6)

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


class TransactionSerializer4AX(
    BrokerSerializerMixin, MappedFieldsSerializerMixin, serializers.ModelSerializer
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
            "broker": "firm_id",  # Used by BrokerSerializerMixin
            "account": "account_id",
            "registry_id": "id",
            "broker_rep_id": "trader_id",
            "date": "updated_at",
            "quantity": "qty",
        }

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

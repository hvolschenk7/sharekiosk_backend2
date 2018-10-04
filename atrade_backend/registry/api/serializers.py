from django.utils.datetime_safe import datetime
from django.utils.timezone import make_aware
from rest_framework import serializers

from ...registry.models import Holdings


class HoldingsSerializerV1(serializers.ModelSerializer):
    ClientID = serializers.CharField(source="account_id")
    Account = serializers.CharField(source="client_id")
    BrokerID = serializers.CharField(source="broker_id")

    LastUpdateTime = serializers.CharField(source="last_update_time")
    Status = serializers.ChoiceField(source="status", choices=Holdings.STATUS_CHOICES)

    CashBalance = serializers.DecimalField(
        source="cash_balance", decimal_places=2, max_digits=12
    )
    AvailableCash = serializers.DecimalField(
        source="available_cash", decimal_places=2, max_digits=12
    )
    LockedCash = serializers.DecimalField(
        source="locked_cash", decimal_places=2, max_digits=12
    )

    SecurityID = serializers.CharField(source="security_id")
    Symbol = serializers.CharField(source="symbol")

    TotalSecurityBalance = serializers.DecimalField(
        source="security_balance", decimal_places=2, max_digits=12
    )
    AvailableSecuirtyBalance = serializers.DecimalField(
        source="available_security", decimal_places=2, max_digits=12
    )
    LockedSecurityBalance = serializers.DecimalField(
        source="locked_security", decimal_places=2, max_digits=12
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
            "AvailableSecuirtyBalance",
            "LockedSecurityBalance",
        )

    def validate_LastUpdateTime(self, value):
        value = value.replace("/Date(", "").replace(")/", "")
        value = make_aware(datetime.fromtimestamp(int(value) / 1000))
        return value

    def create(self, validated_data):
        return Holdings.objects.create(**validated_data)

    # def update(self, instance, validated_data):
    #     instance

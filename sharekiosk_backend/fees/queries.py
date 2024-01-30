from decimal import Decimal, ROUND_DOWN

from django.core.exceptions import ImproperlyConfigured
from django.db import models
from django.db.models import Q
from django.utils import timezone

from sharekiosk_backend.core import utils


class BrokerCommissionQueryset(models.QuerySet):
    def get_commission_rate(self, trade_value, client_group_id, broker_id=None):
        today = timezone.now().date()

        try:
            return self.values_list("rate", flat=True).get(
                (Q(start=None) | Q(start__lte=today))
                & (Q(end=None) | Q(end__gte=today))
                & (Q(broker_id=None) | Q(broker_id=broker_id))
                & (Q(client_group=None) | Q(client_group_id=client_group_id))
                & (Q(lower_limit=None) | Q(lower_limit__lte=trade_value))
                & (Q(upper_limit=None) | Q(upper_limit__gte=trade_value))
            )
        except self.model.DoesNotExist:
            raise ImproperlyConfigured(
                f"Broker commission tables are not configured for broker '{broker_id}', client group "
                f"'{client_group_id}', and a trade value of {trade_value}."
            )

    def calc_commission(
        self,
        trade_value: Decimal,
        client_group_id,
        broker_id=None,
    ):
        lookup_value = utils.round_decimal(trade_value, decimals=0, rounding=ROUND_DOWN)
        rate = self.get_commission_rate(
            lookup_value,
            broker_id=broker_id,
            client_group_id=client_group_id,
        )
        return utils.round_decimal(Decimal(trade_value) * rate / 100) if rate else None


class ExchangeFeeQueryset(models.QuerySet):
    def get_fee_rate(self, trade_value, restricted):
        today = timezone.now().date()

        try:
            if restricted:
                return self.values_list("rate", flat=True).get(
                    (Q(start=None) | Q(start__lte=today))
                    & (Q(end=None) | Q(end__gte=today))
                    & (Q(lower_limit=None) | Q(lower_limit__lte=trade_value))
                    & (Q(upper_limit=None) | Q(upper_limit__gte=trade_value))
                    & (Q(restricted=True))
                )

            else:
                return self.values_list("rate", flat=True).get(
                    (Q(start=None) | Q(start__lte=today))
                    & (Q(end=None) | Q(end__gte=today))
                    & (Q(lower_limit=None) | Q(lower_limit__lte=trade_value))
                    & (Q(upper_limit=None) | Q(upper_limit__gte=trade_value))
                    & Q(restricted=False)
                )
        except self.model.DoesNotExist:
            raise ImproperlyConfigured(
                f"Exchange fee tables are not configured for a trade value of {trade_value}."
            )

    def calc_fee(self, trade_value: Decimal, restricted):
        lookup_value = utils.round_decimal(trade_value, decimals=0, rounding=ROUND_DOWN)

        rate = self.get_fee_rate(lookup_value, restricted)
        return utils.round_decimal(Decimal(trade_value) * rate / 100) if rate else None


class STTQueryset(models.QuerySet):
    def get_effective_rate(self):
        today = timezone.now().date()

        try:
            return self.values_list("rate", flat=True).get(
                (Q(start=None) | Q(start__lte=today))
                & (Q(end=None) | Q(end__gte=today))
            )
        except self.model.DoesNotExist:
            raise ImproperlyConfigured(
                "STT tables for calculating securities transfer tax have not been configured yet."
            )

    def calc_stt(self, value):
        rate = self.get_effective_rate()
        return utils.round_decimal(Decimal(value) * rate / 100) if rate else None


class VATQueryset(models.QuerySet):
    def get_effective_rate(self):
        today = timezone.now().date()

        try:
            return self.values_list("rate", flat=True).get(
                (Q(start=None) | Q(start__lte=today))
                & (Q(end=None) | Q(end__gte=today))
            )
        except self.model.DoesNotExist:
            raise ImproperlyConfigured(
                "VAT tables for calculating value-added tax have not been configured yet."
            )

    def calc_vat(self, value):
        rate = self.get_effective_rate()
        return utils.round_decimal(Decimal(value) * rate / 100) if rate else None


class IPLQueryset(models.QuerySet):
    def get_effective_rate(self):
        today = timezone.now().date()

        try:
            return self.values_list("rate", flat=True).get(
                (Q(start=None) | Q(start__lte=today))
                & (Q(end=None) | Q(end__gte=today))
            )
        except self.model.DoesNotExist:
            raise ImproperlyConfigured(
                "IPL tables for calculating investor protection levies have not been configured yet."
            )

    def calc_ipl(self, value):
        rate = self.get_effective_rate()
        return utils.round_decimal(Decimal(value) * rate / 100) if rate else None


class StrateAdVelorumFeeQueryset(models.QuerySet):
    def get_strate_value(self, trade_value):
        today = timezone.now().date()

        try:
            return self.values("rate", "constant_fee").get(
                (Q(start=None) | Q(start__lte=today))
                & (Q(end=None) | Q(end__gte=today))
                & (Q(lower_limit=None) | Q(lower_limit__lte=trade_value))
                & (Q(upper_limit=None) | Q(upper_limit__gte=trade_value))
            )
        except self.model.DoesNotExist:
            raise ImproperlyConfigured(
                f"Strate Ad Velorum not configured for  a trade value of {trade_value}."
            )

    def calc_strate(
        self,
        trade_value: Decimal
    ):
        lookup_value = utils.round_decimal(trade_value, decimals=0, rounding=ROUND_DOWN)
        rate = self.get_strate_value(
            lookup_value
        )
        clean_data = {k: v for k, v in rate.items() if v is not None}
        if clean_data:
            result = max(clean_data.items(), key=lambda x: x[1])
        else:
            raise ImproperlyConfigured(
                f"Strate Ad Velorum not configured for  a trade value of {trade_value}."
            )
        if 'rate' in result:
            value = (result[1] * trade_value) / 100
            return value
        else:
            return result[1]


class WithdrawalFeeQueryset(models.QuerySet):
    def get_withdrawal_fee(self, amount):
        today = timezone.now().date()

        try:
            return self.values_list("constant_fee", flat=True).get(
                (Q(start=None) | Q(start__lte=today))
                & (Q(end=None) | Q(end__gte=today))
                & (Q(lower_limit=None) | Q(lower_limit__lte=amount))
                & (Q(upper_limit=None) | Q(upper_limit__gte=amount))
            )
        except self.model.DoesNotExist:
            raise ImproperlyConfigured(
                f"Withdrawal Fee not configured for the amount {amount}."
            )

    def calc_withdrawal_fee(self, amount: Decimal):
        withdrawal_amount = self.get_withdrawal_fee(amount)
        return withdrawal_amount if withdrawal_amount else None

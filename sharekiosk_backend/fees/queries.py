from decimal import Decimal, ROUND_DOWN

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import models
from django.db.models import Q, Max
from django.utils import timezone

from sharekiosk_backend.core import utils


class BrokerCommissionQueryset(models.QuerySet):
    def get_commission_rate(
        self,
        trade_value,
        client_group_id,
        broker_id=None,
        max_fee_override: bool = None,
    ):
        if max_fee_override is None:
            max_fee_override = settings.MAX_FEE_OVERRIDE

        today = timezone.now().date()

        try:
            if max_fee_override is True:
                max_fee_rate = self.filter(
                    (Q(start=None) | Q(start__lte=today))
                    & (Q(end=None) | Q(end__gte=today))
                    & (Q(broker_id=None) | Q(broker_id=broker_id))
                    & (Q(client_group=None) | Q(client_group_id=client_group_id))
                ).aggregate(Max("rate"))["rate__max"]

                if max_fee_rate is None:
                    raise self.model.DoesNotExist

                return max_fee_rate
            else:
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
        max_fee_override: bool = None,
    ):
        lookup_value = utils.round_decimal(trade_value, decimals=0, rounding=ROUND_DOWN)
        if max_fee_override is None:
            max_fee_override = settings.MAX_FEE_OVERRIDE

        rate = self.get_commission_rate(
            lookup_value,
            broker_id=broker_id,
            client_group_id=client_group_id,
            max_fee_override=max_fee_override,
        )
        return utils.round_decimal(Decimal(trade_value) * rate / 100) if rate else None


class ExchangeFeeQueryset(models.QuerySet):
    def get_fee_rate(self, trade_value, max_fee_override: bool = None):

        if max_fee_override is None:
            max_fee_override = settings.MAX_FEE_OVERRIDE

        today = timezone.now().date()

        try:
            if max_fee_override is True:
                max_fee_rate = self.filter(
                    (Q(start=None) | Q(start__lte=today))
                    & (Q(end=None) | Q(end__gte=today))
                ).aggregate(Max("rate"))["rate__max"]

                if max_fee_rate is None:
                    raise self.model.DoesNotExist

                return max_fee_rate
            else:
                return self.values_list("rate", flat=True).get(
                    (Q(start=None) | Q(start__lte=today))
                    & (Q(end=None) | Q(end__gte=today))
                    & (Q(lower_limit=None) | Q(lower_limit__lte=trade_value))
                    & (Q(upper_limit=None) | Q(upper_limit__gte=trade_value))
                )
        except self.model.DoesNotExist:
            raise ImproperlyConfigured(
                f"Exchange fee tables are not configured for a trade value of {trade_value}."
            )

    def calc_fee(self, trade_value: Decimal, max_fee_override: bool = None):
        lookup_value = utils.round_decimal(trade_value, decimals=0, rounding=ROUND_DOWN)
        if max_fee_override is None:
            max_fee_override = settings.MAX_FEE_OVERRIDE

        rate = self.get_fee_rate(lookup_value, max_fee_override=max_fee_override)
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
                f"STT tables for calculating investor protection levies have not been configured yet."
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
                f"VAT tables for calculating value-added tax have not been configured yet."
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
                f"IPL tables for calculating securities transfer tax have not been configured yet."
            )

    def calc_ipl(self, value):
        rate = self.get_effective_rate()
        return utils.round_decimal(Decimal(value) * rate / 100) if rate else None

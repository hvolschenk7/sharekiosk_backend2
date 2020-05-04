from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils.translation import ugettext_lazy as _

from sharekiosk_backend.brokers.models import Broker
from sharekiosk_backend.clients.models import ClientGroup
from sharekiosk_backend.core.fields import AuditedModelFieldTracker
from sharekiosk_backend.core.models import AuditedModel, DateFramedModel
from sharekiosk_backend.fees.queries import (
    VATQueryset,
    BrokerCommissionQueryset,
    ExchangeFeeQueryset,
    STTQueryset,
    IPLQueryset,
)


class FeeMixin(AuditedModel, DateFramedModel):

    rate = models.DecimalField(
        _("rate"),
        max_digits=4,
        decimal_places=2,
        help_text=_(
            "Required. Rate at which the fee is charged. Expressed as a percentage."
        ),
    )

    class Meta:
        abstract = True

    def clean(self):
        super().clean()

        self.validate_no_overlap()

    def __str__(self):
        return f"{self.rate}%"


class FeeBandMixin(FeeMixin):

    lower_limit = models.DecimalField(
        _("lower limit"),
        max_digits=22,
        decimal_places=0,
        null=True,
        blank=True,
        help_text=_("Required. Lowest trade value at which this rate applies (Rands)."),
    )

    upper_limit = models.DecimalField(
        _("upper limit"),
        max_digits=22,
        decimal_places=0,
        null=True,
        blank=True,
        help_text=_(
            "Required. Highest trade value at which this rate applies (Rands)."
        ),
    )

    class Meta:
        abstract = True

    def validate_no_overlap(self):
        if self.start is None:
            if self.end is None:
                for collision in type(self).objects.filter(
                    Q(lower_limit__range=(self.lower_limit, self.upper_limit))
                    | Q(upper_limit__range=(self.lower_limit, self.upper_limit))
                ):
                    if collision != self:
                        raise ValueError(
                            f"There are already other {self._meta.verbose_name_plural} defined. "
                            f"You HAVE to specify non-overlapping dates for the new {self._meta.verbose_name}."
                        )

            else:
                for collision in type(self).objects.filter(
                    (Q(start=None) | Q(start__lte=self.end))
                    & (
                        Q(lower_limit__range=(self.lower_limit, self.upper_limit))
                        | Q(upper_limit__range=(self.lower_limit, self.upper_limit))
                    )
                ):
                    if collision != self:
                        raise ValidationError(
                            f"Another {self._meta.verbose_name} with overlapping limits already exists for {self.end}."
                        )

        else:
            for collision in type(self).objects.filter(
                (Q(end=None) | Q(end__gte=self.start))
                & (
                    Q(lower_limit=None)
                    | Q(lower_limit__range=(self.lower_limit, self.upper_limit))
                    | Q(upper_limit=None)
                    | Q(upper_limit__range=(self.lower_limit, self.upper_limit))
                )
            ):
                if collision != self:
                    raise ValidationError(
                        f"Another {self._meta.verbose_name} with overlapping limits already exists for {self.start}."
                    )

    def __str__(self):
        return f"{self.lower_limit} - {self.upper_limit}: {self.rate:0.2f}%"


class VAT(FeeMixin):

    change_tracker = AuditedModelFieldTracker()
    objects = VATQueryset.as_manager()

    class Meta:
        verbose_name = _("VAT rate")
        verbose_name_plural = _("VAT rates")


class STT(FeeMixin):

    change_tracker = AuditedModelFieldTracker()
    objects = STTQueryset.as_manager()

    class Meta:
        verbose_name = _("STT rate")
        verbose_name_plural = _("STT rates")


class IPL(FeeMixin):
    change_tracker = AuditedModelFieldTracker()
    objects = IPLQueryset.as_manager()

    class Meta:
        verbose_name = _("IPL rate")
        verbose_name_plural = _("IPL rates")


class ExchangeFee(FeeBandMixin):

    change_tracker = AuditedModelFieldTracker()
    objects = ExchangeFeeQueryset.as_manager()

    class Meta:
        verbose_name = _("Exchange fee")
        verbose_name_plural = _("Exchange fees")


class BrokerCommission(FeeBandMixin):

    broker = models.ForeignKey(
        Broker,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="commissions",
        help_text=_("The broker that this fee band applies to. Leave blank for 'all'."),
    )

    client_group = models.ForeignKey(
        ClientGroup,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="commissions",
        help_text=_(
            "The client group that this fee band applies to. Leave blank for 'all'."
        ),
    )

    change_tracker = AuditedModelFieldTracker()
    objects = BrokerCommissionQueryset.as_manager()

    class Meta:
        verbose_name = _("Broker commission")
        verbose_name_plural = _("Broker commissions")

    def validate_no_overlap(self):
        if self.start is None:
            if self.end is None:
                for collision in type(self).objects.filter(
                    (
                        Q(lower_limit__range=(self.lower_limit, self.upper_limit))
                        | Q(upper_limit__range=(self.lower_limit, self.upper_limit))
                    )
                    & (
                        Q(broker_id=self.broker_id)
                        & Q(client_group_id=self.client_group_id)
                    )
                ):
                    if collision != self:
                        raise ValueError(
                            f"There are already other {self._meta.verbose_name_plural} defined. "
                            f"You HAVE to specify non-overlapping dates for the new {self._meta.verbose_name}."
                        )

            else:
                for collision in type(self).objects.filter(
                    (Q(start=None) | Q(start__lte=self.end))
                    & (
                        Q(lower_limit__range=(self.lower_limit, self.upper_limit))
                        | Q(upper_limit__range=(self.lower_limit, self.upper_limit))
                    )
                    & (
                        Q(broker_id=self.broker_id)
                        & Q(client_group_id=self.client_group_id)
                    )
                ):
                    if collision != self:
                        raise ValidationError(
                            f"Another {self._meta.verbose_name} with overlapping limits already exists for {self.end}."
                        )

        else:
            for collision in type(self).objects.filter(
                (Q(end=None) | Q(end__gte=self.start))
                & (
                    Q(lower_limit=None)
                    | Q(lower_limit__range=(self.lower_limit, self.upper_limit))
                    | Q(upper_limit=None)
                    | Q(upper_limit__range=(self.lower_limit, self.upper_limit))
                )
                & (
                    Q(broker_id=self.broker_id)
                    & Q(client_group_id=self.client_group_id)
                )
            ):
                if collision != self:
                    raise ValidationError(
                        f"Another {self._meta.verbose_name} with overlapping limits already exists for {self.start}."
                    )

    def __str__(self):
        broker_str = str(self.broker) if self.broker else "All brokers"
        client_group_str = (
            str(self.client_group) if self.client_group else "All clients"
        )

        return f"{client_group_str}: {self.lower_limit} - {self.upper_limit}: {self.rate}% ({broker_str})"

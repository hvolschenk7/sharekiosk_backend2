from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils.translation import gettext_lazy as _
from ..core.models import HistoricalModel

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
    StrateAdVelorumFeeQueryset,
    WithdrawalFeeQueryset,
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


class VAT(FeeMixin, HistoricalModel):
    change_tracker = AuditedModelFieldTracker()
    objects = VATQueryset.as_manager()

    class Meta:
        verbose_name = _("VAT rate")
        verbose_name_plural = _("VAT rates")


class STT(FeeMixin, HistoricalModel):
    change_tracker = AuditedModelFieldTracker()
    objects = STTQueryset.as_manager()

    class Meta:
        verbose_name = _("STT rate")
        verbose_name_plural = _("STT rates")


class IPL(FeeMixin, HistoricalModel):
    change_tracker = AuditedModelFieldTracker()
    objects = IPLQueryset.as_manager()

    class Meta:
        verbose_name = _("IPL rate")
        verbose_name_plural = _("IPL rates")


class ExchangeFee(FeeBandMixin, HistoricalModel):
    restricted = models.BooleanField(
        _("Restricted"),
        default=False,
        help_text=_("Required. This flag checks if the exchange fee applies to restricted securities.")
    )

    change_tracker = AuditedModelFieldTracker()
    objects = ExchangeFeeQueryset.as_manager()

    class Meta:
        verbose_name = _("Exchange fee")
        verbose_name_plural = _("Exchange fees")

    def validate_no_overlap(self):
        """
                Validates that the current instance does not overlap with existing instances based on specified criteria.

                This method checks for overlaps with other instances of the same model based on the following criteria:

                - If 'start' is None, it checks for overlaps with other instances that have either no 'start' or 'end' values.
                - If 'end' is None, it checks for overlaps with other instances that have either no 'end' or 'start' values.
                - If both 'start' and 'end' are specified, it checks for overlaps based on the specified date range.

                If an overlap is found, it raises a ValidationError with an appropriate error message.

                Raises:
                    ValidationError: If an overlap is detected with existing instances.
                """
        model_class = ExchangeFee
        overlapping_instances = model_class.objects.all()

        if self.end is None:
            if self.upper_limit is None and \
                model_class.objects.filter(restricted=self.restricted).exclude(
                    end__isnull=False).exclude(id=self.id).exists() and \
                model_class.objects.filter(
                    upper_limit__gte=self.lower_limit).exclude(id=self.id).exclude(end__isnull=False).exists():
                raise ValidationError(
                    f"There are already other {model_class._meta.verbose_name_plural} defined. "
                    f"You HAVE to specify non-overlapping limits for the new {model_class._meta.verbose_name}."
                )

            if self.lower_limit is None and \
                model_class.objects.filter(restricted=self.restricted).exclude(
                    id=self.id).exclude(end__isnull=False).exists():
                raise ValidationError(
                    f"There are already other {model_class._meta.verbose_name_plural} defined. "
                    f"You HAVE to specify non-overlapping limits for the new {model_class._meta.verbose_name}."
                )

        if self.start is None and self.end is None:
            query = (
                Q(
                    Q(lower_limit__isnull=True, upper_limit__isnull=True) |
                    Q(lower_limit__range=(self.lower_limit, self.upper_limit), upper_limit__isnull=True) |
                    Q(lower_limit__isnull=True, upper_limit__range=(self.lower_limit, self.upper_limit))
                ) &
                Q(restricted=self.restricted)
            )

            query &= ~Q(id=self.id)

            overlapping_instances = overlapping_instances.filter(query)

        elif self.start is None and self.end is not None:
            query = (
                Q(start__lte=self.end) &
                (
                    Q(
                        Q(lower_limit__isnull=True, upper_limit__isnull=True) |
                        Q(lower_limit__range=(self.lower_limit, self.upper_limit), upper_limit__isnull=True) |
                        Q(lower_limit__isnull=True, upper_limit__range=(self.lower_limit, self.upper_limit))
                    ) &
                    Q(restricted=self.restricted)
                )
            )

            query &= ~Q(id=self.id)

            overlapping_instances = overlapping_instances.filter(query)

        elif self.start is not None:
            query = (
                Q(
                    Q(lower_limit__isnull=True, upper_limit__isnull=True) |
                    Q(lower_limit__range=(self.lower_limit, self.upper_limit), upper_limit__isnull=True) |
                    Q(lower_limit__isnull=True, upper_limit__range=(self.lower_limit, self.upper_limit))
                ) &
                Q(restricted=self.restricted)
            )

            query &= ~Q(id=self.id)

            overlapping_instances = overlapping_instances.filter(query)

        overlapping_instances = overlapping_instances.exclude(end__isnull=False)

        if overlapping_instances.exists():
            raise ValidationError(
                f"There are already other {model_class._meta.verbose_name_plural} defined. "
                f"You HAVE to specify non-overlapping limits for the new {model_class._meta.verbose_name}."
            )
            

class BrokerCommission(FeeBandMixin, HistoricalModel):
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


class StrateAdVelorumFee(AuditedModel, DateFramedModel, HistoricalModel):
    rate = models.DecimalField(
        _("rate"),
        max_digits=7,
        decimal_places=4,
        null=True,
        blank=True,
        help_text=_(
            "Required. Rate at which the fee is charged. Expressed as a percentage."
        ),
    )

    constant_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="The constant fee charged on this band. Note: You should not "
                  "have a constant fee and a rate applying at same entry.")

    lower_limit = models.DecimalField(
        _("lower limit"),
        max_digits=24,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Required. Lowest trade value at which this rate applies (Rands)."),
    )

    upper_limit = models.DecimalField(
        _("upper limit"),
        max_digits=24,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_(
            "Required. Highest trade value at which this rate applies (Rands)."
        ),
    )

    change_tracker = AuditedModelFieldTracker()
    objects = StrateAdVelorumFeeQueryset.as_manager()

    class Meta:
        verbose_name = _("Strate Fee")
        verbose_name_plural = _("Strate Fees")

    def validate_rate_and_constant_fee(self):
        """
        This function validates that the rate and constant fee are not both empty.
        Raises error if  both emtpy
        -------

        """
        if self.constant_fee and self.rate:
            raise ValidationError("Both fields cannot have a value. One of the fields must be empty.")
        if not self.constant_fee and not self.rate:
            raise ValidationError("At least one of constant fee or rate must have a value.")


    def validate_lower_limit_and_upper_limit(self):
        """
        This function validates that the lower limit and upper limit are not both empty.
        Raises error if  both emtpy
        -------

        """
        if not self.lower_limit and not self.upper_limit:
            raise ValidationError("At least one of lower limit or upper limit must have a value.")

    def validate_no_overlap(self):
        """
                Validates that the current instance does not overlap with existing instances based on specified criteria.

                This method checks for overlaps with other instances of the same model based on the following criteria:

                - If 'start' is None, it checks for overlaps with other instances that have either no 'start' or 'end' values.
                - If 'end' is None, it checks for overlaps with other instances that have either no 'end' or 'start' values.
                - If both 'start' and 'end' are specified, it checks for overlaps based on the specified date range.

                If an overlap is found, it raises a ValidationError with an appropriate error message.

                Raises:
                    ValidationError: If an overlap is detected with existing instances.
                """
        model_class = StrateAdVelorumFee
        overlapping_instances = model_class.objects.all()

        if self.end is None:
            if self.upper_limit is None and \
                model_class.objects.filter(upper_limit__isnull=True).exclude(end__isnull=False).exclude(
                    id=self.id).exists():
                raise ValidationError(
                    f"There are already other {model_class._meta.verbose_name_plural} defined. "
                    f"You HAVE to specify non-overlapping limits for the new {model_class._meta.verbose_name}."
                )

            if self.lower_limit is None and \
                model_class.objects.filter(lower_limit__isnull=True).exclude(end__isnull=False).exclude(
                    id=self.id).exists():
                raise ValidationError(
                    f"There are already other {model_class._meta.verbose_name_plural} defined. "
                    f"You HAVE to specify non-overlapping limits for the new {model_class._meta.verbose_name}."
                )

        if self.start is None and self.end is None:
            query = Q(lower_limit__isnull=True, upper_limit__isnull=True) | \
                    Q(lower_limit__range=(self.lower_limit, self.upper_limit), upper_limit__isnull=True) | \
                    Q(lower_limit__isnull=True, upper_limit__range=(self.lower_limit, self.upper_limit)) | \
                    Q(rate=self.rate) | \
                    Q(constant_fee=self.constant_fee)

            if self.rate is None:
                query &= Q(rate__isnull=True)

            if self.constant_fee is None:
                query &= Q(constant_fee__isnull=True)

            query &= ~Q(id=self.id)

            overlapping_instances = overlapping_instances.filter(query)

        elif self.start is None and self.end is not None:
            query = (Q(start__lte=self.end) &
                     (Q(lower_limit__isnull=True, upper_limit__isnull=True) |
                      Q(lower_limit__range=(self.lower_limit, self.upper_limit), upper_limit__isnull=True) |
                      Q(lower_limit__isnull=True, upper_limit__range=(self.lower_limit, self.upper_limit))))

            if self.rate is None:
                query &= Q(rate__isnull=True)

            if self.constant_fee is None:
                query &= Q(constant_fee__isnull=True)

            query &= ~Q(id=self.id)

            overlapping_instances = overlapping_instances.filter(query)

        elif self.start is not None:
            query = Q()
            if self.upper_limit is not None and self.lower_limit is not None:
                query &= ((
                    Q(lower_limit__range=(self.lower_limit, self.upper_limit))
                    | Q(upper_limit__range=(self.lower_limit, self.upper_limit))
                ))
            if self.upper_limit is None:
                query &= Q(upper_limit__gte=self.lower_limit)
            if self.lower_limit is None:
                query &= Q(lower_limit__lte=self.upper_limit)

            query &= ~Q(id=self.id)

            overlapping_instances = overlapping_instances.filter(query)

        overlapping_instances = overlapping_instances.exclude(end__isnull=False)

        if overlapping_instances.exists():
            raise ValidationError(
                f"There are already other {model_class._meta.verbose_name_plural} defined. "
                f"You HAVE to specify non-overlapping limits for the new {model_class._meta.verbose_name}."
            )

    def clean(self):

        super().clean()

        self.validate_rate_and_constant_fee()

        self.validate_lower_limit_and_upper_limit()

        self.validate_no_overlap()

    def __str__(self):
        return f"{self.lower_limit} - {self.upper_limit}"


class WithdrawalFee(AuditedModel, DateFramedModel, HistoricalModel):
    constant_fee = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Required.The constant fee charged on this withdrawal amount band")

    lower_limit = models.DecimalField(
        _("lower limit"),
        max_digits=24,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_("Lowest withdrawal amount at which this constant fee applies (Rands)."),
    )

    upper_limit = models.DecimalField(
        _("upper limit"),
        max_digits=24,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=_(
            "Highest withdrawal amount at which this constant fee applies (Rands)."
        ),
    )

    change_tracker = AuditedModelFieldTracker()
    objects = WithdrawalFeeQueryset.as_manager()

    class Meta:
        verbose_name = _("Withdrawal Fee")
        verbose_name_plural = _("Withdrawal Fees")

    def validate_lower_limit_and_upper_limit(self):
        """
        This function validates that the lower limit and upper limit are not both empty.
        Raises error if  both emtpy
        -------

        """
        if self.upper_limit and self.lower_limit and self.upper_limit <= self.lower_limit:
            raise ValidationError("Upper limit cannot be less than lower limit.")

        if not self.lower_limit and not self.upper_limit:
            raise ValidationError("At least one of lower limit or upper limit must have a value.")

    def validate_no_overlap(self):
        """
                Validates that the current instance does not overlap with existing instances based on specified criteria.

                This method checks for overlaps with other instances of the same model based on the following criteria:

                - If 'start' is None, it checks for overlaps with other instances that have either no 'start' or 'end' values.
                - If 'end' is None, it checks for overlaps with other instances that have either no 'end' or 'start' values.
                - If both 'start' and 'end' are specified, it checks for overlaps based on the specified date range.

                If an overlap is found, it raises a ValidationError with an appropriate error message.

                Raises:
                    ValidationError: If an overlap is detected with existing instances.
                """
        model_class = WithdrawalFee
        overlapping_instances = model_class.objects.all()

        if self.end is None:
            if self.upper_limit is None and \
                model_class.objects.filter(upper_limit__isnull=True).exclude(end__isnull=False).exclude(
                    id=self.id).exists():
                raise ValidationError(
                    f"There are already other {model_class._meta.verbose_name_plural} defined. "
                    f"You HAVE to specify non-overlapping limits for the new {model_class._meta.verbose_name}."
                )

            if self.lower_limit is None and \
                model_class.objects.filter(lower_limit__isnull=True).exclude(end__isnull=False).exclude(
                    id=self.id).exists():
                raise ValidationError(
                    f"There are already other {model_class._meta.verbose_name_plural} defined. "
                    f"You HAVE to specify non-overlapping limits for the new {model_class._meta.verbose_name}."
                )

        if self.start is None and self.end is None:
            query = Q(lower_limit__isnull=True, upper_limit__isnull=True) | \
                    Q(lower_limit__range=(self.lower_limit, self.upper_limit), upper_limit__isnull=True) | \
                    Q(lower_limit__isnull=True, upper_limit__range=(self.lower_limit, self.upper_limit)) | \
                    Q(constant_fee=self.constant_fee)

            if self.constant_fee is None:
                query &= Q(constant_fee__isnull=True)

            query &= ~Q(id=self.id)

            overlapping_instances = overlapping_instances.filter(query)

        elif self.start is None and self.end is not None:
            query = (Q(start__lte=self.end) &
                     (Q(lower_limit__isnull=True, upper_limit__isnull=True) |
                      Q(lower_limit__range=(self.lower_limit, self.upper_limit), upper_limit__isnull=True) |
                      Q(lower_limit__isnull=True, upper_limit__range=(self.lower_limit, self.upper_limit))))

            if self.constant_fee is None:
                query &= Q(constant_fee__isnull=True)

            query &= ~Q(id=self.id)

            overlapping_instances = overlapping_instances.filter(query)

        elif self.start is not None:
            query = Q()
            if self.upper_limit is not None and self.lower_limit is not None:
                query &= (
                    (Q(lower_limit__lte=self.upper_limit) & Q(upper_limit__gte=self.lower_limit)) |
                    (Q(lower_limit__gte=self.lower_limit) & Q(upper_limit__lte=self.upper_limit)) |
                    (Q(lower_limit__lte=self.upper_limit) & Q(upper_limit__isnull=True)) |
                    (Q(lower_limit__isnull=True) & Q(upper_limit__gte=self.lower_limit))
                )
            if self.upper_limit is None:
                query &= Q(upper_limit__gte=self.lower_limit)
            if self.lower_limit is None:
                query &= Q(lower_limit__lte=self.upper_limit)

            query &= ~Q(id=self.id)

            overlapping_instances = overlapping_instances.filter(query)

        overlapping_instances = overlapping_instances.exclude(end__isnull=False)

        if overlapping_instances.exists():
            raise ValidationError(
                f"There are already other {model_class._meta.verbose_name_plural} defined. "
                f"You HAVE to specify non-overlapping limits for the new {model_class._meta.verbose_name}."
            )

    def clean(self):

        super().clean()

        self.validate_lower_limit_and_upper_limit()

        self.validate_no_overlap()

    def __str__(self):
        return f"{self.lower_limit} - {self.upper_limit} - {self.constant_fee}"

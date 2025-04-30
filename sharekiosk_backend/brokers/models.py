from django.db import models
from django.utils.translation import gettext_lazy as _
from django_tenants.models import TenantMixin, DomainMixin
from phonenumber_field.modelfields import PhoneNumberField

from sharekiosk_backend.core.fields import AuditedModelFieldTracker
from sharekiosk_backend.core.models import AuditedModel, DateFramedModel, HistoricalModel


class Broker(TenantMixin, AuditedModel, DateFramedModel, HistoricalModel):
    name = models.CharField(
        _("name"),
        unique=True,
        max_length=150,
        help_text=_("Required. The name of this brokerage."),
    )

    registry_id = models.CharField(
        _("registry broker ID"),
        max_length=36,
        help_text=_(
            "Required. The registry-issued identifier of the brokerage firm that the account belongs to."
        ),
    )

    exchange_id = models.CharField(
        _("exchange broker ID"),
        max_length=36,
        help_text=_(
            "Required. The exchange-issued identifier of the brokerage firm that the account belongs to."
        ),
    )

    socgen_reference_number = models.CharField(
        _("broker SOCGEN number"),
        max_length=32,
        null=True,
        blank=True,
        help_text=_(
            "The broker's SOCGEN account reference number - used for deposits."
        ),
    )

    website_url = models.URLField(
        _("home page URL"),
        max_length=50,
        help_text=_("Required. Link to the broker's main website."),
    )

    trading_url = models.URLField(
        _("trading portal URL"),
        max_length=50,
        help_text=_("Required. Link to the broker's client trading portal."),
    )

    email_confirmation_url = models.URLField(
        _("email confirmation URL"),
        max_length=150,
        help_text=_(
            "Required. The link that will be emailed to users to verify their email address."
        ),
    )

    support_email = models.EmailField(
        _("support email"),
        help_text=_("Required. Email address for obtaining end-user support."),
    )

    support_phone = PhoneNumberField(
        _("support phone number"),
        max_length=16,
        help_text=_("Required. Phone number for obtaining end-user support."),
    )

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["registry_id", "exchange_id"], name="unique broker"
            )
        ]

    def __str__(self):
        return f"{self.name}"

    def __enter__(self):
        # TODO: Remove once https://github.com/django-tenants/django-tenants/pull/441 is merged and released upstream.
        # By default the TenantMixin doesn't return anything on enter,
        # so we return the Broker so that it can be used afterwards
        super().__enter__()
        return self


class Domain(DomainMixin):
    pass


class RepresentativeID(AuditedModel, DateFramedModel, HistoricalModel):

    registry_id = models.CharField(
        _("registry broker representative ID"),
        max_length=36,
        help_text=_("Required. The registry-assigned broker representative ID."),
    )

    broker = models.ForeignKey(
        Broker,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="rep_ids",
        help_text=_("The broker that this representative is assigned to."),
    )

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        verbose_name = _("broker representative ID")
        verbose_name_plural = _("broker representative IDs")

        constraints = [
            models.UniqueConstraint(
                fields=["registry_id", "broker"], name="unique representative"
            )
        ]

    @classmethod
    def get_default_broker_rep_registry_id(cls, broker_id):
        # TODO: How should a default representative be determined for 'system' submissions to the market?
        return (
            RepresentativeID.objects.values_list("registry_id", flat=True)
            .filter(broker_id=broker_id)
            .first()
        )

    def __str__(self):
        return f"{self.registry_id}"

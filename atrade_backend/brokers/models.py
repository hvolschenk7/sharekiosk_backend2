from django.db import models
from django.utils.translation import ugettext_lazy as _
from django_tenants.models import TenantMixin, DomainMixin
from phonenumber_field.modelfields import PhoneNumberField

from atrade_backend.core.fields import AuditedModelFieldTracker
from atrade_backend.core.models import AuditedModel, DateFramedModel


class Broker(TenantMixin, AuditedModel, DateFramedModel):
    name = models.CharField(
        _("name"),
        unique=True,
        max_length=150,
        help_text=_("Required. The name of this brokerage."),
    )

    registry_id = models.CharField(
        _("registry broker ID"),
        max_length=32,
        help_text=_(
            "Required. The registry-issued identifier of the brokerage firm that the account belongs to."
        ),
    )

    exchange_id = models.CharField(
        _("exchange broker ID"),
        max_length=32,
        help_text=_(
            "Required. The exchange-issued identifier of the brokerage firm that the account belongs to."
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
        unique_together = ("registry_id", "exchange_id")

    def __str__(self):
        return f"{self.name}"


class Domain(DomainMixin):
    pass

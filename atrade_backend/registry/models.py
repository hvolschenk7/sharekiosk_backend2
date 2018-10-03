from django.db import models
from django.utils.translation import ugettext_lazy as _
from model_utils import Choices
from model_utils.models import TimeStampedModel

from atrade_backend.common.validators import isdigit


class Holdings(TimeStampedModel):
    STATUS_CHOICES = Choices(
        (0, _("Disabled (inactive)")), (1, _("Enabled (active)")), (2, _("Liquidation only"))
    )

    account_id = models.CharField(
        _("registry account ID"),
        max_length=32,
        validators=[isdigit],
        help_text=_(
            "The unique account identifier that was assigned by the registry."
        ),
    )

    client_id = models.CharField(
        _("registry client ID"),
        max_length=32,
        validators=[isdigit],
        help_text=_(
            "The unique client identifier that was assigned by the registry."
        ),
    )

    broker_id = models.CharField(
        _("registry broker ID"),
        max_length=32,
        help_text=_(
            "The unique client identifier that was assigned by the registry."
        ),
    )

    last_update_time = models.DateTimeField(
        _("last update time"),
        help_text=_(
            "Last time the account was updated by the registry."
        ),
    )

    status = models.IntegerField(
        _("account status"),
        choices=STATUS_CHOICES,
        default=0,
        help_text=_("Status of this account (e.g. active, inactive, liquidation only).")
    )

    cash_balance = models.DecimalField(
        _("total cash"),
        decimal_places=2,
        max_digits=12,
        help_text=_("Total cash balance."),
    )

    available_cash = models.DecimalField(
        _("available cash"),
        decimal_places=2,
        max_digits=12,
        help_text=_("Total cash available."),
    )

    locked_cash = models.DecimalField(
        _("locked cash"),
        decimal_places=2,
        max_digits=12,
        help_text=_("Total locked cash (unavailable)."),
    )

    security_id = models.CharField(
        _("security ID"),
        max_length=32,
        help_text=_("Unique security identifier.")
    )

    symbol = models.CharField(
        _("symbol"),
        max_length=32,
        help_text=_("Asset name.")
    )

    security_balance = models.DecimalField(
        _("security balance"),
        decimal_places=2,
        max_digits=12,
        help_text=_("Total security holding (available + locked).")
    )

    available_security = models.DecimalField(
        _("available securities"),
        decimal_places=2,
        max_digits=12,
        help_text=_("Available security holding.")
    )

    locked_security = models.DecimalField(
        _("locked securities"),
        decimal_places=2,
        max_digits=12,
        help_text=_("Unavailable (locked) security holding.")
    )

    class Meta:
        verbose_name = _("holdings")
        verbose_name_plural = _("holdings")
        unique_together = ("account_id", "client_id", "broker_id", "security_id")

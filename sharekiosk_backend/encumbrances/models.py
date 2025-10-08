from django.db import models

from django.core.exceptions import ObjectDoesNotExist

from django.dispatch import receiver
from django.db.models.base import ObjectDoesNotExist
from django.db.models.signals import post_save, pre_save
from django.utils.translation import gettext_lazy as _
from django.utils import timezone

from model_utils import Choices
from model_utils.models import TimeStampedModel

from sharekiosk_backend.clients.models import Client
from sharekiosk_backend.registry.models import Account, Position

from sharekiosk_backend.core.validators import isdigit
from sharekiosk_backend.market.models import Security
from sharekiosk_backend.core.models import HistoricalModel


# Create your models here.

class Encumbrance(TimeStampedModel, HistoricalModel):
    """
    Model for encumbrances definitions
    """

    STATUS_CHOICES = Choices(
        (0, 'inactive', _('Inactive')),
        (1, 'active', _('Active')),
    )

    account = models.ForeignKey(
        Client,
        on_delete=models.PROTECT,
        to_field="client_id",
        db_column="account",
        related_name="encumbrance_account",
        help_text=("The client that this encumbrance belongs to."),
    )

    security_id = models.CharField(
        _("security ID"), max_length=36, help_text=_("Security ID for this encumbrance.")
    )
    registry_id = models.CharField(
        _("registry ID"),
        max_length=36,
        db_index=True,
        unique=True,
        validators=[isdigit],
        help_text=_("The unique ID for this encumbrance assigned by the registry."),
    )

    quantity = models.DecimalField(
        _("encumbrance quantity"),
        decimal_places=6,
        max_digits=18,
        help_text=_("Total quantity for encumbrance."),
    )

    date_from = models.DateTimeField(
        _("date from"),
        help_text=_("The date the encumbrance begins"),
        blank=True,
        null=True,
    )

    date_to = models.DateTimeField(
        _("date to"),
        help_text=_("The date the encumbrance ends"),
        blank=True,
        null=True,
    )

    sessionary_details = models.CharField(
        _("sessionary details"),
        max_length=30,
        help_text=_("Sessionary details for the encumbrance"),
    )

    sessionary_phone = models.CharField(
        _("sessionary phone"),
        max_length=30,
        help_text=_("Sessionary phone for the encumbrance"),
    )

    status = models.IntegerField(
        _("status"),
        choices=STATUS_CHOICES,
        help_text=_("Encumbrance status"),
    )

    last_update_time = models.DateTimeField(
        _("last update time"),
        help_text=_("Last time the encumbrance was updated by the registry."),
        default=timezone.now,
    )

    symbol = models.CharField(
        _("symbol"), max_length=36, blank=True, null=True, help_text=_("Symbol for this asset."),
    )

    created_ts = models.DateTimeField(
        _("created ts"),
        help_text=_("Created as retrieved from registry."),
    )

    updated_ts = models.DateTimeField(
        _("updated ts"),
        help_text=_("Updated as retrieved from registry."),
    )

    class Meta:
        verbose_name = _("encumbrances")
        verbose_name_plural = _("encumbrances")

        constraints = [
            models.UniqueConstraint(
                fields=["registry_id"], name="unique registry"
            )
        ]

    @property
    def getAccountID(self):
        account = Account.objects.get(client=self.account.id)
        account = account.id
        return account

    def __str__(self):
        return self.account.get_display_name


@receiver(pre_save, sender=Encumbrance)
def update_symbol(sender, instance, **kwargs):
    if instance.id is None:
        try:
            symbol = Security.objects.get(id=instance.security_id)
        except ObjectDoesNotExist:
            symbol = None
        if symbol is not None:
            instance.symbol = symbol.name

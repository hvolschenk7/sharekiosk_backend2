
from django.db import models
from django.utils.translation import ugettext_lazy as _

from atrade_backend.core.fields import AuditedModelFieldTracker
from atrade_backend.core.models import AuditedModel, DateFramedModel


class Broker(AuditedModel, DateFramedModel):
    name = models.CharField(
        _("name"),
        unique=True,
        max_length=150,
        help_text=_(
            "Required. The name of this brokerage."
        ),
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

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        unique_together = ("registry_id", "exchange_id")

    def __str__(self):
        return f"{self.name}"

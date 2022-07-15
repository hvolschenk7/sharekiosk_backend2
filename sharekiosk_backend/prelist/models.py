from django.db import models
from django.utils.translation import ugettext_lazy as _
from django.db.models import Sum

from sharekiosk_backend.core.fields import AuditedModelFieldTracker
from sharekiosk_backend.market.models import Security
from sharekiosk_backend.core.models import AuditedModel, DateFramedModel
from sharekiosk_backend.core.wtfix import fields


class PreListCommitment(AuditedModel):
    account = models.ForeignKey(
        "clients.Client",
        on_delete=models.PROTECT,
        related_name="prelist_commitments",
        help_text=_("The Account that this PreListCommitment was placed for."),
    )
    quantity = fields.FIXDecimalField(
        _("quantity"),
        null=True,
        max_digits=22,
        decimal_places=2,
        help_text=_("PreListCommitment size (number of shares)."),
    )
    prelist = models.ForeignKey(
        "prelist.PreList",
        on_delete=models.PROTECT,
        related_name="commitments",
        help_text=_("The Prelist that this Commitment was placed for."),
    )
    change_tracker = AuditedModelFieldTracker()

    @property
    def get_total_price(self):
        total = self.quantity * self.prelist.price
        return total
    
    @property
    def get_client(self):
        self.account.client_id

    def __str__(self) -> str:
        return self.account.client.get_full_name()


class PreList(AuditedModel, DateFramedModel):
    security = models.OneToOneField(
        Security,
        related_name="prelist",
        on_delete=models.PROTECT,
        help_text=_("Required. The security that this prelist is for."),
    )
    quantity = fields.FIXDecimalField(
        _("quantity"),
        null=True,
        max_digits=22,
        decimal_places=2,
        help_text=_("Prelist size (number of shares)."),
    )
    price = models.DecimalField(
        _("prelist price"),
        max_digits=20,
        decimal_places=4,
        help_text=_(
            "Required. Prelist price for this security."
        ),
    )
    change_tracker = AuditedModelFieldTracker()

    @property
    def get_balance(self):
        precommitment = PreListCommitment.objects.filter(prelist=self).aggregate(Sum('quantity'))["quantity__sum"]
        total = self.quantity
        if precommitment:
            total = total - precommitment
        return total
    
    def __str__(self) -> str:
        return self.security.name

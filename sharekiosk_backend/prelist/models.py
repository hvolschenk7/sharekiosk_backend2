from django.db import models
from django.utils.translation import ugettext_lazy as _
from django.db.models import Sum
from django.db.models.signals import pre_save, post_save
from django.dispatch import receiver

from sharekiosk_backend.core.fields import AuditedModelFieldTracker
from sharekiosk_backend.market.models import Security
from sharekiosk_backend.core.models import AuditedModel, DateFramedModel
from sharekiosk_backend.core.wtfix import fields


class PreListCommitment(AuditedModel):
    account = models.ForeignKey(
        "registry.Account",
        on_delete=models.PROTECT,
        related_name="prelist_commitments",
        help_text=_("The Account that this PreListCommitment was placed for."),
    )
    quantity = fields.FIXDecimalField(
        _("quantity"),
        max_digits=22,
        decimal_places=2,
        help_text=_("PreListCommitment size (number of shares)."),
    )
    prelist = models.ForeignKey(
        "prelist.PreList",
        on_delete=models.CASCADE,
        related_name="commitments",
        help_text=_("The Prelist that this Commitment was placed for."),
    )
    change_tracker = AuditedModelFieldTracker()

    @property
    def get_total_price(self):
        total = self.quantity * self.prelist.price
        return total
    
    @property
    def total_quantity(self):
        return 10000
    
    @property
    def get_account_name(self):
        return self.account.client.get_full_name()
    
    @property
    def get_security(self):
        return self.prelist.security.name
    
    @property
    def get_security_ID(self):
        return self.prelist.security.id
    
    @property
    def get_client(self):
        self.client.id

    def __str__(self) -> str:
        return self.account.client.get_full_name()


class PreListManager(models.Manager):
    def with_postive_balance(self):
        precommitment = PreListCommitment.objects.filter(prelist=self).aggregate(Sum('quantity'))["quantity__sum"]
        total = self.quantity
        if precommitment:
            total = total - precommitment
        return total > 0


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
    active = models.BooleanField(default=True)

    @property
    def get_balance(self):
        precommitment = PreListCommitment.objects.filter(prelist=self).aggregate(Sum('quantity'))["quantity__sum"]
        total = self.quantity
        if precommitment:
            total = total - precommitment
        return total
    
    
    @property
    def get_security_ID(self):
        return self.security.id
    
    @property
    def get_prelist_ID(self):
        return self.id
    
    def __str__(self) -> str:
        return self.security.name


@receiver(pre_save, sender=PreListCommitment)
def update_prelistcommitment(sender, instance, **kwargs):
    prelist = PreList.objects.get(id=instance.prelist.id)
    precommitment = PreListCommitment.objects.exclude(id=instance.id).filter(prelist=prelist).aggregate(Sum('quantity'))["quantity__sum"]
    total = prelist.quantity
    if precommitment:
        total = total - (precommitment + instance.quantity)
    if total <= 0:
        prelist.active = False
    else:
        prelist.active = True
    prelist.save()


@receiver(post_save, sender=PreList)
def update_prelist(sender, instance, **kwargs):
    prelist = instance
    precommitment = PreListCommitment.objects.filter(prelist=prelist).aggregate(Sum('quantity'))["quantity__sum"]
    total = prelist.quantity
    if precommitment:
        total = total - precommitment
    if total <= 0 and prelist.active == True:
        prelist.active = False
        prelist.save()
    elif total >= 1 and prelist.active == False:
        prelist.active = True
        prelist.save()

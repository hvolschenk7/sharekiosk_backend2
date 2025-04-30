from decimal import Decimal
from django.db import models


from django.conf import settings as django_settings
from django.db import models, transaction, connection as db_connection
from django.db.models import Sum
from django.db.models.signals import pre_save, post_save
from django.dispatch import receiver
from django.utils.translation import gettext_lazy as _

from model_utils import Choices

from allauth.account.adapter import get_adapter

from sharekiosk_backend.core.fields import AuditedModelFieldTracker
from sharekiosk_backend.market.models import Security
from sharekiosk_backend.core.models import AuditedModel, DateFramedModel, HistoricalModel
from sharekiosk_backend.core.wtfix import fields


class PreListCommitment(AuditedModel, HistoricalModel):
    PAYMENT_METHOD_CHOICES = Choices(
        (0, "Balance", _("A-Trade Balance")),
        (1, "EFT", _("Electronic Fund Transfer")),
    )
    PAYMENT_STATUS_CHOICES = Choices(
        ("Unpaid", _("Unpaid")),
        ("Paid", _("Paid")),
    )

    account = models.ForeignKey(
        "registry.Account",
        on_delete=models.PROTECT,
        related_name="prelist_commitments",
        help_text=_("The Account that this PreListCommitment was placed for."),
    )
    quantity = fields.FIXDecimalField(
        _("quantity"),
        max_digits=22,
        decimal_places=0,
        help_text=_("PreListCommitment size (number of shares)."),
    )
    prelist = models.ForeignKey(
        "prelist.PreList",
        on_delete=models.CASCADE,
        related_name="commitments",
        help_text=_("The Prelist that this Commitment was placed for."),
    )

    payment_status = models.CharField(
        _("payment status"),
        choices=PAYMENT_STATUS_CHOICES,
        max_length=20,
        default="Unpaid",
        blank=True,
        null=True,
        help_text=_(
            "Payment status of this pre-list commitment(e.g. Paid or Unpaid)."
        ),
    )

    payment_method = models.IntegerField(
        _("payment method"),
        choices=PAYMENT_METHOD_CHOICES,
        default=0,
        help_text=_(
            "Payment method of this pre-list commitment(e.g. A-Trade balance on Electronic Fund Transfer)."
        ),
    )
    payment_reference = models.CharField(
        _("payment reference"),
        max_length=30,
        null=True,
        blank=True,
        help_text=_(
            "Payment reference for this pre-list commitment, only applies to Electronic Fund Transer payments."
        ),
    )

    change_tracker = AuditedModelFieldTracker()

    @property
    def get_total_fees(self):
        investment_fee = (self.prelist.investment_fee / 100) * self.quantity * self.prelist.price
        vat_fee = (self.prelist.vat_fee / 100) * investment_fee
        total = investment_fee + vat_fee
        return total


    @property
    def get_total_price(self):
        investment_fee = (self.prelist.investment_fee / 100) * self.quantity * self.prelist.price
        vat_fee = (self.prelist.vat_fee / 100) * investment_fee
        price = self.quantity * self.prelist.price
        total = investment_fee + price + vat_fee
        return total

    @property
    def get_investment_fee(self):
        investment_fee = (self.prelist.investment_fee / 100) * self.quantity * self.prelist.price
        return investment_fee

    @property
    def get_vat_fee(self):
        vat_fee = (self.prelist.vat_fee / 100) * (self.prelist.investment_fee / 100) * self.quantity * self.prelist.price
        return vat_fee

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


@receiver(post_save, sender=PreListCommitment)
def send_email_notification(sender, instance, created, **kwargs):
    """
    A post save signal to email a client once pre-list commitment is created.

    :param sender: Model
    :param instance: Last saved record
    :param created: Flag if the record was created
    :param kwargs:
    :return: None
    """
    if created:
        broker = db_connection.tenant
        ctx = {"broker": broker}
        method = instance.payment_method
        if method == 0:
            email_template = "prelist/email/new_atrade_balance_prelist_notification"
        else:
            email_template = "prelist/email/new_EFT_prelist_notification"
        ctx["quantity"] = "{:,.0f}".format(instance.quantity)
        ctx["price"] = "{:,.2f}".format(instance.get_total_price)
        ctx["security_name"] = instance.get_security
        ctx["user_name"] = instance.get_account_name
        ctx["reference_number"] = instance.payment_reference
        ctx["listing_date"] = instance.prelist.listing_date
        ctx["each_price"] = "{:,.2f}".format(instance.prelist.price)
        ctx["vat_fee"] = "{:,.2f}".format(instance.get_total_fees)


        get_adapter().send_mail(email_template, instance.account.client.user.email, ctx)


@receiver(pre_save, sender=PreListCommitment)
def update_payment_reference(sender, instance, **kwargs):
    """
    A pre save signal to update payment reference column for EFT payments.

    :param sender: Model
    :param instance: Record to be added.
    :param kwargs:
    :return: None
    """
    if instance:
        num = PreListCommitment.objects.filter(pk=instance.pk).count()
        if num == 0:
            method = instance.payment_method
            latest = PreListCommitment.objects.last()
            if latest:
                latest_id = latest.id
            else:
                latest_id = 0
            new_id = latest_id + 1
            if method == 1:
                reference = str("AT-" + str(instance.account_id) + "-" + str(new_id))
                instance.payment_reference = reference
        else:
            pass


class PreListManager(models.Manager):
    def with_postive_balance(self):
        precommitment = PreListCommitment.objects.filter(prelist=self).aggregate(Sum('quantity'))["quantity__sum"]
        total = self.quantity
        if precommitment:
            total = total - precommitment
        return total > 0

def get_prelist_photo_path():
    """
     Return the default path for the photo.
    :return: A path of the format photo.'
    """
    return (
        f'../../{django_settings.STATIC_URL}public/prelist/'
    )


class PreList(AuditedModel, DateFramedModel, HistoricalModel):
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
        decimal_places=0,
        help_text=_("Prelist size (number of shares)."),
    )
    price = models.DecimalField(
        _("prelist price"),
        max_digits=20,
        decimal_places=2,
        help_text=_(
            "Required. Prelist price for this security."
        ),
    )
    description = models.TextField(
        _("prelist description"),
        null=True,
        blank=True,
        help_text=_(
            "Prelist description for this security."
        )
    )

    listing_date = models.DateField(
        _("listing_date"),
        null=True,
        blank=True,
        help_text=_(
            "Date which this pre-list will be listed in the exchange."
        ),
    )

    investment_fee = models.DecimalField(
        _("prelist investment fee"),
        default=0.00,
        max_digits=20,
        decimal_places=2,
        help_text=_(
            "Required. Prelist investment fee for this security."
        ),
    )

    vat_fee = models.DecimalField(
        _("prelist vat fee"),
        default=0.00,
        max_digits=20,
        decimal_places=2,
        help_text=_(
            "Required. Prelist vat fee for this security."
        ),
    )

    image = models.URLField(
        _("prelist image path"),
        default='https://ctexchange.co.za/img/security/4aavc.jpg',
        max_length=254,
        blank=True,
        null=True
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
        return self.security.name if self.security.name else ""


@receiver(pre_save, sender=PreListCommitment)
def update_prelistcommitment(sender, instance, **kwargs):
    prelist = PreList.objects.get(id=instance.prelist.id)
    precommitment = \
        PreListCommitment.objects.exclude(id=instance.id).filter(prelist=prelist).aggregate(Sum('quantity'))[
            "quantity__sum"]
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

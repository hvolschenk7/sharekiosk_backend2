from django.db import models
from django.utils.translation import gettext_lazy as _

from simple_history.models import HistoricalRecords

from sharekiosk_backend.core.fields import AuditedModelFieldTracker
from sharekiosk_backend.core.models import UUIDModel, DateFramedModel, AuditedModel
from sharekiosk_backend.clients.models import BankAccountVerification


class BankAccountVerificationIntegration(AuditedModel):

    enabled = models.BooleanField(default=True)

    history = HistoricalRecords(excluded_fields=("system_user_modified",))

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        verbose_name = _('Bank account verification integration')
        verbose_name_plural = _('Bank account verification integration')
        ordering = ["-created"]

    def __str__(self):
        return f"{self.enabled}"


class BankAccountVerificationResult(AuditedModel, DateFramedModel):

    bank_account_verification = models.OneToOneField(
        BankAccountVerification,
        on_delete=models.DO_NOTHING,
        related_name="bank_account_verification_result",
        help_text=_("Required. The bank account verification associated with this result.")
    )

    retrieved_at = models.DateTimeField(
        _("retrieved at"),
        blank=True,
        null=True,
        help_text=_("Optional. The date and time the bank account verification result was retrieved at.")
    )
    result_code = models.CharField(
        _("result code"),
        max_length=20,
        blank=True,
        null=True,
        help_text=_("Optional. The result code associated with this bank account verification result.")
    )
    result_message = models.CharField(
        _("result message"),
        max_length=255,
        blank=True,
        null=True,
        help_text=_("Optional. The result message associated with this bank account verification result.")
    )
    batch_code = models.CharField(
        _("batch code"),
        max_length=50,
        blank=True,
        null=True,
        help_text=_("Optional. The batch code associated with this bank account verification result.")
    )
    unique_id = models.CharField(
        _("unique id"),
        max_length=50,
        blank=True,
        null=True,
        help_text=_("Optional. The retrieved unique id associated with this bank account verification result.")

    )
    total_fee_ex_vat = models.DecimalField(
        _("total fee ex vat"),
        max_digits=10,
        decimal_places=2,
        blank=True,
        null=True,
        help_text=_("Optional. The total fee ex vat associated with this bank account verification result.")

    )
    account_number = models.CharField(
        _("account number"),
        max_length=64,
        blank=True,
        null=True,
        help_text=_("Optional. The returned account number associated with this bank account verification result.")
    )
    account_type = models.CharField(
        _("account type"),
        max_length=30,
        blank=True,
        null=True,
        help_text=_("Optional. The returned account type associated with this bank account verification result.")
    )
    email = models.CharField(
        _("email"),
        max_length=255,
        blank=True,
        null=True,
        help_text=_("Optional. The returned email associated with this bank account verification result.")
    )
    flags = models.CharField(
        _("flags"),
        max_length=255,
        blank=True,
        null=True,
        help_text=_("Optional. The returned flags associated with this bank account verification result.")
    )
    id_number = models.CharField(
        _("id number"),
        max_length=64,
        blank=True,
        null=True,
        help_text=_("Optional. The returned ID number associated with this bank account verification result.")
    )
    initials = models.CharField(
        _("initials"),
        max_length=16,
        blank=True,
        null=True,
        help_text=_("Optional. The returned initials associated with this bank account verification result.")
    )
    name = models.CharField(
        _("name"),
        max_length=255,
        blank=True,
        null=True,
        help_text=_("Optional. The returned name associated with this bank account verification result.")
    )
    reference = models.CharField(
        _("reference"),
        max_length=64,
        blank=True,
        null=True,
        help_text = _("Optional. The returned reference associated with this bank account verification result.")
    )
    realtime_result_text = models.TextField(
        _("realtime result text"),
        blank=True,
        null=True,
        help_text = _("Optional. The returned realtime result associated with this bank account verification result.")
    )
    telephone = models.CharField(
        _("telephone"),
        max_length=32,
        blank=True,
        null=True,
        help_text=_("Optional. The returned telephone associated with this bank account verification result.")
    )
    cdv_result_account_number = models.CharField(
        _("cdv result account number"),
        max_length=64,
        blank=True,
        null=True,
        help_text=_("Optional. The returned account number associated with this bank account verification result.")
    )
    cdv_result_branch_code = models.CharField(
        _("cdv result branch code"),
        max_length=255,
        blank=True,
        null=True,
        help_text=_("Optional. The returned branch code associated with this bank account verification result.")
    )
    cdv_result_customer_code = models.CharField(
        _("cdv result customer code"),
        max_length=255,
        blank=True,
        null=True,
        help_text=_("Optional. The returned customer code associated with this bank account verification result.")
    )

    cdv_result_message = models.CharField(
        _("cdv result message"),
        max_length=255,
        blank=True,
        null=True,
        help_text=_("Optional. The returned message associated with this bank account verification result with an error.")

    )

    cdv_result_reference = models.CharField(
        _("cdv result reference"),
        max_length=255,
        blank=True,
        null=True,
        help_text=_("Optional. The returned reference associated with this bank account verification result.")

    )
    cdv_result_result = models.CharField(
        _("cdv result result"),
        max_length=255,
        blank=True,
        null=True,
        help_text=_("Optional. The returned result associated with this bank account verification result.")
    )
    raw_response = models.TextField(
        _("raw response"),
        blank=True,
        null=True,
        help_text=_("Optional. The retrieved bank account verification raw response.")
    )
    system_user_modified = models.BooleanField(
        _("system user modified"),
        default=False,
        editable=False,
        help_text=_("This flag indicates whether the bank account details were modified by the system user.")
    )

    history = HistoricalRecords(excluded_fields=("system_user_modified",))

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        verbose_name = _("bank account verification result")
        verbose_name_plural = _("bank account verification results")
        ordering = ["-created"]

    def __str__(self):
        return f"{self.bank_account_verification}"

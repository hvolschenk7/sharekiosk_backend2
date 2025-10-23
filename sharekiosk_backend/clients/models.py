import abc
import decimal
import re
import datetime
import logging
import shortuuid
import uuid as uuid_lib
from decimal import Decimal

from functools import partial, cached_property


from allauth.account.adapter import get_adapter
from allauth.account.models import EmailAddress, EmailConfirmation
from django.conf import settings as django_settings
from django.contrib.contenttypes.models import ContentType
from django.core import validators
from django.core.exceptions import ValidationError
from django.core.validators import EMPTY_VALUES
from django.db import models, transaction, connection as db_connection
from django.db.models import Q
from django.dispatch import receiver
from django.db.models.signals import post_save
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.utils.encoding import force_str as force_text
from django_countries.fields import CountryField
from django_currentuser.middleware import get_current_authenticated_user
from djangoyearlessdate.models import YearlessDateField
from django.contrib.humanize.templatetags.humanize import naturalday, intcomma
from model_utils import Choices
from phonenumber_field.modelfields import PhoneNumberField
from django.utils.translation import gettext_lazy as _
from wtfix.core.exceptions import TagNotFound

from faker import Faker
from wtfix.protocol.contextlib import connection

from sharekiosk_backend.brokers.models import RepresentativeID

from sharekiosk_backend.auth import utils as auth_utils
from sharekiosk_backend.core.wtfix import fields
from sharekiosk_backend.market.models import Security, FIXOrderBase
from sharekiosk_backend.registry.models import Account
from sharekiosk_backend import clickatell
from sharekiosk_backend.core import utils
from sharekiosk_backend.fees import utils as fee_utils
from ..core.fields import AuditedModelFieldTracker
from ..clients.queries import (
    ClientQueryset,
    DocumentTypeQueryset,
    CashInstructionQueryset,
    ContactQueryset,
    CashWithdrawalInstructionQueryset,
)
from sharekiosk_backend.clients.queries import MarketOrderQueryset
from ..core.validators import isalnum, isdigit
from ..core.models import UUIDModel, DateFramedModel, AuditedModel, HistoricalModel

logger = logging.getLogger(__name__)


def get_default_id_type():
    try:
        return IdentifierType.objects.values_list("id", flat=True).get(default=True)
    except IdentifierType.DoesNotExist:
        return None


def get_default_client_group():
    try:
        return ClientGroup.objects.values_list("id", flat=True).get(default=True)
    except ClientGroup.DoesNotExist:
        return None


class Bank(AuditedModel, DateFramedModel, HistoricalModel):
    name = models.CharField(
        _("bank name"),
        unique=True,
        max_length=150,
        help_text=_("Required. The name of the bank / financial institution."),
    )

    change_tracker = AuditedModelFieldTracker()

    def __str__(self):
        return self.name


class BankAccount(AuditedModel, DateFramedModel, HistoricalModel):

    STATUS_CHOICES = Choices(
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected")
    )

    bank_name = models.ForeignKey(
        Bank,
        on_delete=models.PROTECT,
        help_text=_("Required. The name of the bank / financial institution."),
    )

    account_holder = models.CharField(
        _("account holder"),
        max_length=150,
        help_text=_("Required. The name of the account holder."),
    )

    account_holder_firstname = models.CharField(
        _("account holder firstname"),
        max_length=30,
        help_text=_("Required. The first name of the account holder.")
    )

    account_holder_surname = models.CharField(
        _("account holder surname"),
        max_length=30,
        help_text=_("Required. The surname of the account holder.")
    )

    account_number = models.CharField(
        _("account number"),
        max_length=37,  # Max length of IBAN number format.
        validators=[isalnum],
        help_text=_(
            "Required. This account will be used for deposits and withdrawals. Alphanumeric characters only."
        ),
    )

    branch = models.CharField(
        _("branch name"),
        null=True,
        blank=True,
        max_length=150,
        help_text=_("Optional. Name of the client's bank branch."),
    )

    branch_code = models.CharField(
        _("branch code"),
        null=True,
        blank=True,
        max_length=10,
        validators=[isdigit],
        help_text=_("The client's bank branch code. Digits only."),
    )

    re_verify = models.BooleanField(
        _("re verify"),
        default=False,
        help_text=_("The re-verification flag. This will be marked when a bank account needs to be re-verified.")
    )

    last_verified_at = models.DateTimeField(
        _("last verified at"),
        null=True,
        blank=True,
        help_text=_("The last verification date for the bank account.")
    )

    last_verified_status = models.CharField(
        _("last verified status"),
        choices=STATUS_CHOICES,
        max_length=25,
        null=True,
        blank=True,
        help_text=_("Optional.The last verified status of the bank account verification.")
    )

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["account_number", "bank_name"], name="unique bank account"
            )
        ]

    def save(
        self, force_insert=False, force_update=False, using=None, update_fields=None
    ):
        # We ignore changes to branch and branch code, as they are routinely changed internally
        # and have no impact on where money is actually sent

        changed = (
                      self.change_tracker.has_changed("bank_name_id")
                      or self.change_tracker.has_changed("account_number")
                      or self.change_tracker.has_changed("account_holder")
                  ) and not self._state.adding

        if changed:
            client = Client.objects.get(
                Q(juristic_person_individual__bank_account_id=self.id)
                | Q(juristic_person_company__bank_account_id=self.id)
                | Q(juristic_person_trust__bank_account_id=self.id)
            )

            transaction.on_commit(client._send_bank_detail_change_notification)

        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=update_fields,
        )

    def __str__(self):
        try:
            return f"{self.account_number}, {self.account_holder} ({self.bank_name})"
        except Bank.DoesNotExist:
            # No bank assigned yet
            return f"{self.account_number}, {self.account_holder} (none)"


class BankAccountVerification(AuditedModel, DateFramedModel):
    from simple_history.models import HistoricalRecords

    STATUS_CHOICES = Choices(
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected")
    )

    reference = models.UUIDField(
        _("reference"),
        unique=True,
        default=uuid_lib.uuid4,
        editable=False,
        help_text=_("Required. The reference value associated with this verification.")
    )

    bank_account = models.ForeignKey(
        BankAccount,
        on_delete=models.DO_NOTHING,
        related_name="bank_account_verification",
        help_text="Required.The bank account associated with this verification."
    )

    status = models.CharField(
        _("status"),
        choices=STATUS_CHOICES,
        max_length=25,
        null=True,
        blank=True,
        help_text=_("Optional.The status of the bank account verification.")
    )

    verified_at = models.DateTimeField(
        _("verified at"),
        blank=True,
        null=True,
        help_text=_("Optional. The date and time the bank account was verified / rejected.")
    )

    bank_name = models.ForeignKey(
        Bank,
        on_delete=models.DO_NOTHING,
        help_text=_("Required. The name of the bank / financial "
                    "institution associated with this bank account verification."),
    )

    account_number = models.CharField(
        _("account number"),
        max_length=37,
        validators=[isalnum],
        help_text=_(
            "Required. This account number associated with this bank account verification."
        ),
    )

    submitted = models.BooleanField(
        _("submitted"),
        default=False,
        help_text=_("This flag indicates whether the bank account details were submitted for verification.")
    )

    submitted_at = models.DateTimeField(
        _("submitted at"),
        blank=True,
        null=True,
        help_text=_("Optional. The date and time the bank account details were submitted for verification.")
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
        verbose_name = _("bank account verification")
        verbose_name_plural = _("bank accounts verifications")


    def __str__(self):
        return f"{self.reference} - {self.account_number} - {self.status}"


class BankAccountVerificationResult(AuditedModel, DateFramedModel):
    from simple_history.models import HistoricalRecords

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
        max_length=64,
        blank=True,
        null=True,
        help_text=_("Optional. The returned account type associated with this bank account verification result.")
    )
    email = models.CharField(
        _("email"),
        blank=True,
        null=True,
        help_text=_("Optional. The returned email associated with this bank account verification result.")
    )
    flags = models.CharField(
        _("flags"),
        max_length=64,
        blank=True,
        null=True,
        help_text=_("Optional. The returned email associated with this bank account verification result.")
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
    cdv_results = models.JSONField(
        _("cdv results"),
        blank=True,
        null=True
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
        return f"{self.id}"


class AddressModel(AuditedModel, DateFramedModel):
    PROVINCE_CHOICES = Choices(
        "Eastern Cape",
        "Free State",
        "Gauteng",
        "KwaZulu-Natal",
        "Limpopo",
        "Mpumalanga",
        "North West",
        "Northern Cape",
        "Western Cape",
        "Other",
    )

    line_1 = None
    line_2 = None
    province = None

    city = models.CharField(
        _("city"), max_length=150, help_text=_("Required. The city for this address.")
    )

    post_code = models.CharField(
        _("post code"),
        blank=True,
        null=True,
        max_length=10,
        validators=[isalnum],
        help_text=_("Postal code. Alphanumeric characters only."),
    )

    country = CountryField(
        _("country"),
        default="ZA",
        max_length=2,
        help_text=_("Required. Defaults to 'South Africa'."),
    )

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        abstract = True

    __hash__ = models.Model.__hash__

    def __eq__(self, other):
        try:
            return (
                force_text(self.line_1) == force_text(other.line_1)
                and force_text(self.line_2) == force_text(other.line_2)
                and force_text(self.province) == force_text(other.province)
                and force_text(self.city) == force_text(other.city)
                and force_text(self.post_code) == force_text(other.post_code)
                and force_text(self.country) == force_text(other.country)
            )
        except AttributeError:
            # Cannot be equal if attributes don't exist
            return False

    def __str__(self):
        return f"{self.line_1}, {self.city}"


class ResidentialAddress(AddressModel, HistoricalModel):
    line_1 = models.CharField(
        _("address line 1"),
        max_length=150,
        help_text=_("Required. The residential / business street address."),
    )

    line_2 = models.CharField(
        _("address line 2"),
        blank=True,
        null=True,
        max_length=150,
        help_text=_("Suburb or other relevant address information."),
    )

    province = models.CharField(
        _("province"),
        choices=AddressModel.PROVINCE_CHOICES,
        max_length=50,
        help_text=_(
            "Province or state for this address. Select 'Other' if not one of the available options."
        ),
    )

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        verbose_name = _("residential address")
        verbose_name_plural = _("residential addresses")


class PostalAddress(AddressModel, HistoricalModel):
    line_1 = models.CharField(
        _("address line 1"), max_length=150, help_text=_("Required. Postal address.")
    )

    line_2 = models.CharField(
        _("address line 2"),
        blank=True,
        null=True,
        max_length=150,
        help_text=_("Postal address line 2."),
    )

    province = models.CharField(
        _("province"),
        choices=AddressModel.PROVINCE_CHOICES,
        max_length=50,
        blank=True,
        null=True,
        help_text=_(
            "Province or state for this address. Select 'Other' if not one of the available options."
        ),
    )

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        verbose_name = _("postal address")
        verbose_name_plural = _("postal addresses")


class AlternateContact(AuditedModel, DateFramedModel, HistoricalModel):
    name = models.CharField(
        _("name"),
        max_length=150,
        help_text=_(
            "First and last name of the contact. If left blank then no contact will be added."
        ),
    )

    phone = PhoneNumberField(
        _("phone"),
        null=True,
        blank=True,
        max_length=17,
        help_text=_(
            "Required if an email address is not provided. Must be provided in international "
            "format (e.g. +27 83 123 4567)"
        ),
    )

    email = models.EmailField(
        _("email"),
        null=True,
        blank=True,
        help_text=_("Required if a phone number is not provided."),
    )

    address = models.CharField(
        _("address"),
        null=True,
        blank=True,
        max_length=255,
        help_text=_("Address for the contact."),
    )

    relationship = models.CharField(
        _("relationship"),
        null=True,
        blank=True,
        max_length=150,
        help_text=_("Information on how this person is related to the client."),
    )

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        verbose_name = _("alternate contact")
        verbose_name_plural = _("alternate contacts")

    def clean(self):
        super().clean()

        if (
            self.phone in validators.EMPTY_VALUES
            and self.email in validators.EMPTY_VALUES
        ):
            raise ValidationError(
                _(
                    "Need to specify either a phone number or email address for the alternate contact person."
                ),
                code="no_phone_or_email",
            )

    def __str__(self):
        return f"{self.name} ({self.relationship})"


class Contact(AuditedModel, DateFramedModel, HistoricalModel):
    first_name = models.CharField(_("first name"), max_length=150)

    middle_name = models.CharField(
        _("middle name"), blank=True, null=True, max_length=150
    )

    last_name = models.CharField(_("last name"), max_length=150)

    cell_phone = PhoneNumberField(
        _("cell phone"),
        max_length=17,
        help_text=_(
            "Required. Must be unique to this client and provided in international "
            "format (e.g. +27 83 123 4567)."
        ),
    )

    home_phone = PhoneNumberField(
        _("home phone"),
        blank=True,
        null=True,
        max_length=17,
        help_text=_("Must be provided in international format (e.g. +27 12 345 6789)."),
    )

    work_phone = PhoneNumberField(
        _("work phone"),
        blank=True,
        null=True,
        max_length=17,
        help_text=_("Must be provided in international format (e.g. +27 12 345 6789)."),
    )

    email_address = models.EmailField(
        _("email address"),
        help_text=_(
            "Required. May be the same as the user email address, to which all system-generated emails will be sent."
        ),
    )

    alternate_contact = models.ForeignKey(
        AlternateContact,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="contacts",
        help_text=_("Alternate contact persons / next of kin for this person."),
    )

    objects = ContactQueryset.as_manager()

    change_tracker = AuditedModelFieldTracker()

    def get_full_name(self):
        """
        Return the first_name, middle name (if available), and last_name, with a space in between.
        """
        if self.first_name and self.last_name:
            names = f"{self.first_name} {self.middle_name or ''}".strip()
            return f"{names} {self.last_name}".strip()
        else:
            return self.get_short_name()

    def get_short_name(self):
        """Return the short name for the client."""
        if self.first_name:
            return f"{self.first_name}".strip()
        else:
            return JuristicPersonModel.DEFAULT_NAME

    def __str__(self):
        return self.get_full_name()


class JuristicPersonModel(AuditedModel, DateFramedModel):
    RESIDENT_STATUS = Choices(("R", _("Resident")), ("N", _("Non-Resident")))
    DEFAULT_NAME = "Client"

    # https://docs.djangoproject.com/en/dev/topics/db/models/#be-careful-with-related-name-and-related-query-name
    contact = models.OneToOneField(
        Contact, on_delete=models.PROTECT, related_name="%(class)s"
    )

    tax_number = models.CharField(
        _("tax number"),
        null=True,
        blank=True,
        max_length=20,
        help_text=_("A valid tax number provided by a recognized tax authority."),
    )

    vat_number = models.CharField(
        _("vat number"),
        null=True,
        blank=True,
        max_length=20,
        help_text=_("The client's registered VAT number."),
    )

    resident_status = models.CharField(
        _("resident status"),
        choices=RESIDENT_STATUS,
        default=RESIDENT_STATUS.R,
        max_length=1,
        help_text=_("The client's resident status in South Africa."),
    )

    fica_compliant = models.BooleanField(
        _("FICA compliant"),
        default=False,
        help_text=_(
            "This indicator should only be set once all of the relevant information has been verified."
        ),
    )

    # https://docs.djangoproject.com/en/dev/topics/db/models/#be-careful-with-related-name-and-related-query-name
    bank_account = models.ForeignKey(
        BankAccount,
        on_delete=models.PROTECT,
        related_name="%(class)s",
        help_text=_("Required. This juristic person's bank account details"),
    )

    # https://docs.djangoproject.com/en/dev/topics/db/models/#be-careful-with-related-name-and-related-query-name
    residential_address = models.ForeignKey(
        ResidentialAddress,
        on_delete=models.PROTECT,
        related_name="%(class)s",
        help_text=_(
            "Required. The residential address (Domicilium citandi et executandi) for this juristic person."
        ),
    )

    # https://docs.djangoproject.com/en/dev/topics/db/models/#be-careful-with-related-name-and-related-query-name
    postal_address = models.ForeignKey(
        PostalAddress,
        on_delete=models.PROTECT,
        related_name="%(class)s",
        help_text=_("Required. The postal address for this juristic person."),
    )

    bee_compliant = models.BooleanField(
        _("BEE Compliant"),
        default=False,
        help_text=_(
            "Required. This indicates BEE compliance"
        ),
    )

    change_tracker = AuditedModelFieldTracker()

    @abc.abstractmethod
    def get_short_name(self):
        raise NotImplementedError(
            "No implementation found for abstract method 'get_short_name'."
        )

    @abc.abstractmethod
    def get_full_name(self):
        raise NotImplementedError(
            "No implementation found for abstract method 'get_full_name'."
        )

    @property
    def type(self):
        return self._meta.verbose_name.title().lower()

    def get_documents_by_status(self, status):
        return [
            doc
            for doc in self.documents.all()
            if doc.status in status or len(status) == 0
        ]

    def get_outstanding_document_types(self):

        doc_types = DocumentType.objects.get_document_types(self)
        current_doc_types = [
            doc.type
            for doc in self.documents.exclude(status=Document.STATUS_CHOICES.R).all()
        ]
        docs = []
        for doc_type in doc_types:
            if doc_type not in current_doc_types and doc_type.required:
                if self.client.mandate_approved_at and doc_type.type == 'Client mandate':
                    continue
                else:
                    docs.append(doc_type)
        return docs

    def get_uploaded_documents(self):
        current_doc_types = [
            doc.type
            for doc in self.documents.all()
        ]
        current_doc_status = [
            doc.status
            for doc in self.documents.all()
        ]
        return current_doc_types, current_doc_status

    @property
    def fica_changed(self):
        return self.Meta._fica_changed

    def _validate_fica_compliant_permissions(self):
        current_user = get_current_authenticated_user()

        if not current_user or current_user.has_perm("clients.approve_client"):
            # Nothing to do
            return

        if self.change_tracker.saved_data:
            # Check if the FICA compliance has been changed.

            saved_status = self.change_tracker.saved_data["fica_compliant"]
            new_status = self.change_tracker.instance.fica_compliant

            if saved_status != new_status:
                raise ValidationError(
                    _(
                        "You are not authorized to change a client's FICA compliance settings."
                    ),
                    code="not_authorised",
                )
        elif self._state.adding and self.fica_compliant:
            # Check if FICA compliance is being set on the first save.

            raise ValidationError(
                _("You are not authorized to set a client's FICA compliance settings."),
                code="not_authorised",
            )

    def clean(self):
        super().clean()

        self._validate_fica_compliant_permissions()

    def save(
        self, force_insert=False, force_update=False, using=None, update_fields=None
    ):

        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=update_fields,
        )

        self.Meta._fica_changed = (
            self.change_tracker.has_changed("fica_compliant") is True
        )

        try:
            bank_account_changed = self.change_tracker.has_changed("bank_account_id")

            if bank_account_changed:
                transaction.on_commit(self.client._send_bank_detail_change_notification)
        except Client.DoesNotExist:
            # This juristic person has no client
            pass

    def __str__(self):
        return self.get_full_name()

    class Meta:
        abstract = True
        _fica_changed = (
            False  # Whether this record was FICA'd on the previous save or not
        )


class IdentifierType(AuditedModel, DateFramedModel, HistoricalModel):
    type = models.CharField(
        _("identifier type"),
        max_length=50,
        unique=True,
        help_text=_(
            "The type of identification document that was used for the identity verification process."
        ),
    )

    luhn_formula_check = models.BooleanField(
        _("Perform Luhn formula check"),
        default=False,
        help_text=_(
            "Specifies whether this identifier should be validated using the Luhn formula. "
            "Enable for South African ID numbers."
        ),
    )

    default = models.BooleanField(
        _("is default"),
        default=False,
        help_text=_(
            "Specifies whether this value will be used as the default identifier type when "
            "creating new client accounts."
        ),
    )

    change_tracker = AuditedModelFieldTracker()

    def save(
        self, force_insert=False, force_update=False, using=None, update_fields=None
    ):
        with transaction.atomic():
            if self.default:
                # Trying to set this as the default identifier type
                try:
                    current_default = IdentifierType.objects.select_for_update().get(
                        default=True
                    )
                    if current_default.id != self.id:
                        # Another default value has already been specified - un-set it first.
                        current_default.default = False
                        current_default.save()
                except IdentifierType.DoesNotExist:
                    # No other values set as default, continue.
                    pass

            super().save(
                force_insert=force_insert,
                force_update=force_update,
                using=using,
                update_fields=update_fields,
            )

    def __str__(self):
        string_representation = f"{self.type}"

        if self.luhn_formula_check:
            string_representation += " (checked)"

        if self.default:
            string_representation += " (default)"

        return string_representation


class Individual(JuristicPersonModel, HistoricalModel):
    identifier = models.CharField(
        _("identifier"),
        unique=True,
        max_length=20,
        help_text=_("Required. A valid number for the chosen identifier type."),
    )

    identifier_type = models.ForeignKey(
        IdentifierType,
        default=get_default_id_type,
        on_delete=models.PROTECT,
        help_text=_(
            "The type of identification document that was used to verify the identity of the client."
        ),
    )

    date_of_birth = models.DateField(
        _("date of birth"),
        help_text=_("Required. Should correspond with ID number (if provided)."),
    )

    date_of_death = models.DateField(
        _("date of death"),
        null=True,
        blank=True,
        help_text=_("For estates only: date on which this person died."),
    )

    date_of_insolvency = models.DateField(
        _("date of insolvency"),
        null=True,
        blank=True,
        help_text=_(
            "For insolvent estates only: date on which this person was declared insolvent."
        ),
    )

    nationality = CountryField(
        _("nationality"),
        default="ZA",
        max_length=2,
        help_text=_(
            "Required. The country of which this client is a naturalized citizen."
        ),
    )

    RACE_CHOICES = Choices(
        "Black",
        "Coloured",
        "Indian",
        "White",
        "Other",
    )

    race = models.CharField(
        _("race"),
        choices=RACE_CHOICES,
        max_length=30,
        default=None,
        blank=True,
        null=True,
        help_text=(
            "Please select your race. If it is not existent in the drop-down, select Other"
        ),
    )

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        verbose_name = _("individual")
        verbose_name_plural = _("individuals")

    @property
    def is_deceased(self):
        return self.date_of_death is not None

    @property
    def is_insolvent(self):
        return self.date_of_insolvency is not None

    @property
    def name_prefix(self):
        prefix = ""
        if self.is_deceased:
            prefix = "Estate Late: "
        if self.is_insolvent:
            prefix += "Insolvent Estate: "
        return prefix

    def get_short_name(self):
        safe_name = re.sub(
            r"^estate late[:]?",
            "",
            self.contact.get_short_name(),
            flags=re.IGNORECASE,
        ).strip()

        return f"{self.name_prefix}{safe_name}"

    def get_full_name(self):
        safe_name = re.sub(
            r"^estate late[:]?",
            "",
            self.contact.get_full_name(),
            flags=re.IGNORECASE,
        ).strip()

        return f"{self.name_prefix}{safe_name}"

    def _check_identifier(self):
        """ Check South African ID numbers """
        # Ref: http://www.sadev.co.za/content/what-south-african-id-number-made
        # SA ID Number has to be 13 digits long
        match = re.search(
            r"^(?P<year>\d{2})(?P<month>\d{2})(?P<day>\d{2})\d\d{6}$",
            force_text(self.identifier),
        )
        # match = pattern.match(str(self.identifier))

        if match is None:
            raise ValidationError(
                _("Invalid ID number. '%(id)s' should be 13 digits long."),
                code="invalid_id",
                params={"id": self.identifier},
            )

        # Check that the date is valid
        try:
            datetime.datetime.strptime(force_text(self.identifier)[0:6], "%y%m%d")
        except ValueError:
            raise ValidationError(
                _("Invalid ID number. %(date)s is not a valid date"),
                code="invalid_id_date",
                params={"date": str(self.identifier)[0:6]},
            )

        # Check the gender
        if int(self.identifier[6:10]) < 5000:
            gender = "F"  # noqa
        else:
            gender = "M"  # noqa

        # Check country ID for citizenship
        if int(self.identifier[10:11]) == 0:
            citizen = True  # noqa
        else:
            citizen = False  # noqa

        # Apply Luhn formula for check-digits
        check_sum = 0
        multiplier = 1

        for i in range(0, 13):
            temp_total = int(self.identifier[i]) * multiplier

            if temp_total > 9:
                temp_total = int(str(temp_total)[0]) + int(str(temp_total)[1])

            check_sum = check_sum + temp_total
            if multiplier % 2 == 0:
                multiplier = 1
            else:
                multiplier = 2

        if (check_sum % 10) != 0:
            raise ValidationError(
                _("Invalid ID number. '%(id)s' does not pass Luhn formula check."),
                code="luhn_check_failure",
                params={"id": self.identifier},
            )

        return True

    def clean(self):
        super().clean()

        if self.identifier_type.luhn_formula_check:
            self._check_identifier()


class Company(JuristicPersonModel, HistoricalModel):
    registration_number = models.CharField(
        _("registration number"),
        unique=True,
        max_length=20,
        help_text=_("Required. Company registration number. Must be unique."),
    )

    name = models.CharField(
        _("company name"),
        max_length=255,
        help_text=_("Required. Registered name of this company."),
    )

    tax_year_end = YearlessDateField(
        _("tax year end"),
        blank=True,
        null=True,
        help_text=_("Financial year-end for this company. Usually 28 February"),
    )

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        verbose_name = _("company")
        verbose_name_plural = _("company")

    @property
    def identifier(self):
        return self.registration_number

    def get_short_name(self):
        return self.get_full_name()

    def get_full_name(self):
        if self.name:
            return self.name
        else:
            return JuristicPersonModel.DEFAULT_NAME


# Only sane way to customize a field of the superclass.
Company._meta.get_field("contact").help_text = _(
    "Required. The person that is the main contact for this company."
)


class Trust(JuristicPersonModel, HistoricalModel):
    trust_number = models.CharField(
        _("trust number"),
        unique=True,
        max_length=20,
        help_text=_("Required. Trust number. Must be unique."),
    )

    name = models.CharField(
        _("trust name"),
        max_length=255,
        help_text=_("Required. Registered name of this trust."),
    )

    tax_year_end = YearlessDateField(
        _("tax year end"),
        blank=True,
        null=True,
        help_text=_("Financial year-end for this trust. Usually 28 February"),
    )

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        verbose_name = _("trust")
        verbose_name_plural = _("trust")

    def get_short_name(self):
        return self.get_full_name()

    def get_full_name(self):
        if self.name:
            if not self.name.lower().endswith("trust"):
                return f"{self.name} Trust"

            return self.name
        else:
            return JuristicPersonModel.DEFAULT_NAME

    @property
    def identifier(self):
        return self.trust_number


# Customize field of a superclass.
Trust._meta.get_field("contact").help_text = _(
    "Required. The person that is the main contact for this trust."
)

JURISTIC_PERSON_INDIVIDUAL = (
    f"juristic_person_{Individual._meta.verbose_name.title().lower()}"
)
JURISTIC_PERSON_COMPANY = (
    f"juristic_person_{Company._meta.verbose_name.title().lower()}"
)
JURISTIC_PERSON_TRUST = f"juristic_person_{Trust._meta.verbose_name.title().lower()}"


class JuristicPersonMixin:
    """
    Convenience class for models that keep references to subclasses of JuristicPersonModel.

    Useful for quickly determining which type of JuristicPerson has been set.
    """

    juristic_person_individual = None
    juristic_person_company = None
    juristic_person_trust = None

    @classmethod
    def get_configured_person_types(cls):
        return [
            name
            for name in JuristicPersonMixin.__dict__.keys()
            if (
                name.startswith("juristic_person_")
                and not (name.endswith("_id") or name.endswith("_field_name"))
            )
        ]

    @property
    def type(self):
        return self.juristic_person.type

    @property
    def juristic_person(self):
        return getattr(self, self.juristic_person_field_name)

    @juristic_person.setter
    def juristic_person(self, value):
        # Clear existing attributes
        for person_type in self.get_configured_person_types():
            setattr(self, person_type, None)

        if value is None:
            # Nothing more to do
            return

        # Set new attribute
        if type(value) is Individual:
            self.juristic_person_individual = value

        elif type(value) is Company:
            self.juristic_person_company = value

        elif type(value) is Trust:
            self.juristic_person_trust = value

        else:
            raise ValidationError(
                _("Unknown juristic person type '%(juristic_person)s'"),
                code="invalid_juristic_person",
                params={"juristic_person": value},
            )

    @property
    def juristic_person_field_name(self):
        active_person_types = []

        for person_type in self.get_configured_person_types():
            if getattr(self, person_type) is not None:
                active_person_types.append(person_type)

        if len(active_person_types) != 1:
            raise ValidationError(
                _("Could not determine juristic person type for client"),
                code="invalid_juristic_person",
            )

        return active_person_types[0]

    @property
    def is_individual(self):
        return self.juristic_person_individual is not None

    @property
    def is_company(self):
        return self.juristic_person_company is not None

    @property
    def is_trust(self):
        return self.juristic_person_trust is not None


class ClientGroup(AuditedModel, DateFramedModel, HistoricalModel):
    name = models.CharField(
        _("name"),
        unique=True,
        max_length=50,
        help_text=_("The client group name. Must be unique."),
    )

    default = models.BooleanField(
        _("is default"),
        default=False,
        help_text=_(
            "Specifies whether this value will be used as the default client group when creating new client accounts."
        ),
    )

    change_tracker = AuditedModelFieldTracker()


    def save(
        self, force_insert=False, force_update=False, using=None, update_fields=None
    ):
        with transaction.atomic():
            if self.default:
                # Trying to set this as the default client group
                try:
                    current_default = ClientGroup.objects.select_for_update().get(
                        default=True
                    )
                    if current_default.id != self.id:
                        # Another default value has already been specified - un-set it first.
                        current_default.default = False
                        current_default.save()
                except ClientGroup.DoesNotExist:
                    # No other values set as default, continue.
                    pass

            super().save(
                force_insert=force_insert,
                force_update=force_update,
                using=using,
                update_fields=update_fields,
            )

    def __str__(self):
        string_representation = f"{self.name}"

        if self.default:
            string_representation += " (default)"

        return string_representation


class Client(AuditedModel, DateFramedModel, UUIDModel, HistoricalModel, JuristicPersonMixin):
    CHANNEL_CHOICES = Choices(
        ("P", _("Phone")), ("E", _("Email")), ("W", _("Web")), ("O", _("Other"))
    )

    REGISTRY_STATUS_CHOICES = Choices(
        (0, "pending", _("Pending")),
        (1, "approved", _("Approved")),
        (2, "duplicate", _("Duplicate")),
    )
    MODE_OF_MANDATE_SIGNATURE_CHOICES = Choices(
        ("Digital", _("Digital")),
        ("Manual", _("Manual"))
    )

    DEFAULT_DWT_PERCENTAGE = 20

    user = models.ForeignKey(
        django_settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="clients",
        help_text=_("The user account that this account is linked to."),
    )

    channel = models.CharField(
        _("channel"),
        max_length=1,
        choices=CHANNEL_CHOICES,
        default=CHANNEL_CHOICES.E,
        help_text=_("The channel that this client used to register their account."),
    )

    client_id = models.CharField(
        _("registry client ID"),
        unique=True,
        db_index=True,
        max_length=10,
        blank=True,
        null=True,
        validators=[isdigit],
        help_text=_("The unique client identifier that was assigned by the registry."),
    )

    client_group = models.ForeignKey(
        ClientGroup,
        default=get_default_client_group,
        on_delete=models.PROTECT,
        help_text=_(
            "The type of account that this client has. Determines monthly admin and trading fees."
        ),
    )

    dwt_exemption_code = models.CharField(
        _("DWT exemption code"),
        blank=True,
        null=True,
        max_length=7,
        help_text=_(
            "Dividend withholding tax exemption code. Usually not applicable for individuals "
            "and '64F(a)' for companies ."
        ),
    )

    dwt_percentage = models.IntegerField(
        _("DWT percentage"),
        blank=True,
        null=True,
        default=DEFAULT_DWT_PERCENTAGE,
        help_text=_(
            "Dividend withholding tax percentage. Usually '20' (default) for individuals and '0' for companies."
        ),
    )

    # TODO: Is there a better approach for referencing either an individual or organisation?
    # see: https://lukeplant.me.uk/blog/posts/avoid-django-genericforeignkey/
    juristic_person_individual = models.OneToOneField(
        Individual,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="client",
        help_text=_(
            "The person that this client account is registered for (only valid for individuals)."
        ),
    )

    juristic_person_company = models.OneToOneField(
        Company,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="client",
        help_text=_(
            "The company that this client account is registered for (only valid for organizations)."
        ),
    )

    juristic_person_trust = models.OneToOneField(
        Trust,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="client",
        help_text=_(
            "The trust that this client account is registered for (only valid for trusts)."
        ),
    )

    terms_accepted = models.BooleanField(
        _("terms accepted"),
        default=False,
        help_text=_(
            "Indicates whether this client as accepted the terms and conditions. "
            "Should not be set manually unless a voice recording is also available."
        ),
    )

    registry_sync_active = models.BooleanField(
        _("registry sync active"),
        default=False,
        help_text=_(
            "Indicates whether this client record should be synced with the registry. "
            "WARNING: will overwrite ALL client information at registry if active!"
        ),
    )

    registry_status = models.SmallIntegerField(
        _("registry approval status"),
        choices=REGISTRY_STATUS_CHOICES,
        default=REGISTRY_STATUS_CHOICES.pending,
        help_text=_(
            "Required. The current approval status of this client record at the registry."
        ),
    )

    mandate_approved_at = models.DateTimeField(
        _("Mandate approved at"),
        null=True,
        blank=True,
        help_text="Please sign the client mandate."
    )

    pip_status = models.BooleanField(
        _("pip status"),
        null=True,
        blank=True,
        help_text=_(
            "Indicates whether this client is a Prominent-Influential-Person."
        )
    )

    referred_by = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        to_field='id',
        null=True,
        blank=True,
        help_text=_("The client who referred this client."),
    )

    date_referred = models.DateTimeField(
        _("Date referred this client was referred to the platform"),
        null=True,
        blank=True,
    )

    mandate_signature_mode = models.CharField(
        _("Mandate signature mode"),
        choices=MODE_OF_MANDATE_SIGNATURE_CHOICES,
        max_length=20,
        null=True,
        blank=True,
        help_text=_("The mode of signature of the client mandate (Digital / Manual) ")
    )

    registry_sync_time = models.DateTimeField(editable=False, null=True)

    change_tracker = AuditedModelFieldTracker()

    objects = ClientQueryset.as_manager()

    class Meta:
        verbose_name = _("client")
        verbose_name_plural = _("clients")
        # TODO: add DB constraint on juristic_person when available in next django release
        # See: https://docs.djangoproject.com/en/dev/ref/models/check-constraints/
        # constraints = [
        #     models.CheckConstraint(models.Q(age__gte=18), 'age_gte_18'),
        # ]

        permissions = [("approve_client", "Can approve client")]

    @property
    def is_registry_approved(self):
        return self.registry_status == self.REGISTRY_STATUS_CHOICES.approved

    @property
    def has_been_synced(self):
        """
        Checks whether this client has been synced to the registry.

        Compares the 'modified' attribute of this client model, and the
        'modified' attribute of any related models, to the last
        successful sync time as represented by the 'registry_sync_time'
        timestamp.

        :return: True if changes to this client, and all of its related
        models, have successfully been synced to the registry, False otherwise.
        """
        # TODO: This logic is dependent on a remote server's clock, which might not be reliable
        # Strip time to minutes only for a realistic comparison due to different times by different libraries and
        # to reduce a chance of function recursion
        registry_sync_time_without_seconds= self.registry_sync_time.strftime('%Y-%m-%d %H:%M') if self.registry_sync_time else None
        modified_without_seconds = self.modified.strftime('%Y-%m-%d %H:%M') if self.modified else None
        related_models_modified_without_seconds = utils.get_latest_modified_time(self).strftime('%Y-%m-%d %H:%M')

        if registry_sync_time_without_seconds is None or registry_sync_time_without_seconds < modified_without_seconds:
            # Client has changed, don't need to look any further.
            logger.info(f"The registry sync time is {self.registry_sync_time} "
                        f"and stripped off time is {registry_sync_time_without_seconds}")
            logger.info(f"The last modified time is {self.modified} and stripped off time is {modified_without_seconds}")
            return False

        # Also check if any related models have changed since last sync.
        return registry_sync_time_without_seconds >= related_models_modified_without_seconds

    @property
    def account(self):
        # Convenience property for obtaining the related Account.
        # TODO: Add support for multiple accounts per client?
        if not self.pk: # Resolve Django Upgrade error where it requires the primary key to be present before
            return None # accessing the relationship.
        return self.accounts.first()

    @cached_property  # Safe to cache as Accounts.save() will invalidate cache
    def account_id(self):
        # Convenience property for obtaining the related Account's ID.
        # TODO: Add support for multiple accounts per client?
        try:
            return self.account.id
        except AttributeError:
            # No Account linked to this Client yet
            return None

    @property
    def cash_balance(self):
        """
        :return: Total cash balance, defined as:

            1.) The Client's registry cash balance; plus

            2.) Any pending cash instructions that have been loaded on our backend.
        """
        if self.account:
            cash_balance = self.account.balance
        else:
            cash_balance = Decimal(0.00)

        return (
            cash_balance
            + (self.pending_deposits or Decimal(0.00))
            + (self.pending_withdrawals or Decimal(0.00))
        )

    @property
    def cash_available_to_trade(self):
        """
        :return: The amount of cash that is actually available to trade at this moment, defined as:

            1.) The amount of cash available at the registry; less

            2.) Any pending withdrawal instructions that have already been submitted (but for which a registry sync
                has not been done since it was processed); and

            3.) Any cash that is locked due to new 'Buy' orders that have not been synced with the registry yet.
        """
        if self.account:
            return (
                self.account.available
                + self.pending_withdrawals
                - self.account.broker_locked
            )
        else:
            return Decimal(0.00)

    @property
    def positions(self):
        """
        :return: A Queryset of Position instances for this client.
        """
        from sharekiosk_backend.registry.models import Position

        if not self.account:
            # Shortcut: can't have any linked Positions
            return Position.objects.none()

        return Position.objects.filter(account_id=self.account_id)

    @property
    def referral_code(self):
        """
        :return: This returns the referral code for this client.
        """
        return f'REF-{self.id}'

    def registry_cash_available_perc(self):
        """
        :return: The available registry cash, expressed as a percentage of total cash holdings.
        """
        try:
            return utils.round_decimal(self.account.available / self.cash_balance) * 100
        except (
            decimal.DivisionUndefined,
            decimal.DivisionByZero,
            decimal.InvalidOperation,
            TypeError,  # cash_holdings is None
            AttributeError,  # self.account is None
        ):
            return Decimal(0.00)

    def registry_cash_locked_perc(self):
        """
        :return: Locked cash as a percentage of total cash.
        """
        try:
            return abs(
                utils.round_decimal(self.account.locked / self.cash_balance) * 100
            )
        except (
            decimal.DivisionUndefined,
            decimal.DivisionByZero,
            decimal.InvalidOperation,
            TypeError,  # cash_holdings is None
            AttributeError,  # self.account is None
        ):
            return Decimal(0.00)

    @property
    def pending_deposits(self):
        """
        :return: Total value of all pending cash deposit instructions.
        """
        if not self.account_id:
            # No Account linked to this Client yet
            return CashInstruction.objects.none()

        return CashInstruction.objects.unreconciled_deposits(self.account_id)

    def pending_deposits_perc(self):
        """
        :return: The total value of pending cash deposit instructions as a percentage of total cash.
        """
        try:
            return abs(
                utils.round_decimal(self.pending_deposits / self.cash_balance) * 100
            )
        except (
            decimal.DivisionUndefined,
            decimal.DivisionByZero,
            decimal.InvalidOperation,
        ):
            return Decimal(0.00)

    @property
    def pending_withdrawals(self):
        """
        :return: Total value of all pending cash withdrawal instructions.
        """
        if not self.account_id:
            # No Account linked to this Client yet
            return CashInstruction.objects.none()

        return CashInstruction.objects.unreconciled_withdrawals(self.account_id)

    def pending_withdrawals_perc(self):
        """
        :return: The total value of pending cash withdrawal instructions as a percentage of total cash.
        """
        try:
            return abs(
                utils.round_decimal(self.pending_withdrawals / self.cash_balance) * 100
            )
        except (
            decimal.DivisionUndefined,
            decimal.DivisionByZero,
            decimal.InvalidOperation,
            TypeError,  # cash_holdings is None
        ):
            return Decimal(0.00)

    @property
    def new_instruction_count(self):
        try:
            return self.account.instructions.filter(
                status=CashInstruction.STATUS_CHOICES.new
            ).count()
        except AttributeError as e:
            if self.account:
                # Something else went wrong - re-raise
                raise e

            # No Account linked to this Client yet
            return 0

    @property
    def processing_instruction_count(self):
        try:
            return self.account.instructions.filter(
                Q(status=CashInstruction.STATUS_CHOICES.pending)
                | Q(status=CashInstruction.STATUS_CHOICES.processed)
            ).count()
        except AttributeError as e:
            if self.account:
                # Something else went wrong - re-raise
                raise e

            # No Account linked to this Client yet
            return 0

    @property
    def booked_orders_count(self):
        try:
            return self.account.orders.filter(
                status=MarketOrder.STATUS_CHOICES.booked
            ).count()
        except AttributeError as e:
            if self.account:
                # Something else went wrong - re-raise
                raise e

            # No Account linked to this Client yet
            return 0

    @property
    def processing_orders_count(self):
        try:
            return self.account.orders.filter(
                Q(status=MarketOrder.STATUS_CHOICES.pending)
                | Q(status=MarketOrder.STATUS_CHOICES.submitted)
            ).count()
        except AttributeError as e:
            if self.account:
                # Something else went wrong - re-raise
                raise e

            # No Account linked to this Client yet
            return 0

    @property
    def failed_orders_count(self):
        try:
            return self.account.orders.filter(
                status=MarketOrder.STATUS_CHOICES.failed
            ).count()
        except AttributeError as e:
            if self.account:
                # Something else went wrong - re-raise
                raise e

            # No Account linked to this Client yet
            return 0

    def get_short_name(self):
        return self.juristic_person.get_short_name()

    def get_full_name(self):
        return self.juristic_person.get_full_name()

    def get_absolute_url(self):
        return reverse("clients:detail", kwargs={"uuid": self.uuid})

    def _validate_registry_sync_permissions(self):
        current_user = get_current_authenticated_user()

        if not current_user or current_user.has_perm("clients.approve_client"):
            # Nothing to do
            return

        if self.change_tracker.saved_data:
            # Check if registry syncing settings are being changed.
            saved_status = self.change_tracker.saved_data["registry_sync_active"]
            new_status = self.change_tracker.instance.registry_sync_active

            if saved_status != new_status:
                raise ValidationError(
                    _(
                        "You are not authorized to change a client's registry syncing settings."
                    ),
                    code="not_authorised",
                )
        elif self._state.adding and self.registry_sync_active:
            # Check if attempt is being made to enable registry syncing on the first save.
            raise ValidationError(
                _(
                    "You are not authorized to set a client's registry syncing settings on the first save."
                ),
                code="not_authorised",
            )

    def _validate_dwt_exemption_codes(self):
        if (
            self.dwt_exemption_code in validators.EMPTY_VALUES
            and self.dwt_percentage != self.DEFAULT_DWT_PERCENTAGE
        ):
            raise ValidationError(
                {
                    "dwt_exemption_code": ValidationError(
                        _(
                            "You need to provide an exemption code if a different withholding tax percentage "
                            "should apply than the standard '%(dwt_percentage)d'."
                        ),
                        code="invalid_dwt_code",
                        params={"dwt_percentage": self.DEFAULT_DWT_PERCENTAGE},
                    )
                }
            )

    def _send_bank_detail_change_notification(self):
        broker = db_connection.tenant
        account = self.juristic_person.bank_account

        email_template = "clients/email/bank_account_change_notification"

        message = (
            f"{broker.name} service desk: your bank details were changed:\n"
            f"Acc # {account.account_number}\n"
            f"{account.bank_name}\n"
            f"Not you? Dial {broker.support_phone} for assistance."
        )

        clickatell.tasks.send_text_message.send(self.id, message)

        ctx = {"broker": broker, "client": self, "account": account}

        get_adapter().send_mail(email_template, self.user.email, ctx)

    def clean(self):
        super().clean()

        self._validate_registry_sync_permissions()
        self._validate_dwt_exemption_codes()

    def save(
        self, force_insert=False, force_update=False, using=None, update_fields=None, *args, **kwargs
    ):
        self.full_clean()

        if self.juristic_person is None:
            raise ValidationError(
                _("No juristic person has been set for client '%(person)s'."),
                code="no_juristic_person",
                params={"person": self},
            )

        is_new_client = self._state.adding is True
        is_registered_via_portal = self.channel == self.CHANNEL_CHOICES.W

        if is_new_client is True:
            # Pre-save: ensure that user info is up to date
            self._update_user_name_info()

        system_modified = kwargs.pop('system_modified', False)
        self.system_modified = system_modified

        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=update_fields,
            *args,
            **kwargs,
        )

        post_save_activities = []

        # Post save: send notification emails
        if is_new_client is True:
            # Email to confirm email address
            post_save_activities.append(self._send_confirmation_email)
            if not is_registered_via_portal:
                # Send initial passwords to all clients that we registered on the backend
                post_save_activities.append(self._send_initial_password)

            # Let team know that a new client has registered via the portal
            post_save_activities.append(self._send_team_new_account_notification)

        is_new_fica = (
            self.juristic_person.fica_compliant is True
            and self.juristic_person.fica_changed is True
        )

        is_new_approval = (
            self.registry_status == self.REGISTRY_STATUS_CHOICES.approved
            and self.change_tracker.has_changed("registry_status")
        )

        is_new_activation = self.user.is_active is True and (
            (
                self.registry_status == self.REGISTRY_STATUS_CHOICES.approved
                and is_new_fica
            )
            or (self.juristic_person.fica_compliant is True and is_new_approval)
        )

        if is_new_activation:
            # Account just activated!
            post_save_activities.append(self._send_account_activation_email)

        if self.registry_sync_active:
            # Update registry client record
            post_save_activities.insert(0, self._update_registry_client_record)
            if not self.account:
                # Create an Account for Client if it does not have one already.
                post_save_activities.insert(0, self._initialize_account)

        if is_new_approval:
            # Account just approved!
            post_save_activities.append(self._send_team_registry_approved_notification)
            post_save_activities.insert(1, self._trigger_registry_sync)

        if post_save_activities:
            transaction.on_commit(partial(self._do_post_save, post_save_activities))

    def _do_post_save(self, activities):
        for activity in activities:
            activity()

    def _trigger_registry_sync(self):
        from sharekiosk_backend.registry import tasks as registry_tasks

        broker = db_connection.tenant

        registry_tasks.get_registry_records.send_with_options(
            kwargs={
                "broker_ids": [broker.registry_id],
                "account_ids": [self.account_id],
            }
        )

    def _initialize_account(self):
        from ..registry.models import Account

        account = Account(
            client=self,
            balance=Decimal(0.00),
            available=Decimal(0.00),
            locked=Decimal(0.00),
            # Set to Unix epoch time so that a sync will always be triggered on the first attempt.
            last_update_time=datetime.datetime.fromtimestamp(0, tz=django_settings.DEFAULT_UTC_TIMEZONE),
        )

        account.save()

    def _send_initial_password(self):
        password = Faker().word(ext_word_list=None)
        get_adapter().set_password(self.user, password)

        broker = db_connection.tenant

        clickatell.tasks.send_text_message.send(
            self.id,
            f"{db_connection.tenant.name} service desk: Your initial password is: {password}."
            f"\n\nPlease log on to {broker.trading_url} or dial "
            f"{broker.support_phone} for assistance.",
        )

    def _update_registry_client_record(self, do_create: bool = None):
        """
        Update the registry whenever a model is saved.
        """
        from sharekiosk_backend.registry import tasks as registry_tasks

        broker = db_connection.tenant

        if do_create is None:
            # Check if this client record has been synced before.
            do_create = not self.client_id and self.registry_sync_time is None

        registry_tasks.sync_registry_client_record.send_with_options(
            args=(self.id, broker.registry_id, do_create),
            delay=utils.delay_to_registry_available(),
        )

    def _update_user_name_info(self):
        # Initializes user model with first and last names from client contact.
        if self.user.first_name in EMPTY_VALUES and self.user.last_name in EMPTY_VALUES:
            self.user.first_name = self.juristic_person.contact.first_name
            self.user.last_name = self.juristic_person.contact.last_name

    def _send_confirmation_email(self):
        # Email confirming that registration process has started.
        qs = EmailConfirmation.objects.all_valid()
        qs = qs.select_related("email_address__user")

        try:
            # See if there are any existing email confirmations for the newly registered user (unlikely)
            email_confirmation = qs.get(email_address__user_id=self.user_id)
        except EmailConfirmation.DoesNotExist:
            # Confirmation does not exist, create it now.
            email_address = EmailAddress.objects.get_for_user(
                self.user, self.user.email
            )
            email_confirmation = EmailConfirmation.create(email_address)

        email_confirmation.send(None, True)

    def _send_account_activation_email(self):
        # Email confirming that account has been activated and is ready to be traded.
        broker = db_connection.tenant
        ctx = {"broker": broker, "client": self}

        email_template = "account/email/account_activation"

        get_adapter().send_mail(email_template, self.user.email, ctx)

    def _send_team_new_account_notification(self):
        # Email notifying team members that a new account has been opened.
        broker = db_connection.tenant
        ctx = {"broker": broker, "client": self}

        email_template = "clients/email/new_client_team_notification"

        users = auth_utils.get_new_client_notification_recipients()
        for user in users:
            user_name = user.get_short_name()
            if user_name == JuristicPersonModel.DEFAULT_NAME:
                user_name = "team member"

            ctx["user_name"] = user_name
            ctx[
                "client_detail_url"
            ] = f"{django_settings.STATIC_URL_PREFIX}{self.get_absolute_url()}"

            get_adapter().send_mail(email_template, user.email, ctx)

    def _send_team_registry_approved_notification(self):
        # Email notifying team members that a client account has just been approved by the registry.
        broker = db_connection.tenant
        ctx = {"broker": broker, "client": self}

        email_template = "clients/email/new_registry_approval_team_notification"

        users = auth_utils.get_client_registry_approval_notification_recipients()
        for user in users:
            user_name = user.get_short_name()
            if user_name == JuristicPersonModel.DEFAULT_NAME:
                user_name = "team member"

            ctx["user_name"] = user_name
            ctx[
                "client_detail_url"
            ] = f"{django_settings.STATIC_URL_PREFIX}{self.get_absolute_url()}"

            get_adapter().send_mail(email_template, user.email, ctx)

    def __str__(self):
        return f"Client {self.pk}"

    @property
    def get_display_name(self):
        name = (
            JuristicPersonModel.DEFAULT_NAME
            if self.juristic_person is None
            else self.get_full_name()
        )
        return name


class DocumentType(AuditedModel, DateFramedModel):
    from simple_history.models import HistoricalRecords

    type = models.CharField(
        _("document type"),
        unique=True,
        max_length=50,
        help_text=_("Required. Name for this document type."),
    )

    juristic_person_type = models.ManyToManyField(
        ContentType,
        blank=True,
        limit_choices_to=(
            Q(
                model__in=[
                    model_name.split("_")[-1]
                    for model_name in JuristicPersonMixin.get_configured_person_types()
                ]
            )
        ),
        help_text=_(
            "The client type that this document is applicable for. Leave blank for 'All'."
        ),
    )

    filter_string = models.CharField(
        _("filter string"),
        null=True,
        blank=True,
        max_length=150,
        help_text=_(
            "Comma separated list of filters to apply in determining if the document type should be "
            " a selectable option for the specified client type(s). "
            "Example: 'date_of_death' if the model should have a date_of_death field specified."
        ),
    )

    required = models.BooleanField(
        _("required"),
        default=False,
        help_text=_(
            "Specifies if this type of document is required for the specified client types(s). This check will be "
            "performed together with 'filter string' above (i.e. 'required' will have no effect if the filter check "
            "is not successful as well)."
        ),
    )
    history = HistoricalRecords(m2m_fields=[juristic_person_type])

    change_tracker = AuditedModelFieldTracker()

    objects = DocumentTypeQueryset.as_manager()

    def __str__(self):
        string_representation = f"{self.type}"

        if self.required:
            string_representation += " (required)"

        string_representation += " ("

        person_types = self.juristic_person_type.all()
        for person_type in person_types:
            string_representation += f"{person_type}, "

        if self.filter_string and len(self.filter_string) > 0:
            string_representation = string_representation[:-2]
            string_representation += f" if {self.filter_string}  "

        # Remove placeholders
        string_representation = string_representation[:-2]

        if string_representation.find("(") != -1 and string_representation[-1] != ")":
            # Close brackets
            string_representation += ")"

        return string_representation


def get_fica_document_path(instance, filename):
    """
    Get the upload path for a juristic person's FICA files.

    Files will be saved in in a subdirectory of '/fica', based on the juristic person's identifier, and with a
    timestamp prefixed to the filename.

    :param instance: The Document that is being saved. Note that it is assumed that at least one of the instance's
    juristic person fields will be set.
    :param filename: Name of the file.
    :return: A path of the format 'fica/<juristic-person-type>/<juristic-person-identifier>/<timestamp>-<filename>/'
    """
    return (
        f"fica/{instance.juristic_person._meta.model_name}/{slugify(instance.juristic_person.identifier)}/"
        f"{datetime.datetime.now().strftime('%Y%m%d%H%M%S')}-{filename}"
    )


class Document(AuditedModel, UUIDModel, JuristicPersonMixin, HistoricalModel):
    STATUS_CHOICES = Choices(
        ("N", _("New")), ("V", _("Verified")), ("P", _("Pending")), ("R", _("Rejected"))
    )

    type = models.ForeignKey(
        DocumentType,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        help_text=_("The type category for this document."),
    )

    file = models.FileField(
        _("file"),
        upload_to=get_fica_document_path,
        help_text=_("The soft copy file for this document."),
    )

    status = models.CharField(
        _("status"),
        choices=STATUS_CHOICES,
        default=STATUS_CHOICES.N,
        max_length=1,
        blank=True,
        help_text=_("The current approval status of this document."),
    )

    juristic_person_individual = models.ForeignKey(
        Individual,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="documents",
        help_text=_("The individual that this document is for."),
    )

    juristic_person_company = models.ForeignKey(
        Company,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="documents",
        help_text=_("The company that this document is for."),
    )

    juristic_person_trust = models.ForeignKey(
        Trust,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="documents",
        help_text=_("The trust that this document is for."),
    )

    change_tracker = AuditedModelFieldTracker()

    def __str__(self):
        return f"{self.file}"


@receiver(post_save, sender=Document)
def create_broker_account_number(sender, instance, created, **kwargs):
    """
    A post save signal to create a broker account for a verified identity document.

    :param sender: Model
    :param instance: Last saved record
    :param created: Flag if the record was created
    :param kwargs:
    :return: None
    """
    if created:
        identity_id = DocumentType.objects.get(type='Identity document')
        last_created = Document.objects.values("juristic_person_individual_id", "type", "status").get(id=instance.id)
        if last_created["type"] == identity_id.id:
            if last_created["juristic_person_individual_id"]:
                client = Client.objects.all().get(
                    juristic_person_individual=last_created["juristic_person_individual_id"])
                client_id = Client.objects.values("id").get(
                    juristic_person_individual=last_created["juristic_person_individual_id"])
                if last_created["status"] == 'V':
                    if not Account.objects.filter(client_id=client_id["id"]).exists():
                        balance = 0.00
                        available = 0.00
                        locked = 0.00
                        localtime = timezone.localtime()
                        new_account = Account(client=client, balance=balance, locked=locked,
                                              available=available, last_update_time=localtime)
                        new_account.save()


class CashInstruction(AuditedModel, HistoricalModel):
    TYPE_CHOICES = Choices((1, "deposit", _("Deposit")), (2, "withdraw", _("Withdraw")))

    STATUS_CHOICES = Choices(
        (1, "new", _("New")),
        (2, "pending", _("Pending")),
        (3, "processed", _("Processed")),
        (4, "reconciled", _("Reconciled")),
        (5, "cancelled", _("Cancelled")),
        (6, "failed", _("Failed")),
        (7, "rejected", _("Rejected")),
    )

    type = models.IntegerField(
        _("transaction type"),
        choices=TYPE_CHOICES,
        help_text=_("Required. The type of transaction to be processed."),
    )

    account = models.ForeignKey(
        "registry.Account",
        on_delete=models.PROTECT,
        related_name="instructions",
        help_text=_("The account that this instruction is for."),
    )

    registry_id = models.CharField(
        _("registry ID"),
        max_length=36,
        blank=True,
        default="",
        db_index=True,
        help_text=_(
            "The unique ID for this instruction that was assigned by the registry."
        ),
    )

    amount = models.DecimalField(
        _("amount"),
        decimal_places=2,
        max_digits=18,
        help_text=_("Required. The amount that this instruction is for."),
    )

    reference = models.CharField(
        _("reference number"),
        max_length=36,
        blank=True,
        default="",
        help_text=_(
            "The reference number assigned by the broker for this instruction."
        ),
    )

    status = models.IntegerField(
        _("status"),
        choices=STATUS_CHOICES,
        default=1,
        help_text=_("Required. Status of the instruction."),
    )

    status_message = models.CharField(
        _("status message"),
        max_length=150,
        help_text=_(
            "Required. Status message or reason received from the party that processed the instruction."
        ),
    )

    transaction_id = models.CharField(
        _("registry transaction ID"),
        max_length=36,
        blank=True,
        default="",
        help_text=_(
            "The ID of the registry transaction that this instruction resulted in."
        ),
    )
    prelist = models.BooleanField(
        _("Prelist Cash Instruction"),
        default=False,
        null=True,
        help_text=_(
            "This indicates if the cash instruction is a pre-list cash instruction."
        ),
    )

    class Meta:
        verbose_name = _("cash instruction")
        verbose_name_plural = _("cash instructions")

    change_tracker = AuditedModelFieldTracker()

    objects = CashInstructionQueryset.as_manager()

    @property
    def can_be_cancelled(self):
        return self.status in [
            CashInstruction.STATUS_CHOICES.new,
            CashInstruction.STATUS_CHOICES.pending,
        ]

    def _validate_state_transition(self):
        """
        Ensure that approval / cancellation can only be done if instruction is still 'New' (i.e. hasn't been
        submitted to the registry.

        :raises: ValidationError if the current state is not 'New'.
        """
        if self.change_tracker.saved_data:
            saved_status = self.change_tracker.saved_data["status"]
            new_status = self.change_tracker.instance.status

            if (
                new_status
                in [self.STATUS_CHOICES.pending, self.STATUS_CHOICES.cancelled]
                and saved_status != self.STATUS_CHOICES.new
            ):
                # Only 'New' instructions can be approved or cancelled.
                raise ValidationError(
                    _(
                        "Instructions that are not in a 'New' status cannot transition to a %(new_status)s status."
                    ),
                    code="status_change_not_new",
                    params={"new_status": self.STATUS_CHOICES[new_status].lower()},
                )

    def _validate_amount(self):
        if (
            self.type == self.TYPE_CHOICES.withdraw and self.amount < 0
        ):
            raise ValidationError(
                {
                    "amount": ValidationError(
                        _("Amount must be greater than 0"),
                        code="amount_less_than_zero",
                        params={"amount": self},
                    )
                }
            )

    def _validate_minimum_amount(self):
        if (
            self.type == self.TYPE_CHOICES.withdraw and
            Decimal(self.amount) <= fee_utils.return_minimum_withdrawable_amount()
        ):
            raise ValidationError(
                {
                    "amount": ValidationError(
                        _("Amount must be greater than the minimum withdrawable amount (%(withdrawable_amount)s)"),
                        code="amount_greater_than_minimum_withdrawable_amount",
                        params={
                            "withdrawable_amount": fee_utils.return_minimum_withdrawable_amount()
                        },
                    )
                }
            )

    def _validate_available_cash(self):
        try:
            if (
                self.type == self.TYPE_CHOICES.withdraw
                and self.account.client.cash_available_to_trade < abs(self.amount)
            ):
                raise ValidationError(
                    {
                        "amount": ValidationError(
                            _(
                                "Withdrawal request exceeds cash available (%(cash_available)s)."
                            ),
                            code="insufficient_funds",
                            params={
                                "cash_available": utils.round_decimal(
                                    self.account.client.cash_available_to_trade
                                )
                            },
                        )
                    }
                )
        except AttributeError:
            # No account assigned
            raise ValidationError(
                {
                    "amount": ValidationError(
                        _("No account allocated to this client record."),
                        code="insufficient_funds",
                    )
                }
            )

    def clean(self, exclude=None, validate_unique=True):
        super().clean()

        self._validate_state_transition()
        if self._state.adding is True and self.status == self.STATUS_CHOICES.new:
            # Only validate cash the first time that the cash instruction is created.
            self._validate_amount()
            self._validate_minimum_amount()
            self._validate_available_cash()

    def _set_amount_sign(self):
        """
        Ensure that deposits and withdrawals are saved as positive and negative values respectively
        """
        if (self.type == self.TYPE_CHOICES.deposit and self.amount < 0) or (
            self.type == self.TYPE_CHOICES.withdraw and self.amount > 0
        ):
            self.amount = self.amount * -1

    def save(
        self, force_insert=False, force_update=False, using=None, update_fields=None, *args, **kwargs
    ):
        self._set_amount_sign()

        if not self.reference:
            # Set unique reference number by default.
            self.reference = shortuuid.uuid()

        if self._state.adding and self.status_message in EMPTY_VALUES:
            # New instruction received - set status message
            self.status_message = _("Instruction received")
        is_new = self._state.adding
        status = self.change_tracker.saved_data.get("status", "")

        system_modified = kwargs.pop("system_modified", False)
        self.system_modified = system_modified

        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=update_fields,
            *args,
            **kwargs,
        )

        if is_new:
            #  Cash instruction was just created
            if self.status == CashInstruction.STATUS_CHOICES.new \
                and not self.type == CashInstruction.TYPE_CHOICES.withdraw:
                # It is also a 'New' instruction - send email confirmation
                if self.prelist == False:
                    transaction.on_commit(self._send_instruction_receipt_email)

        elif (
            self.type == CashInstruction.TYPE_CHOICES.deposit
            and self.change_tracker.saved_data["status"] != status
            and self.status == CashInstruction.STATUS_CHOICES.reconciled
        ):
            # Cash has just been reconciled / allocated to user's trading account
            transaction.on_commit(self._send_deposit_completed_email)

    def _send_instruction_receipt_email(self):
        # Email confirming that cash instruction is being received.
        broker = db_connection.tenant
        ctx = {"broker": broker, "instruction": self}

        email_template = "clients/email/cash_instruction_receipt"

        get_adapter().send_mail(email_template, self.account.client.user.email, ctx)

    def _send_deposit_completed_email(self):
        # Email confirming that deposit has been allocated to client's account
        broker = db_connection.tenant
        ctx = {"broker": broker, "instruction": self}

        email_template = "clients/email/deposit_completed"

        get_adapter().send_mail(email_template, self.account.client.user.email, ctx)

    def __str__(self):
        return (
            f"{self.id}: {self.get_type_display()} {utils.render_value(self.amount)} "
            f"for {self.account.client.get_full_name()}."
        )


class CashWithdrawalInstructionInfo(AuditedModel, HistoricalModel):
    cash_withdrawal_instruction = models.OneToOneField(
        CashInstruction,
        related_name="cash_withdrawal_instruction",
        on_delete=models.SET_NULL,
        help_text=_("The Cash Instruction linked to this withdrawal record."),
        limit_choices_to={'type': 2},
        null=True,
        blank=True
    )
    requested_amount = models.DecimalField(
        _("requested amount"),
        decimal_places=2,
        max_digits=18,
        help_text=_("Required. The amount that this cash withdrawal instruction is for."),
    )
    vat_amount = models.DecimalField(
        _("vat amount"),
        decimal_places=2,
        max_digits=18,
        help_text=_("Required. The vat amount charged on this cash withdrawal instruction."),
    )
    withdrawal_fee_amount = models.DecimalField(
        _("withdrawal fee amount"),
        decimal_places=2,
        max_digits=18,
        help_text=_("Required. The withdrawal fee amount charged on this cash withdrawal instruction."),
    )
    total_withdrawal_charges = models.DecimalField(
        _("total withdrawal charges"),
        decimal_places=2,
        max_digits=18,
        help_text=_("Required. The total withdrawal charges charged on this cash withdrawal instruction."),
    )
    net_amount = models.DecimalField(
        _("net amount"),
        decimal_places=2,
        max_digits=18,
        help_text=_("Required. The net amount that the client received on this cash withdrawal instruction."),
    )

    class Meta:
        verbose_name = _("cash withdrawal instruction info")
        verbose_name_plural = _("cash withdrawal instructions info")

    change_tracker = AuditedModelFieldTracker()

    objects = CashWithdrawalInstructionQueryset.as_manager()

    @property
    def get_full_name(self):
        return self.cash_withdrawal_instruction.account.client.get_full_name()

    def save(
        self, force_insert=False, force_update=False, using=None, update_fields=None
    ):
        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=update_fields,
        )
        if self.cash_withdrawal_instruction.status == CashInstruction.STATUS_CHOICES.new:
            transaction.on_commit(self._send_cash_withdrawal_instruction_receipt_email)

    def _send_cash_withdrawal_instruction_receipt_email(self):
        # Email confirming that cash instruction is being received.
        broker = db_connection.tenant
        ctx = {"broker": broker,
               "cash_withdrawal_instruction": self,
               "client_name": self.cash_withdrawal_instruction.account.client.get_short_name()
               }

        email_template = "clients/email/cash_withdrawal_instruction_receipt"

        get_adapter().send_mail(email_template, self.cash_withdrawal_instruction.account.client.user.email, ctx)

    def __str__(self):
        return (
            f"{self.id}: {self.cash_withdrawal_instruction.get_type_display()} \ "
            f"{utils.render_value(self.requested_amount)} "
            f"for {self.cash_withdrawal_instruction.account.client.get_full_name()}."
        )


@receiver(post_save, sender=CashInstruction)
def create_withdrawal_instruction(sender, instance, created, **kwargs):
    from sharekiosk_backend.fees.utils import calculate_withdrawal_fee
    if created:
        amount = instance.amount
        if instance.type == CashInstruction.TYPE_CHOICES.withdraw:
            withdrawal_details = calculate_withdrawal_fee(abs(amount))
            if withdrawal_details:
                if not CashWithdrawalInstructionInfo.objects.filter(cash_withdrawal_instruction=instance).exists():
                    withdrawal_details["cash_withdrawal_instruction"] = instance
                    try:
                        CashWithdrawalInstructionInfo.objects.create(**withdrawal_details)
                    except Exception as e:
                        logger.error(f"Cash Withdrawal Instruction creation failed for Cash Instruction with "
                                     f" amount {amount} and Cash Instruction id {instance.id} with exception {e}")


class MarketOrder(FIXOrderBase, AuditedModel):
    from simple_history.models import HistoricalRecords

    STATUS_CHOICES = (
        Choices(
            ("b", "booked", _("Booked")),
            ("p", "pending", _("Pending")),
            ("r", "request_cancel", _("Cancellation requested")),
            ("c", "cancelled_pre_submit", _("Cancelled (pre-submit)")),
            ("s", "submitted", _("Submitted")),
            ("f", "failed", _("Failed")),
        )
        + FIXOrderBase.STATUS_CHOICES
    )

    GOOD_TILL_DATE_CHOICES = Choices(
        ("0", "day", _("Good for one day")),
        ("7", "one_week", _("Good for one week")),
        ("14", "two_weeks", _("Good for two weeks")),
    )

    INACTIVE_STATES = [
        STATUS_CHOICES.cancelled_pre_submit,
        STATUS_CHOICES.cancelled,
        STATUS_CHOICES.replaced,
        STATUS_CHOICES.stopped,
        STATUS_CHOICES.rejected,
        STATUS_CHOICES.expired,
    ]  # Statuses that should no longer affect an order's 'locked' cash / shares position.

    # This should ideally by a UUID field, but there are some existing order IDs that were generated by the
    # legacy Zanibal system that do not adhere to the UUID format. In addition, the exchange can also generate
    # unsolicited orders (e.g. for off-market transactions) that does not adhere to the UUID specification :(
    id = fields.FIXCharField(
        _("client order ID"),
        tag=11,
        primary_key=True,
        max_length=36,  # Actual max length is now 24 characters. Longer length retained for backwards compatibility.
        editable=False,
        help_text=_("Required. Order identifier assigned by the client."),
    )

    account = models.ForeignKey(
        "registry.Account",
        on_delete=models.PROTECT,
        related_name="orders",
        help_text=_("The Account that this Order was placed for."),
    )

    quantity = fields.FIXDecimalField(
        _("quantity"),
        tag=38,
        null=True,
        max_digits=22,
        decimal_places=2,
        help_text=_("Order size (number of shares)."),
    )

    security = models.ForeignKey(
        Security,
        related_name="orders",
        on_delete=models.PROTECT,
        help_text=_("Required. The security that this order is for."),
    )

    status = fields.FIXCharField(
        _("status"),
        tag=39,
        max_length=1,
        choices=STATUS_CHOICES,
        default=STATUS_CHOICES.booked,
        help_text=_("Required. The order's current status."),
    )

    expire_date = fields.FIXDateField(
        _("expire date"),
        tag=432,
        null=True,
        blank=True,
        help_text=_("Date on which this order expires."),
    )

    start_date = fields.FIXDateTimeField(
        _("start date"),
        tag=916,
        null=True,
        blank=True,
        help_text=_("Start date for this order."),
    )

    system_user_modified = models.BooleanField(default=False, editable=False)
    history = HistoricalRecords(excluded_fields=("system_user_modified",))

    class Meta:
        verbose_name = _("market order instruction")
        verbose_name_plural = _("market order instructions")

        permissions = [("cancel_marketorder", "Can cancel market order instruction")]

    change_tracker = AuditedModelFieldTracker()

    objects = MarketOrderQueryset.as_manager()

    @property
    def can_be_cancelled(self):
        return self.status in [
            MarketOrder.STATUS_CHOICES.booked,
            MarketOrder.STATUS_CHOICES.pending,
            MarketOrder.STATUS_CHOICES.new,
            MarketOrder.STATUS_CHOICES.partially_filled,
            MarketOrder.STATUS_CHOICES.failed,
        ]

    @property
    def can_be_submitted(self):
        return self.status in [
            MarketOrder.STATUS_CHOICES.booked,
            MarketOrder.STATUS_CHOICES.failed,
        ]

    @property
    def is_contract_note_ready(self):
        return Decimal(self.quantity_filled) > Decimal(0.00) and (
            self.status in MarketOrder.INACTIVE_STATES
            or self.status == MarketOrder.STATUS_CHOICES.filled
        )

    @property
    def fee_estimate(self):
        try:
            quantity = Decimal(self.quantity)
            price = Decimal(self.price)

            fees = fee_utils.calc_fee_estimate(
                quantity, price, self.side, self.account.client.client_group_id, self.security.id
            )["total_fees"]
        except TypeError as e:
            raise ValidationError(
                f"Error calculating order value fee_estimate: {e}"
            ) from e

        return fees

    @property
    def trade_value_estimate(self):
        try:
            quantity = Decimal(self.quantity)
            price = Decimal(self.price)

            fees = fee_utils.calc_fee_estimate(
                quantity, price, self.side, self.account.client.client_group_id, self.security.id
            )["total_trade_value"]

        except (TypeError, AttributeError) as e:
            raise ValidationError(
                f"Error calculating the order's 'trade_value_estimate': {e}"
            ) from e

        return fees

    @classmethod
    def submit(cls, order_id, broker_rep_registry_id=None, system_modified=False):
        """
        Submit an order to the exchange.

        NOTE: We specifically add this functionality in a separate method (as opposed to MarketOrder.save())
        as we only want orders to be submitted to the exchange via the backend view and not whenever the
        MarketOrder is saved (e.g. via django-admin).

        This will avoid duplicate orders from being submitted as the method also enforces the status transition
        from 'New' to 'Pending'.
        """
        from sharekiosk_backend.auth.utils import get_system_user
        with transaction.atomic():
            order = MarketOrder.objects.select_for_update(of=("self",)).get(id=order_id)

            if order.can_be_submitted:
                order.status = MarketOrder.STATUS_CHOICES.pending
                order.status_text = (
                    f"{order.get_status_display()} submission to the market."
                )

                order.transact_time = timezone.now()
                if system_modified:
                    order.modified_by = get_system_user()
                    order._history_user = get_system_user()
                    order._change_reason = f"Market order submitted from market order submit"
                    order.save(system_modified=True)
                else:
                    order.save()

            else:
                raise ValidationError(
                    f"Invalid state: {order.status}. Market order cannot be submitted!"
                )

            delay = utils.delay_to_market_hours()
            localtime = timezone.localtime()
            if delay == 0:
                message = f"Submitted for immediate processing at {localtime:%H:%M:%S} on {localtime:%Y-%m-%d}."
            else:
                market_open_time = localtime + datetime.timedelta(milliseconds=delay)
                message = (
                    f"Submitted for processing at {localtime:%H:%M:%S} on {localtime:%Y-%m-%d} for when "
                    f"the market opens {naturalday(market_open_time)}."
                )

            if broker_rep_registry_id is None:
                # No broker rep ID (instruction submitted by user) - use default.
                broker_rep_registry_id = (
                    RepresentativeID.get_default_broker_rep_registry_id(
                        db_connection.tenant.id
                    )
                )

            from sharekiosk_backend.market import tasks as market_tasks

            transaction.on_commit(
                lambda: market_tasks.submit_new_single_order.send_with_options(
                    args=(order_id, broker_rep_registry_id), delay=delay
                )
            )

            return message

    @classmethod
    def cancel(cls, order_id, broker_rep_registry_id=None):
        """
        Cancel an order, potentially submitting a new cancellation request to the exchange.

        NOTE: We specifically add this functionality in a separate method (as opposed to MarketOrder.save())
        as we only want to allow orders to be cancelled explicitly, and not whenever the MarketOrder is saved
        (e.g. via django-admin).
        """
        with transaction.atomic():
            order = MarketOrder.objects.select_for_update(of=("self",)).get(id=order_id)

            if order.can_be_cancelled:
                if order.status in [
                    MarketOrder.STATUS_CHOICES.booked,
                    MarketOrder.STATUS_CHOICES.pending,
                ]:
                    # Order has not been submitted yet
                    order.status = MarketOrder.STATUS_CHOICES.cancelled_pre_submit
                    message = "Order has been cancelled!"

                else:
                    # Order has already been submitted to the market.
                    order.status = MarketOrder.STATUS_CHOICES.request_cancel
            else:
                raise ValidationError(
                    f"Invalid state: {order.status}. Market order cannot be cancelled!"
                )

            order.status_text = order.get_status_display()
            order.status_message = f"{order.status_text}"

            current_user = get_current_authenticated_user()
            if current_user:
                order.status_text += f" by {current_user}"

            order.transact_time = timezone.now()
            order.save()

            if order.status == MarketOrder.STATUS_CHOICES.request_cancel:
                # Also need to send cancellation request to market.
                delay = utils.delay_to_market_hours()

                localtime = timezone.localtime()
                if delay == 0:
                    message = f"Submitted for immediate cancellation at {localtime:%H:%M:%S} on {localtime:%Y-%m-%d}."
                else:
                    market_open_time = localtime + datetime.timedelta(
                        milliseconds=delay
                    )
                    message = (
                        f"Submitted for cancellation at {localtime:%H:%M:%S} on {localtime:%Y-%m-%d} for when "
                        f"the market opens {naturalday(market_open_time)}."
                    )

                # TO TEST THIS action: comment out the .send() call below and uncomment the task.submit_order_
                # cancel_request that follows
                if broker_rep_registry_id is None:
                    # No broker rep ID (instruction submitted by user) - use default.
                    broker_rep_registry_id = (
                        RepresentativeID.get_default_broker_rep_registry_id(
                            db_connection.tenant.id
                        )
                    )

                from sharekiosk_backend.market import tasks as market_tasks

                transaction.on_commit(
                    lambda: market_tasks.submit_order_cancel_request.send_with_options(
                        args=(order_id, broker_rep_registry_id), delay=delay
                    )
                )

            return message

    def get_good_till_date_display(self) -> str:
        if self.time_in_force == MarketOrder.TIME_IN_FORCE_CHOICES.day:
            # GOOD_TILL_DATE_CHOICES and TIME_IN_FORCE_CHOICES just happen to be equivalent for
            # orders that are only good for one day - use this coincidence to lookup the display value
            return self.GOOD_TILL_DATE_CHOICES[self.time_in_force]

        elif self.time_in_force == MarketOrder.TIME_IN_FORCE_CHOICES.till_date:
            # Need to determine the number of days that the order is valid for in order to determine
            # which 'good till date' option was used to create the order.
            try:
                start_date = self.start_date.date()
            except AttributeError:
                # Start date not assigned by exchange yet, default to creation date in the interim.
                start_date = self.created.date()

            try:
                return self.GOOD_TILL_DATE_CHOICES[
                    str((self.expire_date - start_date).days)
                ]
            except (TypeError, LookupError):
                # expire_date not available or unknown good till date choice.
                # Return 'None' so that Django form or API consumer can decide how to render the empty value themselves
                return None
        else:
            raise NotImplementedError(
                f"Don't know how to determine good till date display from time in force code '{self.time_in_force}'."
            )

    def set_order_expiration(self, good_till_date=None):
        """
        Dynamically set the `time_in_force` and `expire_date` values for this order.

        :param good_till_date: The 'good till date' option that was selected for this order.
        :return: None
        """
        if good_till_date is None:
            good_till_date = MarketOrder.GOOD_TILL_DATE_CHOICES.two_weeks

        if good_till_date == MarketOrder.GOOD_TILL_DATE_CHOICES.day:
            self.time_in_force = MarketOrder.TIME_IN_FORCE_CHOICES.day
        else:
            self.time_in_force = MarketOrder.TIME_IN_FORCE_CHOICES.till_date

        start_date = timezone.now() if self.start_date is None else self.start_date
        self.expire_date = (
            start_date + datetime.timedelta(days=int(good_till_date))
        ).date()

    def generate_fix_message(self, msg_type):
        fix_msg = super().generate_fix_message(msg_type)

        fix_msg.Account = self.account_id
        fix_msg.Symbol = self.security.symbol
        fix_msg.TransactTime = datetime.datetime.utcnow().strftime("%Y%m%d-%H:%M:%S")
        fix_msg.ExpireDate = self.expire_date.strftime("%Y%m%d")
        fix_msg.ExDestination = self.security.ex_destination
        fix_msg.SecurityType = self.security.security_type

        # Set flag to re-calculate fees for each leg of order that is matched.
        # See https://github.com/a-trade-brokerage/sharekiosk_backend/issues/60
        # and https://github.com/a-trade-brokerage/sharekiosk_backend/issues/288
        fix_msg.OrderFlags = 1024

        self.format_price_and_quantity(fix_msg)

        if fix_msg.type == connection.protocol.MsgType.NewOrderSingle:
            try:
                del fix_msg.OrdStatus  # Never submit status to the market
            except TagNotFound:
                # Does not exist - no need to delete
                pass

            try:
                del fix_msg.CumQty  # Don't submit quantity_filled
            except TagNotFound:
                # Does not exist - no need to delete
                pass

            try:
                del fix_msg.LeavesQty  # Don't submit quantity_remaining
            except TagNotFound:
                # Does not exist - no need to delete
                pass

        elif fix_msg.type == connection.protocol.MsgType.OrderCancelRequest:
            # According to the FIX specification, cancellation requests should have their own, separate, IDs
            fix_msg.ClOrdID = shortuuid.uuid()
            fix_msg.OrigClOrdID = self.id  # Set original client ID

            for tag in list(fix_msg.keys()).copy():
                # Strip instruction of all fields that are not relevant for cancellations
                if tag not in [
                    35,
                    1,
                    11,
                    37,
                    41,
                    48,
                    54,
                    55,
                    58,
                    60,
                    76,
                    100,
                    167,
                    1028,
                ]:
                    del fix_msg[tag]

        return fix_msg

    @classmethod
    def get_field_defaults_from_fieldmap(cls, fieldmap):
        """
        :param fieldmap: An Execution Report (MsgType=8) message.
        :return: A dictionary of fields for this market order with values set from message.
        """
        data = super().get_field_defaults_from_fieldmap(fieldmap)

        # Add foreign key to 'account_id'
        data["account_id"] = fieldmap.Account

        return data

    # TODO: Remove this method if we fail to obtain version 5 of the Argo spec for tag 10037.
    def update_from_history(self, serialized_history):

        raise NotImplementedError(
            "Need version 5 of the spec for Argo tag 10037 to make this work."
        )

        # history = OrderHistory(serialized_history)
        # try:
        #     transact_timestamp = self.transact_time.timestamp()
        # except AttributeError:
        #     # transact_time has not been converted to Python object yet
        #     transact_timestamp = datetime.datetime.strptime(self.transact_time, "%Y%m%d-%H:%M:%S.%f").timestamp()
        #
        # for entry in history:
        #     if float(entry.timestamp) > transact_timestamp:
        #         self.status = entry.order_state
        #         self.transact_time = datetime.datetime.fromtimestamp(float(entry.timestamp), django_settings.DEFAULT_UTC_TIMEZONE)
        #
        #         try:
        #             self.status_text = entry.text
        #         except AttributeError:
        #             # No text provided - ignore
        #             self.status_text = "(generated from order history)"

    def clean(self):
        super().clean()

        # TODO: Remove this status check workaround below once auto-approvals are more reliable.
        # See: https://github.com/a-trade-brokerage/sharekiosk_backend/issues/197
        try:
            if (
                self.change_tracker.saved_data["status"]
                == MarketOrder.STATUS_CHOICES.pending
                and self.status == MarketOrder.STATUS_CHOICES.booked
            ):
                # Don't perform validations if we are changing the order status back from 'pending' to 'booked'.
                # This is a workaround that allows us to trigger a re-submission of orders that are stuck in the
                # 'pending' status via the backend by approving the (now booked) order again.
                return
        except KeyError:
            # New order (no status available), continue.
            pass

        self._validate_order()

    # Override get_status_display to correctly use MarketOrder.STATUS_CHOICES
    # See: https://github.com/a-trade-brokerage/sharekiosk_backend/issues/236
    def get_status_display(self):
        return MarketOrder.STATUS_CHOICES[self.status]

    def _validate_order(self):
        self._check_sell_does_not_exceed_position_available()
        self._check_buy_does_not_exceed_cash_available()

    def _check_buy_does_not_exceed_cash_available(self):
        if self.side == self.SIDE_CHOICES.buy:

            available = self.account.client.cash_available_to_trade
            required_estimate = self.trade_value_estimate

            if available < self.trade_value_estimate:
                raise ValidationError(
                    {
                        "security": ValidationError(
                            _(
                                "Not enough cash available for order. Need: %(required_estimate)s, available: "
                                "%(available)s."
                            ),
                            code="insufficient_cash",
                            params={
                                "required_estimate": utils.render_value(
                                    required_estimate
                                ),
                                "available": utils.render_value(available),
                            },
                        )
                    }
                )

    def _check_sell_does_not_exceed_position_available(self):
        from sharekiosk_backend.registry.models import Position

        if self.side == self.SIDE_CHOICES.sell:
            # Check that client owns enough shares to sell
            try:
                position = Position.objects.get(
                    account_id=self.account_id, symbol=self.security.symbol
                )

                if position.broker_available == 0:
                    raise Position.DoesNotExist  # Make use of exception handling that we already have in this block.

                if position.broker_available < self.quantity:
                    raise ValidationError(
                        {
                            "quantity": ValidationError(
                                _(
                                    "Only %(available)s '%(id)s' shares available to sell. Requested %(qty)s."
                                ),
                                code="insufficient_position",
                                params={
                                    "available": intcomma(
                                        str(
                                            utils.round_decimal(
                                                position.broker_available, decimals=0
                                            )
                                        )
                                    ),
                                    "qty": intcomma(
                                        str(
                                            utils.round_decimal(
                                                self.quantity, decimals=0
                                            )
                                        )
                                    ),
                                    "id": self.security.name,
                                },
                            )
                        }
                    )

            except Position.DoesNotExist:
                raise ValidationError(
                    {
                        "security": ValidationError(
                            _("No '%(id)s' shares available to sell."),
                            code="no_position_available",
                            params={"id": self.security.name},
                        )
                    }
                )

    def _set_order_id_default(self):
        if self.id in EMPTY_VALUES:
            # Generate a UUID for all new orders
            self.id = shortuuid.uuid()

    def _set_quantity_remaining_default(self):

        if self.quantity_remaining is None:
            self.quantity_remaining = self.quantity

    def save(
        self, force_insert=False, force_update=False, using=None, update_fields=None, *args, **kwargs
    ):
        from sharekiosk_backend.clients import tasks as client_tasks

        if self.id in EMPTY_VALUES and self.status_text in EMPTY_VALUES:
            # New order received - set status text
            self.status_text = _("Order received")

        # Provide sensible defaults for instances where relying on the `default` property in the `Field`
        # will not be sufficient
        self._set_order_id_default()  # Use UUIDs on the new system
        self._set_quantity_remaining_default()  # All of the shares are 'remaining' when order is first created.
        is_new = self._state.adding
        status = self.change_tracker.saved_data.get("status", "")

        system_modified = kwargs.pop('system_modified', False)
        self.system_modified = system_modified
        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=update_fields,
            *args,
            **kwargs,
        )

        if is_new:
            #  Market order was just created
            if self.status == MarketOrder.STATUS_CHOICES.booked:
                # It is also a 'New' order - send email confirmation
                self._send_order_receipt_email()

                # Check if the MarketOrder can be approved automatically.
                # NOTE: on_commit ensures that transaction is committed first so that we avoid deadlock that
                #       would occur if submit() is subsequently called while the MarketOrder instance is still
                #       locked for update here
                transaction.on_commit(
                    lambda: client_tasks.check_auto_approve.send_with_options(
                        args=(self.id,), kwargs={"broker_id": db_connection.tenant.id}
                    )
                )

        elif self.change_tracker.saved_data["status"] != status:

            # MarketOrder status has been changed
            if self.status in MarketOrder.INACTIVE_STATES:
                # Order has just become inactive - inform Client via email
                self._send_order_inactive_email()

            # Check if contract note should be sent.
            if self.is_contract_note_ready:
                client_tasks.send_contract_note.send_with_options(
                    args=(self.id,),
                    # delay: Workaround to give WTFIX an opportunity to process the ExecutionReports for this order and
                    # save the related Fee instances to the database. Reduces 'No fees exist for order...'
                    # exceptions generated by clients.tasks.send_contract_note()
                    delay=30_000,
                    kwargs={"broker_id": db_connection.tenant.id},
                )

    def _send_order_receipt_email(self):
        # Email confirming that order has been received.
        broker = db_connection.tenant
        ctx = {"broker": broker, "order": self}

        email_template = "clients/email/market_order_receipt"

        get_adapter().send_mail(email_template, self.account.client.user.email, ctx)

    def _send_order_inactive_email(self):
        # Notification that the order is no longer active
        broker = db_connection.tenant
        ctx = {"broker": broker, "order": self}

        # TODO: Is there a better way of detecting order cancellations than using hard-coded text?
        if self.status_text and "cancelled by market" in self.status_text.lower():
            # Order expired
            from sharekiosk_backend.clickatell import tasks

            email_template = "clients/email/market_order_expired"

            tasks.send_text_message.send(
                self.account.client.id,
                f"{broker.name} service desk: your order to {self.get_side_display().lower()} "
                f"{intcomma(self.quantity)} {self.security.symbol} shares has just expired. "
                f"\n\n{intcomma(self.quantity_remaining)} shares are still remaining. \n\nPlease log on to "
                f" {broker.trading_url} to place another order or dial {broker.support_phone} for assistance.",
            )
        else:
            # Order was cancelled.
            email_template = "clients/email/market_order_inactive"

        get_adapter().send_mail(email_template, self.account.client.user.email, ctx)

    def __str__(self):
        return f"{self.id}: {self.get_side_display()}: {intcomma(self.quantity)} {self.security}"


class ClientAccessGroup(AuditedModel):
    from sharekiosk_backend.users.models import AccessGroup
    from simple_history.models import HistoricalRecords

    access_group = models.ForeignKey(
        AccessGroup,
        on_delete=models.CASCADE)
    clients = models.ManyToManyField(Client, blank=True)
    history = HistoricalRecords(m2m_fields=[clients])

    change_tracker = AuditedModelFieldTracker()

    def __str__(self):
        return self.access_group.name

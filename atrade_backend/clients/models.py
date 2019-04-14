import decimal
import re
import datetime
from decimal import Decimal

from allauth.account.adapter import get_adapter
from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.core import validators
from django.core.exceptions import ValidationError
from django.core.validators import EMPTY_VALUES
from django.db import models, transaction, connection
from django.db.models import Q, Sum
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from django.utils.encoding import force_text
from django.utils.functional import cached_property
from django.utils.timezone import now
from django_countries.fields import CountryField
from django_currentuser.middleware import get_current_authenticated_user
from djangoyearlessdate.models import YearlessDateField
from django.contrib.humanize.templatetags.humanize import naturalday
from model_utils import Choices
from phonenumber_field.modelfields import PhoneNumberField
from django.utils.translation import ugettext_lazy as _
from wtfix.protocol.common import Tag

from atrade_backend.brokers.models import RepresentativeID

from atrade_backend.auth.utils import get_new_client_notification_recipients
from atrade_backend.core.wtfix import fields
from atrade_backend.market.models import Security, FIXOrderMixin, _uuid_hex
from atrade_backend.registry.models import Holdings, Transaction
from atrade_backend.core import utils
from atrade_backend.fees import utils as fee_utils
from ..core.fields import AuditedModelFieldTracker
from ..clients.queries import (
    ClientQueryset,
    DocumentTypeQueryset,
    CashInstructionQueryset,
)
from atrade_backend.clients.queries import MarketOrderQueryset
from ..core.validators import isalnum, isdigit
from ..core.models import UUIDModel, DateFramedModel, AuditedModel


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


class Bank(AuditedModel, DateFramedModel):

    name = models.CharField(
        _("bank name"),
        unique=True,
        max_length=150,
        help_text=_("Required. The name of the bank / financial institution."),
    )

    change_tracker = AuditedModelFieldTracker()

    def __str__(self):
        return self.name


class BankAccount(AuditedModel, DateFramedModel):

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

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        unique_together = ("account_number", "bank_name")

    def __str__(self):
        return f"{self.account_number}, {self.account_holder} ({self.bank_name})"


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


class ResidentialAddress(AddressModel):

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


class PostalAddress(AddressModel):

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


class AlternateContact(AuditedModel, DateFramedModel):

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
                    "Need to specify either a phone number or email address for the contact."
                ),
                code="no_phone_or_email",
            )

    def __str__(self):
        return f"{self.name} ({self.relationship})"


class Contact(AuditedModel, DateFramedModel):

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

    change_tracker = AuditedModelFieldTracker()

    def get_full_name(self):
        """
        Return the first_name plus the last_name, with a space in between.
        """
        if self.first_name and self.last_name:
            return f"{self.first_name} {self.last_name}".strip()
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

    change_tracker = AuditedModelFieldTracker()

    def get_short_name(self):
        raise NotImplementedError(
            "No implementation found for abstract method 'get_short_name'."
        )

    def get_full_name(self):
        raise NotImplementedError(
            "No implementation found for abstract method 'get_full_name'."
        )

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
        return [
            doc_type
            for doc_type in doc_types
            if doc_type not in current_doc_types and doc_type.required
        ]

    @property
    def is_newly_ficad(self):
        return self.Meta._newly_ficad

    def save(
        self, force_insert=False, force_update=False, using=None, update_fields=None
    ):

        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=update_fields,
        )

        self.Meta._newly_ficad = (
            self.fica_compliant is True
            and self.change_tracker.has_changed("fica_compliant") is True
        )

    def __str__(self):
        return self.get_full_name()

    class Meta:
        abstract = True
        _newly_ficad = (
            False
        )  # Whether this record as FICA'd on the previous save or not


class IdentifierType(AuditedModel, DateFramedModel):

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
            "Specifies whether this value will be used as the default identifier type when creating new client accounts."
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
            string_representation += f" (checked)"

        if self.default:
            string_representation += f" (default)"

        return string_representation


class Individual(JuristicPersonModel):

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
        return f"{self.name_prefix}{self.contact.get_short_name()}"

    def get_full_name(self):
        return f"{self.name_prefix}{self.contact.get_full_name()}"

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
                _(f"Invalid ID number. %(date)s is not a valid date"),
                code="invalid_id_date",
                params={"date": str(self.identifier)[0:6]},
            )

        # Check the gender
        if int(self.identifier[6:10]) < 5000:
            gender = "F"
        else:
            gender = "M"

        # Check country ID for citizenship
        if int(self.identifier[10:11]) == 0:
            citizen = True
        else:
            citizen = False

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


class Company(JuristicPersonModel):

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


class Trust(JuristicPersonModel):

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


JURISTIC_PERSON_INDIVIDUAL = "juristic_person_individual"
JURISTIC_PERSON_COMPANY = "juristic_person_company"
JURISTIC_PERSON_TRUST = "juristic_person_trust"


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
        return self.juristic_person._meta.verbose_name.title()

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
                _(f"Unknown juristic person type '%(juristic_person)s'"),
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
                _(f"Could not determine juristic person type for client"),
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


class ClientGroup(AuditedModel, DateFramedModel):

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
            string_representation += f" (default)"

        return string_representation


class Client(AuditedModel, DateFramedModel, UUIDModel, JuristicPersonMixin):

    CHANNEL_CHOICES = Choices(
        ("P", _("Phone")), ("E", _("Email")), ("W", _("Web")), ("O", _("Other"))
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="clients",
        help_text=_("The user account that this account is linked to."),
    )

    zanibal_id = models.IntegerField(
        _("zanibal ID"),
        unique=True,
        blank=True,
        null=True,
        help_text=_("The old account ID used on the legacy Zanibal system."),
    )

    zanibal_client_number = models.CharField(
        _("zanibal client number"),
        max_length=10,
        unique=True,
        blank=True,
        null=True,
        help_text=_("The old client account number used on the legacy Zanibal system."),
    )

    account_id = models.CharField(
        _("registry broker account number"),
        unique=True,
        max_length=10,
        blank=True,
        null=True,
        validators=[isdigit],
        db_index=True,
        help_text=_(
            "The unique broker account identifier that was assigned by the registry."
        ),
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
        default=0,
        help_text=_(
            "Dividend withholding tax percentage. Usually '20' for individuals and '0' for companies."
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

    @property
    def is_broker_linked(self):
        return (
            self.client_id not in EMPTY_VALUES and self.account_id not in EMPTY_VALUES
        )

    @cached_property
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
        if self.registry_sync_time is None or self.registry_sync_time < self.modified:
            # Client has changed, don't need to look any further.
            return False

        # Also check if any related models have changed since last sync.
        return self.registry_sync_time >= utils.get_latest_modified_time(self)

    def _get_cash_holdings(self):
        """
        :return: The 'Cash' component of the Client's holdings as recorded by the registry.
        :raises: Holdings.DoesNotExist if no records can be found due to (1) the Client not having a registry
        broker account number assigned yet or (2) no holdings having been pulled for this client yet.
        """
        if self.account_id is None:
            raise Holdings.DoesNotExist  # Short circuit optimization

        return Holdings.objects.get(
            account_id=self.account_id, symbol=Holdings.CASH_SYMBOL
        )

    def _get_security_holdings(self, symbols=None):
        """

        :param symbols: The security(ies) to check the client's holdings for. Retrieve all security holdings
        if 'None'.
        :return: A dictionary of Security IDs and Holdings records that represent the 'Security' component of
        the Client's holdings as recorded by the registry.
        :raises: Holdings.DoesNotExist if no records can be found due to (1) the Client not having a registry
        broker account number assigned yet or (2) no holdings having been pulled for this client yet.
        """
        if self.account_id is None:
            raise Holdings.DoesNotExist  # Short circuit optimization

        kwargs = {"account_id": self.account_id}
        if symbols is not None:
            kwargs["symbol__in"] = symbols

        security_holdings = {}

        for holdings in Holdings.objects.filter(**kwargs).exclude(
            symbol=Holdings.CASH_SYMBOL
        ):
            security_id = Security.objects.values_list("id", flat=True).get(
                symbol=holdings.symbol
            )
            security_holdings[security_id] = holdings

        return security_holdings

    def _get_holdings_cash_value(self, type_):
        """
        :param type_: The type  of cash holdings to retrieve (either 'available_cash', 'locked_cash',
        or 'cash_balance'
        :return: The decimal value of the requested cash component for the Client.
        """
        try:
            return getattr(self._get_cash_holdings(), type_)
        except Holdings.DoesNotExist:
            return Decimal(0.00)

    def _get_holdings_security_value(self, type_, symbols=None):
        """
        :param type_: The type  of security holdings to retrieve (either 'available_cash', 'locked_cash',
        or 'cash_balance'
        :param symbols: The security to check the values for or for all securities if 'None'.
        :return: A list of decimal values of the requested security(ies) component for the Client.
        """
        security_holdings = {}
        try:
            for security_id, holdings in self._get_security_holdings(
                symbols=symbols
            ).items():
                security_holdings[security_id] = getattr(holdings, type_)

            return security_holdings

        except Holdings.DoesNotExist:
            return security_holdings

    @property
    def cash_balance(self):
        """
        :return: Total cash balance, defined as the Client's registry cash balance plus any pending instructions that
        have been loaded on our backend.
        """
        return (
            self.registry_cash_balance
            + self.pending_deposits
            + self.pending_withdrawals
        )

    @cached_property
    def holdings(self):
        return self._get_security_holdings()

    @cached_property
    def reconciled_holdings(self):
        """
        Produce the holdings for the given client that also includes any new or updated orders since the last
        registry sync.

        :return: Return a dictionary of reconciled holdings and cash:

                {Symbol: reconciled holdings}

                ...that considers any changes as a result of new or updated orders.
        """

        # Start with the holdings as last received from the registry
        holdings = self.holdings

        # Then, update with any changes due to new / updated orders
        touched_orders = MarketOrder.objects.orders_touched_since_previous_sync(client_id)

        for order in touched_orders:
            settled_quantity, settled_value = order.settled_balances()

            registry_entry = holdings[order.security.id]
            if registry_entry.is_security:
                registry_entry.locked = order.quantity - settled_quantity
            else:
                registry_entry.locked = order.trade_value_estimate - settled_value

        return holdings

    @cached_property
    def registry_cash_available(self):
        """
        :return: Cash available to trade as determined by the registry.
        """
        return self._get_holdings_cash_value("available_cash")

    def registry_security_available(self, symbols=None):
        """
        :param: The list of symbols to check the availability for.
        :return: Shares available to trade as determined by the registry.
        """
        return self._get_holdings_security_value("available_security", symbols)

    def registry_cash_available_perc(self):
        """
        :return: The available registry cash, expressed as a percentage of total cash holdings.
        """
        try:
            return (
                utils.round_decimal(self.registry_cash_available / self.cash_balance)
                * 100
            )
        except (
            decimal.DivisionUndefined,
            decimal.DivisionByZero,
            decimal.InvalidOperation,
        ):
            return Decimal(0.00)

    @cached_property
    def registry_cash_locked(self):
        """
        :return: The total value of cash that has been locked by the registry (e.g. due to pending buy orders),
        expressed as a negative value.
        """
        return (
            abs(self._get_holdings_cash_value("locked_cash")) * -1
        )  # Locked cash should always be negative

    @cached_property
    def unsettled_buy_orders_cash_locked(self):
        """
        Cash that remain locked for the unsettled portions of buy orders.
        :return:
        """
        unsettled_buys = MarketOrder.objects.unsynced_order_balances(
            self.id, MarketOrder.SIDE_CHOICES.buy, include_cash=True
        )

        return sum(balance[1] for balance in unsettled_buys.values())

    def registry_security_locked(self, symbols=None):
        """
        :param: The list of symbols to check the availability for.
        :return: Shares locked as determined by the registry.
        """
        return self._get_holdings_security_value("locked_security", symbols)

    def unsettled_sell_orders_securities_locked(self, security_ids=None):
        """
        Shares that remain locked for the unsettled portions of sell orders.
        :return:
        """
        unsettled_sells = MarketOrder.objects.unsynced_order_balances(
            self.id,
            MarketOrder.SIDE_CHOICES.sell,
            security_ids=security_ids,
        )

        return sum(balance for balance in unsettled_sells.values())

    def registry_cash_locked_perc(self):
        """
        :return: Locked cash as a percentage of total cash.
        """
        try:
            return abs(
                utils.round_decimal(self.registry_cash_locked / self.cash_balance) * 100
            )
        except (
            decimal.DivisionUndefined,
            decimal.DivisionByZero,
            decimal.InvalidOperation,
        ):
            return Decimal(0.00)

    @cached_property
    def registry_cash_balance(self):
        """
        :return: The Client's cash balance as determined by the registry
        """
        return self._get_holdings_cash_value("cash_balance")

    def registry_security_balance(self, symbols=None):
        """
        :param: The list of symbols to check the availability for.
        :return: Share balance as determined by the registry.
        """
        return self._get_holdings_security_value("security_balance", symbols)

    @cached_property
    def pending_deposits(self):
        """
        :return: Total value of all pending cash deposit instructions.
        """
        return CashInstruction.objects.unreconciled_deposits(self.id)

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

    @cached_property
    def pending_withdrawals(self):
        """
        :return: Total value of all pending cash withdrawal instructions.
        """
        return CashInstruction.objects.unreconciled_withdrawals(self.id)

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
        ):
            return Decimal(0.00)

    @cached_property
    def cash_available_to_trade(self):
        """
        :return: The amount of cash that is actually available to trade at this moment, defined as:

            1.) the amount available at the registry; less

            2.) any pending withdrawal instructions that have already been submitted; and

            3.) any cash that remains locked due to unsettled 'Buy' orders.
        """
        return (
            self.registry_cash_available
            + self.pending_withdrawals
            - self.unsettled_buy_orders_cash_locked
        )

    def security_available_to_sell(self, security_ids=None):
        """
        :return: The amount of shares for the security that are actually available to trade at this moment, defined as:

            1.) the amount available at the registry; less

            2.) any shares that remain locked due to unsettled 'Sell' orders.
        """
        symbols = []
        for id_ in security_ids:
            symbols.append(
                Security.objects.values_list("symbol", flat=True).get(id=id_)
            )

        registry_available = self.registry_security_available(symbols=symbols)
        unsettled_locked = self.unsettled_sell_orders_securities_locked(
            security_ids=security_ids
        )

        available = {}
        all_ids = list(registry_available.keys()) + list(unsettled_locked.keys())

        for id_ in all_ids:
            registry = registry_available.get(id_, Decimal(0.00))
            unsettled = unsettled_locked.get(id_, Decimal(0.00))

            available[id_] = registry - unsettled

        return available

    def _get_security_holdings_pair(self, security=None, holdings=None):
        """
        Convenience method: given either a security or a holdings record, try to find the matching other.

        :param security: The Security object to find.
        :param holdings: The Holdings object to find.
        :return: A security, holdings tuple.
        :raises: ValueError if neither values are provided, or both values are provided but cannot be matched.
        """
        if security is None and holdings is None:
            raise ValueError(
                _("Need to provide either a security or a holdings record to match.")
            )

        if holdings is None:
            try:
                holdings = Holdings.objects.get(
                    account_id=self.account_id, symbol=security.symbol
                )
            except Holdings.DoesNotExist:
                # Client does not currently hold this security
                return security, None

        if security is None:
            # Don't catch DoesNotExist exception here. Failing to find the security is an error that cannot be
            # recovered from.
            security = Security.objects.get(symbol=holdings.symbol)

        elif security.symbol != holdings.symbol:
            raise ValueError(
                f"Mismatch between security ({security.symbol}) and holdings ({holdings.symbol}) records provided."
            )

        return security, holdings

    @cached_property
    def new_instruction_count(self):
        return self.instructions.filter(
            status=CashInstruction.STATUS_CHOICES.new
        ).count()

    @cached_property
    def processing_instruction_count(self):
        return self.instructions.filter(
            Q(status=CashInstruction.STATUS_CHOICES.pending)
            | Q(status=CashInstruction.STATUS_CHOICES.processed)
        ).count()

    @cached_property
    def booked_orders_count(self):
        return self.orders.filter(status=MarketOrder.STATUS_CHOICES.booked).count()

    @cached_property
    def processing_orders_count(self):
        return self.orders.filter(
            Q(status=MarketOrder.STATUS_CHOICES.pending)
            | Q(status=MarketOrder.STATUS_CHOICES.submitted)
        ).count()

    def get_short_name(self):
        return self.juristic_person.get_short_name()

    def get_full_name(self):
        return self.juristic_person.get_full_name()

    def get_absolute_url(self):
        return reverse("clients:detail", kwargs={"uuid": self.uuid})

    def clean(self):
        if (
            self.dwt_exemption_code in validators.EMPTY_VALUES
            and self.dwt_percentage != 20
        ):
            raise ValidationError(
                {
                    "dwt_exemption_code": ValidationError(
                        _(
                            "You need to provide an exemption code if a different withholding tax percentage "
                            "should apply than the standard '20'."
                        ),
                        code="invalid_dwt_code",
                    )
                }
            )

    def save(
        self, force_insert=False, force_update=False, using=None, update_fields=None
    ):

        self.full_clean()

        if self.juristic_person is None:
            raise ValidationError(
                _("No juristic person has been set for client '%(person)s'."),
                code="no_juristic_person",
                params={"person": self},
            )

        new_client_registration = self.pk is None and self.zanibal_id in EMPTY_VALUES
        new_web_client_registration = (
            new_client_registration and self.channel == self.CHANNEL_CHOICES.W
        )

        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=update_fields,
        )

        if new_client_registration is True:
            self._update_user_name_info()
            self._send_team_new_account_notification()

        if new_web_client_registration is True:
            # Post-processing for new web client registration
            self._send_registration_receipt_email()

        if self.juristic_person.is_newly_ficad and self.user.is_active is True:
            # Account just activated!
            self._send_account_activation_email()

    def _update_user_name_info(self):
        # Initializes user model with first and last names from client contact.
        if self.user.first_name in EMPTY_VALUES and self.user.last_name in EMPTY_VALUES:
            self.user.first_name = self.juristic_person.contact.first_name
            self.user.last_name = self.juristic_person.contact.last_name

    def _send_registration_receipt_email(self):
        # Email confirming that registration process has started.
        broker = connection.tenant
        ctx = {"broker": broker, "client": self}

        email_template = "account/email/registration_receipt"

        get_adapter().send_mail(email_template, self.user.email, ctx)

    def _send_account_activation_email(self):
        # Email confirming that registration process has started.
        broker = connection.tenant
        ctx = {"broker": broker, "client": self}

        email_template = "account/email/account_activation"

        get_adapter().send_mail(email_template, self.user.email, ctx)

    def _send_team_new_account_notification(self):
        # Email notifying team members that a new account has been opened.
        broker = connection.tenant
        ctx = {"broker": broker, "client": self}

        email_template = "clients/email/new_client_team_notification"

        users = get_new_client_notification_recipients()
        for user in users:
            user_name = user.get_short_name()
            if user_name == JuristicPersonModel.DEFAULT_NAME:
                user_name = "team member"

            ctx["user_name"] = user_name
            ctx[
                "client_detail_url"
            ] = f"{settings.STATIC_URL_PREFIX}{self.get_absolute_url()}"

            get_adapter().send_mail(email_template, user.email, ctx)

    def __str__(self):
        name = (
            JuristicPersonModel.DEFAULT_NAME
            if self.juristic_person is None
            else self.get_full_name()
        )
        if self.account_id is not None:
            return f"{self.account_id} - {name}"
        else:
            return f"(Unlinked) - {name}"


class DocumentType(AuditedModel, DateFramedModel):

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


class Document(AuditedModel, UUIDModel, JuristicPersonMixin):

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


class CashInstruction(AuditedModel):
    TYPE_CHOICES = Choices((1, "deposit", _("Deposit")), (2, "withdraw", _("Withdraw")))

    STATUS_CHOICES = Choices(
        (1, "new", _("New")),
        (2, "pending", _("Pending")),
        (3, "processed", _("Processed")),
        (4, "reconciled", _("Reconciled")),
        (5, "cancelled", _("Cancelled")),
        (6, "failed", _("Failed")),
    )

    client = models.ForeignKey(
        Client,
        related_name="instructions",
        on_delete=models.PROTECT,
        help_text=_("Required. The client that this instruction is for."),
    )

    instruction_type = models.IntegerField(
        _("transaction type"),
        choices=TYPE_CHOICES,
        help_text=_("Required. The type of transaction to be processed."),
    )

    amount = models.DecimalField(
        _("amount"),
        decimal_places=2,
        max_digits=18,
        help_text=_("Required. The amount that this instruction is for."),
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

    matched_transaction = models.ForeignKey(
        Transaction,
        related_name="matched_instruction",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        help_text=_(
            "The registry transaction that this instruction has been reconciled against."
        ),
    )

    class Meta:
        verbose_name = _("cash instruction")
        verbose_name_plural = _("cash instructions")

    change_tracker = AuditedModelFieldTracker()

    objects = CashInstructionQueryset.as_manager()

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

    def _validate_amount_sign(self):
        """
        Ensure that deposits and withdrawals are saved as positive and negative values respectively
        """
        if (self.instruction_type == self.TYPE_CHOICES.deposit and self.amount < 0) or (
            self.instruction_type == self.TYPE_CHOICES.withdraw and self.amount > 0
        ):
            self.amount = self.amount * -1

    def _validate_available_cash(self):
        if (
            self.instruction_type == self.TYPE_CHOICES.withdraw
            and self.client.cash_available_to_trade < abs(self.amount)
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
                                self.client.cash_available_to_trade
                            )
                        },
                    )
                }
            )

    def full_clean(self, exclude=None, validate_unique=True):
        self._validate_state_transition()
        self._validate_amount_sign()
        self._validate_available_cash()

    def save(
        self, force_insert=False, force_update=False, using=None, update_fields=None
    ):

        self.full_clean()

        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=update_fields,
        )

        if self.change_tracker.saved_data in EMPTY_VALUES:
            #  Cash instruction was just created
            if self.status == CashInstruction.STATUS_CHOICES.new:
                # It is also a 'New' instruction - send email confirmation
                self._send_instruction_receipt_email()

        elif (
            self.instruction_type == CashInstruction.TYPE_CHOICES.deposit
            and self.change_tracker.saved_data["status"] != self.status
            and self.status == CashInstruction.STATUS_CHOICES.reconciled
        ):
            # Cash has just been reconciled / allocated to user's trading account
            self._send_deposit_completed_email()

    def _send_instruction_receipt_email(self):
        # Email confirming that cash instruction is being received.
        broker = connection.tenant
        ctx = {"broker": broker, "instruction": self}

        email_template = "clients/email/cash_instruction_receipt"

        get_adapter().send_mail(email_template, self.client.user.email, ctx)

    def _send_deposit_completed_email(self):
        # Email confirming that deposit has been allocated to client's eaccount
        broker = connection.tenant
        ctx = {"broker": broker, "instruction": self}

        email_template = "clients/email/deposit_completed"

        get_adapter().send_mail(email_template, self.client.user.email, ctx)

    def __str__(self):
        return f"{self.get_instruction_type_display()} {utils.render_value(self.amount)} for {self.client.get_full_name()}."


class MarketOrder(FIXOrderMixin, AuditedModel):
    STATUS_CHOICES = (
        Choices(
            ("b", "booked", _("Booked")),
            ("p", "pending", _("Pending")),
            ("r", "request_cancel", _("Cancellation requested")),
            ("c", "cancelled_pre_submit", _("Cancelled (pre-submit)")),
            ("s", "submitted", _("Submitted")),
            ("f", "failed", _("Failed")),
        )
        + FIXOrderMixin.STATUS_CHOICES
    )

    GOOD_TILL_DATE_CHOICES = Choices(
        ("0", "day", _("Good for today")),
        ("7", "one_week", _("Good for one week")),
        ("14", "two_weeks", _("Good for two weeks")),
    )

    # This should ideally by a UUID field, but there are some existing order IDs that were generated by the
    # legacy Zanibal system that do not adhere to the UUID format :(
    id = fields.FIXCharField(
        _("client order ID"),
        tag=11,
        primary_key=True,
        max_length=32,
        default=_uuid_hex,
        editable=False,
        help_text=_("Required. Order identifier assigned by the client."),
    )

    client = models.ForeignKey(
        Client,
        related_name="orders",
        on_delete=models.PROTECT,
        help_text=_("Required. The client that this order is for."),
    )

    average_price = fields.FIXDecimalField(
        _("average price"),
        tag=6,
        null=True,
        blank=True,
        max_digits=22,
        decimal_places=2,
        help_text=_("Required. Average price of all legs for order (Rands)."),
    )

    quantity = fields.FIXDecimalField(
        _("quantity"),
        tag=38,
        null=True,
        blank=True,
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

    class Meta:
        verbose_name = _("market order instruction")
        verbose_name_plural = _("market order instructions")

    change_tracker = AuditedModelFieldTracker()

    objects = MarketOrderQueryset.as_manager()

    @property
    def can_be_cancelled(self):
        return self.status in [
            MarketOrder.STATUS_CHOICES.booked,
            MarketOrder.STATUS_CHOICES.pending,
            MarketOrder.STATUS_CHOICES.new,
            MarketOrder.STATUS_CHOICES.partially_filled,
        ]

    @cached_property
    def fee_estimate(self):
        try:
            quantity = Decimal(self.quantity)
            price = Decimal(self.price)

            fees = fee_utils.calc_fee_estimate(
                quantity, price, self.side, self.client.client_group_id
            )
        except TypeError as e:
            raise ValidationError(f"Error calculating order value trade_value_estimate: {e}") from e

        return fees

    @cached_property
    def fees_accrued(self):
        from atrade_backend.market.models_import_conflicts import ExecutionReport, Fee

        report_ids = ExecutionReport.objects.values_list("id", flat=True).filter(order_id=self.order_id)

        fees_so_far = Fee.objects.filter(execution_report_id__in=report_ids).aggregate(Sum("amount"))["amount__sum"]

        if fees_so_far is None:
            fees_so_far = Decimal(0.00)

        return fees_so_far

    @cached_property
    def trade_value_estimate(self):
        try:
            quantity = Decimal(self.quantity)
            price = Decimal(self.price)

            if self.side == MarketOrder.SIDE_CHOICES.sell:
                return (quantity * price) - self.fee_estimate
            else:
                return (quantity * price) + self.fee_estimate

        except TypeError as e:
            raise ValidationError(f"Error calculating order value trade_value_estimate: {e}") from e

    @cached_property
    def settled_balances(self):
        """
        Calculated the portions of the order's quantities and cash that has already been settled according to the
        registry.

        The approach for calculating the settled portions is as follows:

            1.) Look up the corresponding registry Transactions with the same order_id / trade_id as this order; and

            2.) Get the quantities and cash that has been settled according to the registry (i.e. Transactions.quantity)

        :return: a tuple of (settled quantity, settled cash).
        """
        # Get quantities filled and cash settled according to the registry's Transaction log
        settled_quantity_filled = Decimal(0.00)
        settled_fill_value = Decimal(0.00)
        settled_fee_value = Decimal(0.00)

        for symbol, quantity, price in Transaction.objects.values_list(
            "symbol", "quantity", "price"
        ).filter(account_id=self.client.account_id, trade_id=self.order_id):

            if symbol == Transaction.CASH_SYMBOL:
                settled_fee_value += quantity
            else:
                settled_quantity_filled += quantity
                settled_fill_value += quantity * price

        if self.side == MarketOrder.SIDE_CHOICES.buy:
            settled_fill_value = settled_fill_value + settled_fee_value
        else:
            settled_fill_value = settled_fill_value - settled_fee_value

        return settled_quantity_filled, settled_fill_value

    @classmethod
    def submit(cls, order_id, broker_rep_registry_id=None):
        """
        Submit an order to the exchange.

        NOTE: We specifically add this functionality in a separate method (as opposed to MarketOrder.save())
        as we only want orders to be submitted to the exchange via the backend view and not whenever the
        MarketOrder is saved (e.g. via django-admin).

        This will avoid duplicate orders from being submitted as the method also enforces the status transition
        from 'New' to 'Pending'.
        """
        with transaction.atomic():
            order = MarketOrder.objects.select_for_update(of=("self",)).get(id=order_id)

            if order.status == MarketOrder.STATUS_CHOICES.booked:
                order.status = MarketOrder.STATUS_CHOICES.pending

                order.status_text = order.get_status_display()

                current_user = get_current_authenticated_user()
                if current_user:
                    order.status_text += f" by {current_user}"

                order.transact_time = now()
                order.save()

            else:
                raise ValidationError(
                    f"Invalid state: {order.status}. Market order cannot be submitted!"
                )

            delay = utils.delay_to_market_hours()
            localtime = timezone.localtime().strftime("%H:%M:%S")
            if delay == 0:
                message = f"Submitted for immediate processing at {localtime}."
            else:
                market_open_time = localtime + datetime.timedelta(
                    minutes=delay / 1000 * 60
                )
                message = (
                    f"Submitted for processing at {localtime} for when "
                    f"the market opens {naturalday(market_open_time, arg='%A')}.",
                )

            # TO TEST THIS VIEW: comment out the .send() call below and uncomment the task.submit_new_single_order that
            # follows
            if broker_rep_registry_id is None:
                # No broker rep ID (instruction submitted by user) - use default.
                broker_rep_registry_id = (
                    RepresentativeID.get_default_broker_rep_registry_id()
                )

            from atrade_backend.market import tasks as market_tasks

            market_tasks.submit_new_single_order.send_with_options(
                args=(order_id, broker_rep_registry_id), delay=delay, log_failures=True
            )

            # market_tasks.submit_new_single_order(
            #     order_id,
            #     broker_rep_registry_id,
            # )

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

            order.transact_time = now()
            order.save()

            if order.status == MarketOrder.STATUS_CHOICES.request_cancel:
                # Also need to send cancellation request to market.
                delay = utils.delay_to_market_hours()

                localtime = timezone.localtime().strftime("%H:%M:%S")
                if delay == 0:
                    message = f"Submitted for immediate cancellation at {localtime}."
                else:
                    market_open_time = localtime + datetime.timedelta(
                        minutes=delay / 1000 * 60
                    )
                    message = (
                        f"Submitted for cancellation at {localtime} for when "
                        f"the market opens {naturalday(market_open_time, arg='%A')}.",
                    )

                # TO TEST THIS action: comment out the .send() call below and uncomment the task.submit_order_
                # cancel_request that follows
                if broker_rep_registry_id is None:
                    # No broker rep ID (instruction submitted by user) - use default.
                    broker_rep_registry_id = (
                        RepresentativeID.get_default_broker_rep_registry_id()
                    )

                from atrade_backend.market import tasks

                tasks.submit_order_cancel_request.send_with_options(
                    args=(order_id, broker_rep_registry_id),
                    delay=delay,
                    log_failures=True,
                )

                # tasks.submit_order_cancel_request(
                #     order_id,
                #     broker_rep_registry_id,
                # )

            return message

    def set_good_till_date(self, good_till_date=None):
        if good_till_date is None:
            good_till_date = MarketOrder.GOOD_TILL_DATE_CHOICES.two_weeks

        if good_till_date == MarketOrder.GOOD_TILL_DATE_CHOICES.day:
            self.time_in_force = MarketOrder.TIME_IN_FORCE_CHOICES.day
        else:
            self.time_in_force = MarketOrder.TIME_IN_FORCE_CHOICES.till_date

        self.expire_date = (now() + datetime.timedelta(days=int(good_till_date))).date()

    def generate_fix_message(self, msg_type, *extra):
        fields_ = [
            (Tag.Account, self.client.account_id),
            (Tag.Symbol, self.security.symbol),
            (Tag.TransactTime, datetime.datetime.utcnow().strftime("%Y%m%d-%H:%M:%S")),
            (Tag.ExDestination, self.security.ex_destination),
            (Tag.SecurityType, self.security.security_type),
        ]

        fields_ += extra
        fields_ = super().generate_fix_message(msg_type, *fields_)

        return self.format_price_and_quantity(fields_)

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
        #         self.transact_time = datetime.datetime.fromtimestamp(float(entry.timestamp), timezone.utc)
        #
        #         try:
        #             self.status_text = entry.text
        #         except AttributeError:
        #             # No text provided - ignore
        #             self.status_text = "(generated from order history)"

    def clean(self):
        super().clean()

        self._validate_order()

    def _validate_order(self):
        self._check_sell_does_not_exceed_holdings()
        self._check_buy_does_not_exceed_cash_available()

    def _check_buy_does_not_exceed_cash_available(self):
        if self.side == self.SIDE_CHOICES.buy:

            available = self.client.cash_available_to_trade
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

    def _check_sell_does_not_exceed_holdings(self):
        if self.side == self.SIDE_CHOICES.sell:
            # Check that client owns enough shares to sell
            try:
                actual_available = MarketOrder.objects.unsynced_order_balances(
                    self.client.id,
                    MarketOrder.SIDE_CHOICES.sell,
                    security_ids=[self.security.id],
                    flat=True
                )
                if actual_available == 0:
                    raise Holdings.DoesNotExist  # Make use of exception handling that we already have in this block.

                if actual_available < self.quantity:
                    raise ValidationError(
                        {
                            "quantity": ValidationError(
                                _("Only %(qty)s '%(id)s' shares available to sell."),
                                code="insufficient_holdings",
                                params={
                                    "qty": actual_available,
                                    "id": self.security.name,
                                },
                            )
                        }
                    )

            except Holdings.DoesNotExist:
                raise ValidationError(
                    {
                        "security": ValidationError(
                            _("No '%(id)s' shares available to sell."),
                            code="no_holdings",
                            params={"id": self.security.name},
                        )
                    }
                )

    def __str__(self):
        return f"{self.get_side_display()}: {self.quantity} {self.security}"

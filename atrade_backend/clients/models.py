from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django_countries.fields import CountryField
from djangoyearlessdate.models import YearlessDateField
from model_utils import Choices
from model_utils.models import TimeStampedModel
from phonenumber_field.modelfields import PhoneNumberField
from django.utils.translation import ugettext_lazy as _

from ..common.models import UUIDModel, DateFramedModel
from ..users.models import User


class Bank(TimeStampedModel, DateFramedModel):

    name = models.CharField(
        _("bank name"),
        primary_key=True,
        max_length=150,
        help_text=_("Required. The name of the bank / financial institution."),
    )

    def __str__(self):
        return self.name


class BankAccount(TimeStampedModel, DateFramedModel):

    bank_name = models.ForeignKey(Bank, on_delete=models.PROTECT)

    account_holder = models.CharField(_("account holder"), max_length=150)
    account_number = models.BigIntegerField(_("account number"))
    branch = models.CharField(_("branch name"), null=True, blank=True, max_length=150)
    branch_code = models.IntegerField(_("branch code"), null=True, blank=True)

    class Meta:
        unique_together = ("account_number", "bank_name")

    def __str__(self):
        return f"{self.account_number}, {self.account_holder} ({self.bank_name})"


class Address(TimeStampedModel, DateFramedModel):
    PROVINCE_CHOICES = Choices(
        "Eastern Cape",
        "Free State",
        "Gauteng",
        "Kwazulu Natal",
        "Limpopo",
        "Mpumalanga",
        "North West",
        "Northern Cape",
        "Western Cape",
        "Other",
    )

    line_1 = models.CharField(_("address line 1"), max_length=150)
    line_2 = models.CharField(
        _("address line 2"), blank=True, null=True, max_length=150
    )
    city = models.CharField(_("city"), max_length=150)
    province = models.CharField(_("province"), choices=PROVINCE_CHOICES, max_length=50)
    post_code = models.IntegerField(_("post code"), blank=True, null=True)

    def __str__(self):
        return f"{self.line_1}, {self.city}"


class NextOfKin(TimeStampedModel, DateFramedModel):

    name = models.CharField(_("name"), max_length=150)
    phone = PhoneNumberField(_("phone"), null=True, blank=True, max_length=15)
    email = models.EmailField(_("email"), null=True, blank=True)
    address = models.CharField(_("address"), null=True, blank=True, max_length=255)

    relationship = models.CharField(
        _("relationship"), null=True, blank=True, max_length=150
    )

    class Meta:
        verbose_name = _("next of kin")
        verbose_name_plural = _("next of kin")

    def __str__(self):
        return f"{self.name} ({self.relationship})"

    def clean(self):
        if self.phone is None and self.email is None:
            raise ValidationError(
                "Need to specify either a phone number or email address for the next of kin."
            )


class Contact(TimeStampedModel, DateFramedModel):

    first_name = models.CharField(_("first name"), max_length=150)
    middle_name = models.CharField(
        _("middle name"), blank=True, null=True, max_length=150
    )
    last_name = models.CharField(_("last name"), max_length=150)

    cell_phone = PhoneNumberField(_("cell phone"), unique=True, max_length=15)
    home_phone = PhoneNumberField(_("home phone"), blank=True, null=True, max_length=15)
    work_phone = PhoneNumberField(_("work phone"), blank=True, null=True, max_length=15)
    email_address = models.EmailField(_("email address"), unique=True)

    next_of_kin = models.ForeignKey(NextOfKin, on_delete=models.PROTECT, null=True)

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


class JuristicPersonModel(TimeStampedModel, DateFramedModel):

    RESIDENT_STATUS = Choices(("R", _("Resident")), ("N", _("Non-Resident")))
    DEFAULT_NAME = "Client"

    tax_number = models.CharField(_("tax number"), unique=True, max_length=20)

    country_of_domicile = CountryField(
        _("country of domicile"), default="ZA", max_length=2
    )
    resident_status = models.CharField(
        _("resident status"),
        choices=RESIDENT_STATUS,
        default=RESIDENT_STATUS.R,
        max_length=1,
    )

    fica_compliant = models.BooleanField(_("fica compliant?"), default=False)

    bank_account = models.ForeignKey(BankAccount, on_delete=models.PROTECT)
    address = models.ForeignKey(Address, on_delete=models.PROTECT)

    def get_short_name(self):
        raise NotImplementedError("No implementation found for abstract method")

    def get_full_name(self):
        raise NotImplementedError("No implementation found for abstract method")

    def __str__(self):
        return self.get_full_name()

    class Meta:
        abstract = True


class Individual(JuristicPersonModel):

    IDENTIFIER_TYPE_CHOICES = Choices(
        ("R", "Drivers license"),
        ("P", "International passport"),
        ("I", "Identity document"),
    )

    contact = models.OneToOneField(Contact, on_delete=models.PROTECT)

    identifier = models.CharField(_("identifier"), primary_key=True, max_length=20)
    identifier_type = models.CharField(
        _("identifier type"),
        choices=IDENTIFIER_TYPE_CHOICES,
        default=IDENTIFIER_TYPE_CHOICES.I,
        max_length=1,
    )

    date_of_birth = models.DateField(_("date of birth"))
    nationality = CountryField(_("nationality"), default="ZA", max_length=2)

    class Meta:
        verbose_name = _("individual account")
        verbose_name_plural = _("individual accounts")

    def get_short_name(self):
        return self.contact.get_short_name()

    def get_full_name(self):
        return self.contact.get_full_name()


class Organization(JuristicPersonModel):

    contact = models.ForeignKey(Contact, on_delete=models.PROTECT)

    registration_number = models.CharField(
        _("registration number"), primary_key=True, max_length=20
    )

    company_name = models.CharField(_("company name"), max_length=255)
    company_tax_year_end = YearlessDateField(_("tax year end"), blank=True, null=True)

    class Meta:
        verbose_name = _("company account")
        verbose_name_plural = _("company accounts")

    def get_short_name(self):
        return self.get_full_name()

    def get_full_name(self):
        if self.company_name:
            return self.company_name
        else:
            return JuristicPersonModel.DEFAULT_NAME

    @property
    def identifier(self):
        return self.registration_number


class JuristicPersonMixin:

    INDIVIDUAL = "INDIVIDUAL"
    ORGANIZATION = "ORGANIZATION"
    JURISTIC_TYPE_CHOICES = Choices(
        (INDIVIDUAL, _("Individual")), (ORGANIZATION, _("Organization"))
    )

    juristic_person_individual = None
    juristic_person_organization = None

    @property
    def juristic_person(self):
        if self.juristic_person_individual is not None:
            return self.juristic_person_individual

        if self.juristic_person_organization is not None:
            return self.juristic_person_organization

        return None

    @juristic_person.setter
    def juristic_person(self, value):
        if value is None:
            self.juristic_person_individual = value
            self.juristic_person_organization = value

        elif isinstance(value, Individual):
            self.juristic_person_individual = value
            self.juristic_person_organization = None

        elif isinstance(value, Organization):
            self.juristic_person_individual = None
            self.juristic_person_organization = value
        else:
            raise ValidationError(f"Unknown juristic person type '{value}'")


class Client(JuristicPersonMixin, DateFramedModel, TimeStampedModel, UUIDModel):

    CLIENT_GROUP_CHOICES = Choices(
        ("R", _("Regular")), ("P", _("Private")), ("I", _("Institutional"))
    )

    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)

    zanibal_id = models.IntegerField(_("zanibal ID"), unique=True)
    zanibal_client_number = models.CharField(
        _("zanibal client number"), max_length=10, unique=True
    )

    broker_account_id = models.IntegerField(
        _("broker account ID"), unique=True, blank=True, null=True
    )
    clearing_house_id = models.IntegerField(
        _("clearing house ID"), unique=True, blank=True, null=True
    )

    client_group = models.CharField(
        _("client group"),
        choices=CLIENT_GROUP_CHOICES,
        default=CLIENT_GROUP_CHOICES.R,
        max_length=1,
    )

    # TODO: Is there a better approach for referencing either an individual or organisation?
    # see: https://lukeplant.me.uk/blog/posts/avoid-django-genericforeignkey/
    juristic_person_individual = models.OneToOneField(
        Individual, null=True, blank=True, on_delete=models.PROTECT
    )
    juristic_person_organization = models.OneToOneField(
        Organization, null=True, blank=True, on_delete=models.PROTECT
    )

    terms_accepted = models.BooleanField(_("terms accepted?"), default=False)

    class Meta:
        verbose_name = _("client")
        verbose_name_plural = _("clients")
        # TODO: add DB constraint on juristic_person when available in next django release
        # See: https://docs.djangoproject.com/en/dev/ref/models/check-constraints/
        # constraints = [
        #     models.CheckConstraint(models.Q(age__gte=18), 'age_gte_18'),
        # ]

    @property
    def type(self):
        if isinstance(self.juristic_person, Individual):
            return self.JURISTIC_TYPE_CHOICES.INDIVIDUAL
        elif isinstance(self.juristic_person, Organization):
            return self.JURISTIC_TYPE_CHOICES.ORGANIZATION

        raise ValidationError(f"Unknown client type '{self.juristic_person}'")

    @property
    def is_individual(self):
        return self.type == self.JURISTIC_TYPE_CHOICES.INDIVIDUAL

    @property
    def is_organization(self):
        return self.type == self.JURISTIC_TYPE_CHOICES.ORGANIZATION

    def get_type_display(self):
        return self.JURISTIC_TYPE_CHOICES[self.type]

    def get_short_name(self):
        return self.juristic_person.get_short_name()

    def get_full_name(self):
        return self.juristic_person.get_full_name()

    def __str__(self):
        identifier = "Unknown" if self.id is None else self.id
        name = JuristicPersonModel.DEFAULT_NAME if self.juristic_person is None else self.get_full_name()
        return f"{identifier} - {name}"

    def get_absolute_url(self):
        return reverse("clients:detail", kwargs={"uuid": self.uuid})

    def clean(self):
        if self.id is not None and self.juristic_person is None:
            raise ValidationError(
                f"No juristic person has been set for client '{self}'"
            )


class DocumentType(TimeStampedModel, DateFramedModel):

    type = models.CharField(_("document type"), unique=True, max_length=50)
    for_client_type = models.CharField(
        _("for client type"),
        choices=JuristicPersonMixin.JURISTIC_TYPE_CHOICES,
        default=JuristicPersonMixin.JURISTIC_TYPE_CHOICES.INDIVIDUAL,
        max_length=50,
    )

    def __str__(self):
        return f"{self.type}"


class Document(JuristicPersonMixin, TimeStampedModel, UUIDModel):

    STATUS_CHOICES = Choices(
        ("N", _("New")),
        ("V", _("Verified")),
        ("O", _("Outstanding")),
        ("P", _("Pending")),
    )

    type = models.ForeignKey(
        DocumentType, null=True, blank=True, on_delete=models.PROTECT
    )

    file = models.FileField(_("file"), upload_to="fica/")

    status = models.CharField(
        _("status"),
        choices=STATUS_CHOICES,
        default=STATUS_CHOICES.N,
        max_length=1,
        blank=True,
    )

    juristic_person_individual = models.ForeignKey(
        Individual,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="documents",
    )

    juristic_person_organization = models.ForeignKey(
        Organization,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="documents",
    )

    def __str__(self):
        return f"{self.file}"

import datetime
import uuid as uuid_lib

from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django_countries.fields import CountryField
from model_utils import Choices
from model_utils.models import TimeStampedModel
from phonenumber_field.modelfields import PhoneNumberField
from django.utils.translation import ugettext_lazy as _

from ..users.models import User


class UUIDModel(models.Model):
    uuid = models.UUIDField(db_index=True, default=uuid_lib.uuid4, editable=False)


class DateFramedModel(models.Model):
    """
    An abstract base class model that provides ``start``
    and ``end`` fields to record a timeframe.

    """

    start = models.DateField(
        _("start"), default=datetime.date.today, null=True, blank=True
    )
    end = models.DateField(_("end"), null=True, blank=True)

    class Meta:
        abstract = True


class Bank(TimeStampedModel, DateFramedModel):

    name = models.CharField(unique=True, max_length=255)

    def __str__(self):
        return self.name


class BankAccount(TimeStampedModel, DateFramedModel):

    bank_name = models.ForeignKey(Bank, on_delete=models.PROTECT)

    account_holder = models.CharField(max_length=255)
    account_number = models.BigIntegerField()
    branch = models.CharField(null=True, blank=True, max_length=255)
    branch_code = models.IntegerField(null=True, blank=True)

    class Meta:
        unique_together = (("bank_name", "account_number"),)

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

    line_1 = models.CharField(max_length=255)
    line_2 = models.CharField(blank=True, max_length=255)
    city = models.CharField(max_length=255)
    province = models.CharField(choices=PROVINCE_CHOICES, max_length=50)
    post_code = models.IntegerField()

    def __str__(self):
        return f"{self.line_1}, {self.city}"


class Contact(TimeStampedModel, DateFramedModel):

    first_name = models.CharField(max_length=255)
    middle_name = models.CharField(blank=True, max_length=255)
    last_name = models.CharField(max_length=255)

    cell_phone = PhoneNumberField(unique=True, max_length=255)
    home_phone = PhoneNumberField(blank=True, max_length=255)
    work_phone = PhoneNumberField(blank=True, max_length=255)
    email_address = models.EmailField(unique=True)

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


class NextOfKin(Contact):

    for_contact = models.ForeignKey(
        Contact, on_delete=models.CASCADE, related_name="next_of_kin"
    )

    address = models.CharField(max_length=255)
    relationship = models.CharField(max_length=255)

    class Meta:
        verbose_name = _("next of kin")
        verbose_name_plural = _("next of kin")


class JuristicPersonModel(TimeStampedModel, DateFramedModel):

    RESIDENT_STATUS = Choices(("R", "Resident"), ("N", "Non-Resident"))
    DEFAULT_NAME = "Client"

    contact = models.ForeignKey(Contact, on_delete=models.PROTECT)

    tax_number = models.CharField(unique=True, max_length=255)

    country_of_domicile = CountryField(default="ZA")
    resident_status = models.CharField(
        choices=RESIDENT_STATUS, default=RESIDENT_STATUS.R, max_length=1
    )

    fica_compliant = models.BooleanField(default=False)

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

    identifier = models.CharField(primary_key=True, max_length=255)
    identifier_type = models.CharField(
        choices=IDENTIFIER_TYPE_CHOICES, default=IDENTIFIER_TYPE_CHOICES.I, max_length=1
    )

    date_of_birth = models.DateField()
    nationality = CountryField(default="ZA")

    def get_short_name(self):
        return self.contact.get_short_name()

    def get_full_name(self):
        return self.contact.get_full_name()


class Organization(JuristicPersonModel):

    registration_number = models.CharField(unique=True, max_length=255)

    company_name = models.CharField(max_length=255)
    company_tax_year_end = models.DateField()

    class Meta:
        verbose_name = _("company")
        verbose_name_plural = _("companies")

    def get_short_name(self):
        return self.get_full_name()

    def get_full_name(self):
        if self.company_name:
            return self.company_name
        else:
            return JuristicPersonModel.DEFAULT_NAME


class Client(DateFramedModel, TimeStampedModel, UUIDModel):

    CLIENT_GROUP_CHOICES = Choices(
        ("R", "Regular"), ("P", "Private"), ("I", "Institutional")
    )

    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)

    zanibal_id = models.IntegerField(unique=True)
    zanibal_client_number = models.CharField(max_length=10, unique=True)

    client_group = models.CharField(
        choices=CLIENT_GROUP_CHOICES, default=CLIENT_GROUP_CHOICES.R, max_length=1
    )

    # TODO: Is there a better approach for referencing either an individual or organisation?
    # see: https://lukeplant.me.uk/blog/posts/avoid-django-genericforeignkey/
    juristic_person_individual = models.ForeignKey(
        Individual, null=True, blank=True, on_delete=models.PROTECT
    )
    juristic_person_organization = models.ForeignKey(
        Organization, null=True, blank=True, on_delete=models.PROTECT
    )

    terms_accepted = models.BooleanField(default=False)

    class Meta:
        verbose_name = _("client")
        verbose_name_plural = _("clients")
        # TODO: add DB constraint on juristic_person when available in next django release
        # See: https://docs.djangoproject.com/en/dev/ref/models/check-constraints/
        # constraints = [
        #     models.CheckConstraint(models.Q(age__gte=18), 'age_gte_18'),
        # ]

    def get_absolute_url(self):
        return reverse("clients:detail", kwargs={"uuid": self.uuid})

    @property
    def juristic_person(self):

        self.clean()  # Ensure that one, and only one, of juristic person field is set

        if self.juristic_person_individual is not None:
            return self.juristic_person_individual

        return self.juristic_person_organization

    def clean(self):
        if (
            self.juristic_person_individual is None
            and self.juristic_person_organization is None
        ):
            raise ValidationError(
                "Neither 'juristic_person_individual' nor 'juristic_person_organization' is set"
            )

        if (
            self.juristic_person_individual is not None
            and self.juristic_person_organization is not None
        ):
            raise ValidationError(
                "'juristic_person_individual' and 'juristic_person_organization' cannot both be set"
            )

    def get_short_name(self):
        return self.juristic_person.get_short_name()

    def get_full_name(self):
        return self.juristic_person.get_full_name()

    def __str__(self):
        return f"{self.id} - {self.get_full_name()}"



from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.urls import reverse
from django_countries.fields import CountryField
from model_utils import Choices
from model_utils.models import TimeStampedModel
from phonenumber_field.modelfields import PhoneNumberField
from django.utils.translation import ugettext_lazy as _

from ..users.models import User


class DateFramedModel(models.Model):
    """
    An abstract base class model that provides ``start``
    and ``end`` fields to record a timeframe.

    """

    start = models.DateField(_("start"), null=True, blank=True)
    end = models.DateField(_("end"), null=True, blank=True)

    class Meta:
        abstract = True


class Bank(DateFramedModel, TimeStampedModel):

    name = models.CharField(unique=True, max_length=255)

    def __str__(self):
        return self.name


class AddressModel(models.Model):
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

    address_line_1 = models.CharField(max_length=255)
    address_line_2 = models.CharField(blank=True, max_length=255)
    address_city = models.CharField(max_length=255)
    address_province = models.CharField(choices=PROVINCE_CHOICES, max_length=50)
    address_post_code = models.IntegerField()

    class Meta:
        abstract = True


class BankAccount(models.Model):

    bank_name = models.ForeignKey(Bank, on_delete=models.PROTECT)
    bank_account_number = models.BigIntegerField(unique=True)
    bank_branch_code = models.IntegerField()

    class Meta:
        abstract = True


class Contact(models.Model):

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
            return JuristicPerson.DEFAULT_NAME

    def __str__(self):
        return self.get_full_name()


class JuristicPerson(AddressModel, BankAccount, DateFramedModel, TimeStampedModel):

    RESIDENT_STATUS = Choices(("R", "Resident"), ("N", "Non-Resident"))
    DEFAULT_NAME = "Client"

    tax_number = models.CharField(unique=True, max_length=255)

    country_of_domicile = CountryField()
    resident_status = models.CharField(choices=RESIDENT_STATUS, max_length=1)

    fica_compliant = models.BooleanField(default=False)

    def get_short_name(self):
        raise NotImplementedError("No implementation found for abstract method")

    def get_full_name(self):
        raise NotImplementedError("No implementation found for abstract method")

    def __str__(self):
        return self.get_full_name()

    class Meta:
        abstract = True


class Individual(Contact, JuristicPerson):

    IDENTIFIER_TYPE_CHOICES = Choices(
        ("R", "Drivers license"),
        ("P", "International passport"),
        ("I", "Identity document"),
    )

    identifier = models.CharField(primary_key=True, max_length=255)
    identifier_type = models.CharField(choices=IDENTIFIER_TYPE_CHOICES, max_length=1)

    date_of_birth = models.DateField()
    nationality = CountryField()


class NextOfKin(Contact, DateFramedModel, TimeStampedModel):

    for_contact = models.ForeignKey(
        Contact, on_delete=models.CASCADE, related_name="next_of_kin"
    )
    relationship = models.CharField(max_length=255)

    class Meta:
        verbose_name = _("next of kin")
        verbose_name_plural = _("next of kin")


class Organization(JuristicPerson):

    contact = models.ForeignKey(Contact, on_delete=models.PROTECT)

    registration_number = models.CharField(unique=True, max_length=255)

    company_name = models.CharField(max_length=255)
    company_tax_year_end = models.DateField()

    class Meta:
        verbose_name = _("company")
        verbose_name_plural = _("companies")

    def get_full_name(self):
        if self.company_name:
            return self.company_name
        else:
            return JuristicPerson.DEFAULT_NAME

    def get_short_name(self):
        return self.get_full_name()


class Client(DateFramedModel, TimeStampedModel):

    CLIENT_GROUP_CHOICES = Choices(
        ("R", "Regular"), ("P", "Private"), ("I", "Institutional")
    )

    id = models.IntegerField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)

    zanibal_id = models.IntegerField(unique=True)
    zanibal_client_number = models.CharField(max_length=10, unique=True)

    client_group = models.CharField(choices=CLIENT_GROUP_CHOICES, max_length=1)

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
        # TODO: add DB constraint on juristic_person when availalbe in next django release
        # See: https://docs.djangoproject.com/en/dev/ref/models/check-constraints/
        # constraints = [
        #     models.CheckConstraint(models.Q(age__gte=18), 'age_gte_18'),
        # ]

    def get_absolute_url(self):
        return reverse("clients:detail", kwargs={"id": self.id})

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
        return f"{self.id} ({self.get_full_name()})"


class ZanibalAgentReport(TimeStampedModel):

    file = models.FileField(
        upload_to="zanibal_agent_reports/", validators=[FileExtensionValidator(["csv"])]
    )
    notes = models.CharField(blank=True, max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    last_processed = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.file.name} ({self.notes})"


class ZanibalClient(TimeStampedModel):

    from_report = models.ForeignKey(
        ZanibalAgentReport, null=True, on_delete=models.SET_NULL
    )
    id = models.IntegerField(primary_key=True)
    zanibal_id = models.IntegerField(unique=True)
    label = models.CharField(max_length=255)
    last_synced_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.zanibal_id} ({self.label})"


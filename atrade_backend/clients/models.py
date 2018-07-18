from django.core.validators import FileExtensionValidator
from django.db import models
from django.urls import reverse
from django_countries.fields import CountryField
from model_utils import Choices
from model_utils.models import TimeFramedModel, TimeStampedModel, SoftDeletableModel
from phonenumber_field.modelfields import PhoneNumberField

from atrade_backend.users.models import User


class Client(TimeFramedModel, TimeStampedModel, SoftDeletableModel):

    RESIDENT_STATUS = Choices(("R", "Resident"), ("N", "Non-Resident"))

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

    CLIENT_GROUP_CHOICES = Choices(
        ("R", "Retail"), ("P", "Private"), ("I", "Institutional")
    )

    CLIENT_TYPE_CHOICES = Choices(
        ("INDIVIDUAL", "Individual"),
        ("ORGANIZATION", "Organization"),
        ("OTHER", "Other"),
    )

    id = models.IntegerField(primary_key=True)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)

    zanibal_id = models.IntegerField(unique=True)
    zanibal_client_number = models.CharField(max_length=10, unique=True)
    contact = models.ForeignKey(
        "ClientContact", on_delete=models.PROTECT, related_name="for_client"
    )

    client_group = models.CharField(choices=CLIENT_GROUP_CHOICES, max_length=1)
    client_type = models.CharField(choices=CLIENT_TYPE_CHOICES, max_length=50)

    address_line_1 = models.CharField(max_length=255)
    address_line_2 = models.CharField(blank=True, max_length=255)
    address_city = models.CharField(max_length=255)
    address_province = models.CharField(choices=PROVINCE_CHOICES, max_length=50)
    address_post_code = models.IntegerField()

    tax_number = models.CharField(max_length=255)

    country_of_domicile = CountryField()
    resident_status = models.CharField(choices=RESIDENT_STATUS, max_length=1)

    fica_compliant = models.BooleanField(default=False)
    terms_accepted = models.BooleanField(default=False)

    def get_absolute_url(self):

        return reverse("client:detail", kwargs={"username": self.id})

    def get_full_name(self):
        """
        Return the first_name plus the last_name, with a space in between.
        """
        if self.client_type.value_from_object(self).identifier == "I":
            full_name = "%s %s" % (
                self.contact.value_from_object(self).first_name,
                self.contact.value_from_object(self).last_name,
            )
            return full_name.strip()
        else:
            return self.name

    def get_short_name(self):
        """Return the short name for the client."""
        return self.contact.value_from_object(self).first_name


class CompanyClient(Client):

    registration_number = models.CharField(primary_key=True, max_length=255)

    company_name = models.CharField(max_length=255)
    company_tax_year_end = models.DateField()

    def get_full_name(self):
        return self.company_name

    def get_short_name(self):
        return self.company_name


class ClientContact(models.Model):

    IDENTIFIER_TYPE_CHOICES = Choices(
        ("R", "Drivers license"),
        ("P", "International passport"),
        ("I", "Identity document"),
    )
    client = models.ForeignKey(Client, on_delete=models.CASCADE)
    identifier = models.CharField(primary_key=True, max_length=255)
    identifier_type = models.CharField(choices=IDENTIFIER_TYPE_CHOICES, max_length=1)

    first_name = models.CharField(max_length=255)
    middle_name = models.CharField(blank=True, max_length=255)
    last_name = models.CharField(max_length=255)

    cell_phone = PhoneNumberField(max_length=255)
    home_phone = PhoneNumberField(blank=True, max_length=255)
    work_phone = PhoneNumberField(blank=True, max_length=255)
    email_address = models.EmailField()

    date_of_birth = models.DateField()
    nationality = CountryField()

    next_of_kin = models.ForeignKey(
        "NextOfKin", null=True, blank=True, on_delete=models.SET_NULL
    )


class NextOfKin(ClientContact):

    contact = models.ForeignKey(
        ClientContact, on_delete=models.CASCADE, related_name="for_contact"
    )
    relationship = models.CharField(max_length=255)


class Bank(TimeFramedModel, TimeStampedModel):

    name = models.CharField(unique=True, max_length=255)

    def __str__(self):
        return self.name


class BankAccount(TimeFramedModel, TimeStampedModel):

    name = models.ForeignKey(Bank, on_delete=models.PROTECT)
    holder = models.ForeignKey(Client, on_delete=models.CASCADE)
    number = models.BigIntegerField()
    branch_code = models.IntegerField()


class ZanibalAgentReport(models.Model):

    file = models.FileField(
        upload_to="zanibal_agent_reports/", validators=[FileExtensionValidator(["csv"])]
    )
    notes = models.CharField(blank=True, max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    last_processed = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.file} {self.notes}"


class ZanibalClient(TimeStampedModel):

    from_report = models.ForeignKey(
        ZanibalAgentReport, null=True, on_delete=models.SET_NULL
    )
    id = models.IntegerField(primary_key=True)
    zanibal_id = models.IntegerField(unique=True)
    label = models.CharField(max_length=255)
    last_synced_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        str = f"{self.id} {self.label}"
        if self.last_synced_at:
            str += f" (synced {self.last_synced_at})"
        else:
            str += " (never synced)"

        return str

import phonenumbers
import logging
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.fields import empty

from ...common.api.serializers import NestingSerializerMixin
from config.settings.base import REDIS_LOGGER
from ...common.templatetags.logging_extras import SUCCESS
from ...common.logging.utils import EVENT_TYPE, EVENT_COLOR
from ...clients import models
from ...clients.models import Client, Individual
from ...users.api.serializers import UserSerializer
from ...zanibal.utils import get_date_string_from_zanibal_timestamp
from django.utils.translation import ugettext_lazy as _
from datetime import datetime


DEFAULT_NONE = _("(none provided)")
redis_logger = logging.getLogger(REDIS_LOGGER)


def _validate_phone_number(value):
    # Convert national phone numbers to international phone numbers
    if len(value) == 0:
        return value

    number = phonenumbers.parse(value, "ZA")
    int_number = phonenumbers.format_number(
        number, phonenumbers.PhoneNumberFormat.INTERNATIONAL
    )
    if number != int_number:
        redis_logger.info(
            f"Converted number '{value}' to international format '{int_number}'",
            extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
        )

    return int_number


class AccountOpenedSerializerMixin(serializers.Serializer):
    accountOpened = serializers.IntegerField(source="start")

    class Meta:
        abstract = True
        fields = ("accountOpened",)

    def validate_accountOpened(self, value):
        return get_date_string_from_zanibal_timestamp(value)


class BankSerializerV1(serializers.ModelSerializer):
    setttlementBankName = serializers.CharField(source="name")

    class Meta:
        model = models.Bank
        fields = ("setttlementBankName",)


class BankAccountSerializerV1(NestingSerializerMixin, serializers.ModelSerializer):

    bank_name = BankSerializerV1()
    setttlementBankAccountName = serializers.CharField(
        source="account_holder", required=False
    )  # Not required: we can default this to the client's label

    setttlementBankAccountNumber = serializers.CharField(source="account_number")

    setttlementBankAccountSCode = serializers.CharField(
        allow_null=True, required=False, source="branch_code"
    )
    setttlementBankBranch = serializers.CharField(
        allow_blank=True, required=False, source="branch"
    )

    class Meta:
        model = models.BankAccount
        fields = (
            "bank_name",
            "setttlementBankAccountName",
            "setttlementBankAccountNumber",
            "setttlementBankAccountSCode",
            "setttlementBankBranch",
        )

    def validate(self, attrs):
        attrs = super().validate(attrs)

        if "account_holder" not in attrs:
            # Derive default account holder name from available name data
            # TODO: Log this event!
            client_data = self.root.initial_data
            name = client_data.get("label", None)
            if name is None:
                name = client_data.get("firstName", "")
                name = " ".join([name, client_data.get("lastName", "")]).strip()

            attrs["account_holder"] = name
            redis_logger.info(
                f"Derived new bank account holder name '{attrs['account_holder']}'",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )

        return attrs


class ResidentialAddressSerializerV1(serializers.ModelSerializer):
    primaryAddress1 = serializers.CharField(source="line_1")
    primaryAddress2 = serializers.CharField(
        allow_blank=True, required=False, source="line_2"
    )

    primaryCity = serializers.CharField(source="city")
    primaryState = serializers.ChoiceField(
        choices=models.ResidentialAddress.PROVINCE_CHOICES, source="province"
    )
    primaryPostCode = serializers.CharField(source="post_code", required=False)
    primaryCountry = serializers.CharField(source="country", required=False)

    class Meta:
        model = models.ResidentialAddress
        fields = (
            "primaryAddress1",
            "primaryAddress2",
            "primaryCity",
            "primaryState",
            "primaryPostCode",
            "primaryCountry",
        )

    def validate_primaryCountry(self, value):
        if value.lower() == "south africa":
            redis_logger.info(
                f"Replaced country string with code 'ZA'",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            return "ZA"


class PostalAddressSerializerV1(serializers.ModelSerializer):
    secondaryAddress1 = serializers.CharField(source="line_1", required=False)
    secondaryAddress2 = serializers.CharField(
        allow_blank=True, required=False, source="line_2"
    )

    secondaryCity = serializers.CharField(source="city", required=False)
    secondaryState = serializers.ChoiceField(
        choices=models.PostalAddress.PROVINCE_CHOICES, source="province", required=False
    )
    secondaryPostCode = serializers.CharField(source="post_code", required=False)
    secondaryCountry = serializers.CharField(source="country", required=False)

    class Meta:
        model = models.PostalAddress
        fields = (
            "secondaryAddress1",
            "secondaryAddress2",
            "secondaryCity",
            "secondaryState",
            "secondaryPostCode",
            "secondaryCountry",
        )


class ContactSerializerV1(serializers.ModelSerializer):

    EMAIL_PLACEHOLDER = "general@atrade.co.za"

    firstName = serializers.CharField(source="first_name", default=DEFAULT_NONE)
    middleName = serializers.CharField(
        allow_blank=True, required=False, source="middle_name"
    )
    lastName = serializers.CharField(source="last_name", default=DEFAULT_NONE)

    cellPhone = serializers.CharField(source="cell_phone")
    homePhone = serializers.CharField(
        allow_blank=True, required=False, source="home_phone"
    )
    officePhone = serializers.CharField(
        allow_blank=True, required=False, source="work_phone"
    )

    emailAddress1 = serializers.EmailField(source="email_address")

    class Meta:
        model = models.Contact
        fields = (
            "firstName",
            "middleName",
            "lastName",
            "cellPhone",
            "homePhone",
            "officePhone",
            "emailAddress1",
        )

    def validate(self, attrs):

        attrs = super().validate(attrs)

        if attrs["email_address"] == self.EMAIL_PLACEHOLDER:
            # Legacy placeholder - try to find user's real email address
            client_data = self.root.initial_data
            try:
                attrs["email_address"] = client_data["emailAddress2"]
                redis_logger.info(
                    f"Set validated email address '{attrs['email_address']}'",
                    extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
                )
            except KeyError:
                raise ValidationError(
                    f"User's email being re-directed to 'general@atrade.co.za' - no alternate email address found."
                )

        return attrs

    def validate_cellPhone(self, value):
        return _validate_phone_number(value)

    def validate_homePhone(self, value):
        return _validate_phone_number(value)

    def validate_officePhone(self, value):
        return _validate_phone_number(value)


class NextOfKinSerializerV1(serializers.ModelSerializer):
    nexofKin = serializers.CharField(source="name")
    nexofKinEmailAddress = serializers.CharField(
        source="email", required=False, allow_blank=True
    )

    nextofKinAddress = serializers.CharField(
        source="address", required=False, allow_blank=True
    )
    nextofKinPhone = serializers.CharField(
        source="phone", required=False, allow_blank=True
    )

    nextofKinRelationship = serializers.CharField(
        source="relationship", required=False, allow_blank=True
    )

    class Meta:
        model = models.NextOfKin
        fields = (
            "nexofKin",
            "nexofKinEmailAddress",
            "nextofKinAddress",
            "nextofKinPhone",
            "nextofKinRelationship",
        )

    def validate_nextofKinPhone(self, value):
        return _validate_phone_number(value)


class JuristicPersonMixinV1(NestingSerializerMixin, serializers.Serializer):

    contact = ContactSerializerV1()

    taxIdNumber = serializers.CharField(source="tax_number")

    countryOfDomicile = serializers.CharField(
        max_length=2, source="country_of_domicile"
    )
    residentStatus = serializers.ChoiceField(
        choices=models.JuristicPersonModel.RESIDENT_STATUS, source="resident_status"
    )

    ficaCompliant = serializers.BooleanField(source="fica_compliant", default=False)

    bank_account = BankAccountSerializerV1()
    residential_address = ResidentialAddressSerializerV1()
    postal_address = PostalAddressSerializerV1(allow_null=True)

    class Meta:
        abstract = True
        fields = (
            "contact",
            "taxIdNumber",
            "countryOfDomicile",
            "residentStatus",
            "ficaCompliant",
            "bank_account",
            "residential_address",
            "postal_address",
        )

    def validate(self, attrs):
        attrs = super().validate(attrs)

        # Replicate the residential address if no postal address was provided.
        if len(attrs.get("postal_address", [])) == 0:
            attrs["postal_address"] = attrs["residential_address"]
            redis_logger.info(
                f"No postal address provided: copied from residential address",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )

        return attrs


class IndividualSerializerV1(JuristicPersonMixinV1, serializers.ModelSerializer):

    identifier = serializers.CharField()
    identifierType = serializers.ChoiceField(
        models.Individual.IDENTIFIER_TYPE_CHOICES, source="identifier_type"
    )

    birthDate = serializers.IntegerField(source="date_of_birth")
    nationality = serializers.CharField(max_length=2)

    class Meta:
        model = models.Individual
        fields = (
            "contact",
            "taxIdNumber",
            "countryOfDomicile",
            "residentStatus",
            "ficaCompliant",
            "bank_account",
            "residential_address",
            "postal_address",
            "identifier",
            "identifierType",
            "birthDate",
            "nationality",
        )

    def validate_birthDate(self, value):
        return get_date_string_from_zanibal_timestamp(value)

    def validate(self, attrs):
        # Copy date of birth from a valid ID number (if available)
        attrs = super().validate(attrs)

        if (
            attrs.get("date_of_birth", None) is None
            and attrs["identifier_type"] == Individual.IDENTIFIER_TYPE_CHOICES.I
            and attrs["nationality"] == "ZA"
        ):
            # Try to derive date of birth from ID number (if available)
            attrs["date_of_birth"] = datetime.strptime(
                attrs["identifier"][0:6], "%y%m%d"
            )

            redis_logger.info(
                f"Derived missing date of birth from ID number.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )

        return attrs


class OrganizationSerializerV1(JuristicPersonMixinV1, serializers.ModelSerializer):

    identifier = serializers.CharField(source="registration_number")
    label = serializers.CharField(source="company_name")

    company_tax_year_end = serializers.CharField(required=False)

    class Meta:
        model = models.Organization
        fields = (
            "contact",
            "taxIdNumber",
            "countryOfDomicile",
            "residentStatus",
            "ficaCompliant",
            "bank_account",
            "residential_address",
            "postal_address",
            "identifier",
            "label",
            "company_tax_year_end",
        )


class ClientSerializerVersion1(
    AccountOpenedSerializerMixin, NestingSerializerMixin, serializers.ModelSerializer
):

    user = UserSerializer()

    id = serializers.CharField(source="zanibal_id")
    name = serializers.CharField(source="zanibal_client_number")

    dWTExemptCd = serializers.CharField(source="dwt_exemption_code")
    dWTOverridePerc = serializers.IntegerField(source="dwt_percentage")

    customerGroupName = serializers.ChoiceField(
        choices=models.Client.CLIENT_GROUP_CHOICES, source="client_group"
    )

    juristic_person_individual = IndividualSerializerV1(allow_null=True, required=False)

    juristic_person_organization = OrganizationSerializerV1(
        allow_null=True, required=False
    )

    termsAndCondAccepted = serializers.BooleanField(
        source="terms_accepted", default=False
    )

    class Meta:
        model = models.Client

        fields = (
            "accountOpened",
            "user",
            "id",
            "name",
            "customerGroupName",
            "dWTExemptCd",
            "dWTOverridePerc",
            "termsAndCondAccepted",
            "juristic_person_individual",
            "juristic_person_organization",
        )

    def __init__(self, instance=None, data=empty, **kwargs):

        if data is not empty:
            self.set_client_type(data)

        super().__init__(
            instance=instance, data=data, **kwargs
        )

    def validate_dWTExemptCd(self, value):
        if int(value) == 0:
            # '0' is not a valid exemption code - use blank instead.
            return ""
        return str(value)

    def set_client_type(self, data):
        if (
            data.get("partnerType", Client.INDIVIDUAL).lower()
            == Client.INDIVIDUAL.lower()
        ):
            self.fields.pop("juristic_person_organization")
        else:
            self.fields.pop("juristic_person_individual")

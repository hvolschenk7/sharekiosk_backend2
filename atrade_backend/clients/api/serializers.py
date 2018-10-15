import phonenumbers
import logging

from django.conf import settings
from faker import Faker
from faker_e164.providers import E164Provider
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.fields import empty

from ...core.api.serializers import NestingSerializer
from config.settings.base import REDIS_LOGGER
from ...core.templatetags.logging_extras import SUCCESS, DANGER
from ...core.logging.utils import EVENT_TYPE, EVENT_COLOR
from ...clients import models
from ...clients.models import (
    Client,
    AddressModel,
    ClientGroup,
    IdentifierType,
    Bank,
    JuristicPersonMixin,
)
from ...users.api.serializers import UserSerializerV1
from ...zanibal.utils import get_date_string_from_zanibal_timestamp
from django.utils.translation import ugettext_lazy as _
from django.core.cache import cache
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


def _get_organization_contact(serializer, data):
    new_names = [
        name
        for name in serializer.root.initial_data.get("nexofKin", "").split(" ")
        if name != ""
    ]
    while len(new_names) < 2:
        new_names.append(str(DEFAULT_NONE))

    if len(new_names) > 2:
        new_names[1] = " ".join(new_names[1:])
        del new_names[2:]

    data["contact"]["first_name"], data["contact"]["last_name"] = new_names

    redis_logger.info(
        f"Set company contact names to '{new_names}'.",
        extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
    )

    return data


class AccountDateFrameSerializerMixinV1(serializers.Serializer):
    accountOpened = serializers.IntegerField(source="start")
    active = serializers.BooleanField(source="end")

    class Meta:
        abstract = True
        fields = ("active", "accountOpened")

    def validate_accountOpened(self, value):
        return get_date_string_from_zanibal_timestamp(value)

    def validate_active(self, value):
        if value is True:
            return None
        else:
            return datetime.now().strftime("%Y-%m-%d")


class BankSerializerV1(serializers.ModelSerializer):
    setttlementBankName = serializers.CharField(source="name")

    class Meta:
        model = models.Bank
        fields = ("setttlementBankName",)

    @classmethod
    def _generate_bank_names(cls):
        bank_names = [bank.name for bank in Bank.objects.all()]
        cache.set("bank_names", bank_names, 300)

    def validate_setttlementBankName(self, value):
        bank_names = cache.get("bank_names", self._generate_bank_names())

        low_value = value.lower()
        if low_value == "firstrand bank" or low_value == "first national bank":
            redis_logger.info(
                f"Mapped bank name from '{value}' to 'FNB'.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            return "FNB"

        if low_value == "rmb":
            redis_logger.info(
                f"Mapped bank name from '{value}' to 'RMB Private Bank'.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            return "RMB Private Bank"

        if low_value == "others banks":
            redis_logger.info(
                f"Mapped bank name from '{value}' to 'Other'.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            return "Other"

        for name in bank_names:
            if name.lower() in low_value or f"{low_value} bank" in name.lower():
                if name != value:
                    redis_logger.info(
                        f"Mapped bank name from '{value}' to '{name}'.",
                        extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
                    )

                    return name

                # No mapping necessary
                return value
        raise ValidationError(f"Unknown bank name '{value}'.")


class BankAccountSerializerV1(NestingSerializer, serializers.ModelSerializer):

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
            client_data = self.root.initial_data
            name = client_data.get("label", None)
            if name is None:
                name = client_data.get("firstName", "")
                name = " ".join([name, client_data.get("lastName", "")]).strip()

            attrs["account_holder"] = name
            redis_logger.info(
                f"Derived new bank account holder name '{attrs['account_holder']}'.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )

        return attrs


class AddressSerializerMixinV1:
    class Meta:
        abstract = True

    def _validate_state(self, value):
        try:
            return AddressModel.PROVINCE_CHOICES[value]
        except KeyError:
            # Not a valid choice, check capitalization
            for province in AddressModel.PROVINCE_CHOICES:
                if value.lower() == province[0].lower():
                    redis_logger.info(
                        f"Fixed capitalization for province '{value}'.",
                        extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
                    )
                    return province[0]

        raise ValidationError(f"Invalid province '{value.lower()}'.")

    def _validate_country(self, value):
        if value.lower() == "south africa":
            redis_logger.info(
                f"Replaced country string '{value}' with code 'ZA'",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            return "ZA"


class ResidentialAddressSerializerV1(
    AddressSerializerMixinV1, serializers.ModelSerializer
):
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

    def _pre_process_data(self, data):
        try:
            data["primaryState"] = self._validate_state(data["primaryState"])
        except KeyError:
            # Province not set - ignore
            pass
        return data

    def to_internal_value(self, data):
        data = self._pre_process_data(data)
        return super().to_internal_value(data)

    def validate_primaryCountry(self, value):
        return self._validate_country(value)


class PostalAddressSerializerV1(AddressSerializerMixinV1, serializers.ModelSerializer):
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

    def _pre_process_data(self, data):
        try:
            data["secondaryState"] = self._validate_state(data["secondaryState"])
        except KeyError:
            # Province not set - ignore
            pass

        return data

    def to_internal_value(self, data):
        data = self._pre_process_data(data)
        return super().to_internal_value(data)

    def validate_secondaryCountry(self, value):
        return self._validate_country(value)


class ContactSerializerV1(serializers.ModelSerializer):

    EMAIL_PLACEHOLDER = "general@atrade.co.za"

    firstName = serializers.CharField(source="first_name", default=str(DEFAULT_NONE))
    middleName = serializers.CharField(
        allow_blank=True, required=False, source="middle_name"
    )
    lastName = serializers.CharField(source="last_name", default=str(DEFAULT_NONE))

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

        if settings.ZANIBAL_DATA_SCRAMBLE is True:
            fake = Faker()
            fake.add_provider(E164Provider)

            scramble_mapping = {
                "first_name": (attrs["first_name"], fake.first_name()),
                "last_name": (attrs["last_name"], fake.last_name()),
                "email_address": (attrs["email_address"], "portal@atrade.co.za"),
                "cell_phone": (attrs["cell_phone"], fake.e164()),
            }

            for key, mapping in list(scramble_mapping.items()):
                attrs[key] = mapping[1]

            log_message = f"Anonymized client account: {scramble_mapping['first_name'][0]} " f"{scramble_mapping['last_name'][0]} -> {scramble_mapping['first_name'][1]} " f"{scramble_mapping['last_name'][1]}, {scramble_mapping['email_address'][0]} -> " f"{scramble_mapping['email_address'][1]}, {scramble_mapping['cell_phone'][0]} -> " f"{scramble_mapping['cell_phone'][1]}"

            redis_logger.info(
                log_message[:-2], extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS}
            )

        return attrs

    def validate_cellPhone(self, value):
        return _validate_phone_number(value)

    def validate_homePhone(self, value):
        return _validate_phone_number(value)

    def validate_officePhone(self, value):
        return _validate_phone_number(value)


class AlternateContactSerializerV1(serializers.ModelSerializer):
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
        model = models.AlternateContact
        fields = (
            "nexofKin",
            "nexofKinEmailAddress",
            "nextofKinAddress",
            "nextofKinPhone",
            "nextofKinRelationship",
        )

    def validate_nextofKinPhone(self, value):
        return _validate_phone_number(value)


class JuristicPersonSerializerV1(NestingSerializer):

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

    def validate_taxIdNumber(self, attrs):
        if attrs == "0" or not attrs.replace("/", "").isdigit():
            redis_logger.info(
                f"Set blank tax number '{attrs}' to ''.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            attrs = ""

        return attrs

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


class IndividualSerializerV1(JuristicPersonSerializerV1, serializers.ModelSerializer):

    identifier = serializers.CharField()
    identifierType = serializers.CharField(source="identifier_type")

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

    @classmethod
    def _generate_date_of_birth_from_id(cls, data):
        # Copy date of birth from a valid ID number (if available)
        dob = None
        try:
            if (
                data.get("birthDate", None) is None
                and (data["identifierType"] == "I" or data["identifierType"] == "R")
                and data["nationality"] == "ZA"
            ):
                # Try to derive date of birth from ID number (if available)
                dob = (
                    datetime.strptime(data["identifier"][0:6], "%y%m%d").timestamp()
                    * 1000
                )

                redis_logger.info(
                    f"Derived missing date of birth from ID number.",
                    extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
                )

        except KeyError:
            # Not enough information to derive birth date.
            redis_logger.info(
                f"Not enough information available to derive date of birth.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: DANGER},
            )

        return dob

    @classmethod
    def _generate_identifier_type_mappings(cls):

        identifier_type_mappings = {
            "I": IdentifierType.objects.get(type__startswith="Identity").id,
            "R": IdentifierType.objects.get(type__startswith="Driver").id,
            "P": IdentifierType.objects.get(type__endswith="passport").id,
        }

        cache.set("identifier_type_mappings", identifier_type_mappings, 300)
        return identifier_type_mappings

    @classmethod
    def _get_identifier_type_mapping(cls, id_type):
        identifier_type_mappings = cache.get(
            "identifier_type_mappings", cls._generate_identifier_type_mappings()
        )

        try:
            return identifier_type_mappings[id_type]
        except KeyError:
            raise ValidationError(_(f"Unknown identifier type '{id_type}."))

    def _pre_process_data(self, data):
        data["birthDate"] = data.get(
            "birthDate", self._generate_date_of_birth_from_id(data)
        )

        return data

    def _post_process_data(self, data):
        data["identifier_type"] = self._get_identifier_type_mapping(
            data["identifier_type"]
        )

        label = self.root.initial_data.get("label", "").lower()
        if label.startswith("e/l") or label.startswith("estate late"):
            # Estate late, set a date of death
            dod = datetime.now().strftime("%Y-%m-%d")
            data["date_of_death"] = dod
            redis_logger.info(
                f"Set date of death for estate late {label}.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )

        return data

    def to_internal_value(self, data):
        data = self._pre_process_data(data)
        data = super().to_internal_value(data)
        data = self._post_process_data(data)

        return data

    def validate_birthDate(self, value):
        return get_date_string_from_zanibal_timestamp(value)


class CompanySerializerV1(JuristicPersonSerializerV1, serializers.ModelSerializer):

    identifier = serializers.CharField(source="registration_number")
    label = serializers.CharField(source="name")

    tax_year_end = serializers.CharField(required=False)

    class Meta:
        model = models.Company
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
            "tax_year_end",
        )

    def _post_process_data(self, data):
        data = _get_organization_contact(self, data)
        return data

    def to_internal_value(self, data):
        data = super().to_internal_value(data)
        data = self._post_process_data(data)


        return data

    def validate(self, attrs):
        attrs = super().validate(attrs)

        if settings.ZANIBAL_DATA_SCRAMBLE is True:
            fake = Faker()

            original_name = attrs["name"]
            attrs["name"] = fake.company()

            log_message = f"Anonymized company name: {original_name} -> {attrs['name']}."

            redis_logger.info(
                log_message[:-2], extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS}
            )

        return attrs


class TrustSerializerV1(JuristicPersonSerializerV1, serializers.ModelSerializer):

    identifier = serializers.CharField(source="trust_number")
    label = serializers.CharField(source="name")

    tax_year_end = serializers.CharField(required=False)

    class Meta:
        model = models.Trust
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
            "tax_year_end",
        )

    def _post_process_data(self, data):
        data = _get_organization_contact(self, data)
        return data

    def to_internal_value(self, data):
        data = super().to_internal_value(data)
        data = self._post_process_data(data)

        return data


class ClientSerializerVersion1(
    AccountDateFrameSerializerMixinV1,
    NestingSerializer,
    serializers.ModelSerializer,
):

    channel = serializers.CharField()

    user = UserSerializerV1()

    id = serializers.CharField(source="zanibal_id")
    name = serializers.CharField(source="zanibal_client_number")

    dWTExemptCd = serializers.CharField(source="dwt_exemption_code")
    dWTOverridePerc = serializers.IntegerField(source="dwt_percentage")

    customerGroupName = serializers.CharField(source="client_group")

    juristic_person_individual = IndividualSerializerV1(allow_null=True, required=False)
    juristic_person_company = CompanySerializerV1(allow_null=True, required=False)
    juristic_person_trust = TrustSerializerV1(allow_null=True, required=False)

    termsAndCondAccepted = serializers.BooleanField(
        source="terms_accepted", default=False
    )

    class Meta:
        model = models.Client

        fields = (
            "accountOpened",
            "channel",
            "user",
            "id",
            "name",
            "customerGroupName",
            "dWTExemptCd",
            "dWTOverridePerc",
            "termsAndCondAccepted",
            "juristic_person_individual",
            "juristic_person_company",
            "juristic_person_trust",
        )

    def __init__(self, instance=None, data=empty, **kwargs):

        if data is not empty:
            self.set_client_type(data)

        super().__init__(instance=instance, data=data, **kwargs)

    @classmethod
    def _generate_client_group_mappings(cls):
        client_group_mappings = {}

        for group in ClientGroup.objects.all():
            client_group_mappings[group.name[0]] = group.id

        cache.set("client_group_mappings", client_group_mappings, 300)
        return client_group_mappings

    @classmethod
    def _get_client_group_mapping(cls, group):
        client_group_mappings = cache.get(
            "client_group_mappings", cls._generate_client_group_mappings()
        )

        try:
            return client_group_mappings[group]
        except KeyError:
            raise ValidationError(_(f"Unknown client group '{group}."))

    @classmethod
    def _get_channel_mapping(cls, channel):
        channel_mappings = {"OFFICE": "E", "WEB": "W"}

        if channel in channel_mappings:
            return Client.CHANNEL_CHOICES[channel_mappings[channel]][0]
        else:
            raise ValidationError(_(f"Unknown channel '{channel}."))

    def _post_process_data(self, data):

        data["client_group"] = self._get_client_group_mapping(data["client_group"])
        data["channel"] = self._get_channel_mapping(data["channel"])

        return data

    def to_internal_value(self, data):
        data = super().to_internal_value(data)
        data = self._post_process_data(data)

        return data

    def validate_dWTExemptCd(self, value):
        try:
            if int(value) == 0 or int(value) == 824:
                redis_logger.info(
                    f"Converted invalid dividend withholding tax exemption code '{value}' to empty value ''.",
                    extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
                )
                value = ""
        except ValueError:
            # Not an integer, use as-is
            pass

        return value

    def validate(self, attrs):
        attrs = super().validate(attrs)

        if attrs.get("juristic_person_individual", None) is not None:

            if attrs["dwt_exemption_code"] != "":
                redis_logger.info(
                    f"Converted invalid dividend withholding tax exemption code {attrs['dwt_exemption_code']} "
                    f"for individuals to empty value ''.",
                    extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
                )
                attrs["dwt_exemption_code"] = ""

            if attrs["dwt_percentage"] != 20:
                redis_logger.info(
                    f"Converted invalid dividend withholding tax percentage {attrs['dwt_percentage']} "
                    f"for individuals to '20'.",
                    extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
                )
                attrs["dwt_percentage"] = 20

        if attrs.get("juristic_person_company", None) is not None:

            if attrs["dwt_percentage"] != 0:
                redis_logger.info(
                    f"Converted invalid dividend withholding tax percentage {attrs['dwt_percentage']} "
                    f"for companies to '0'.",
                    extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
                )
                attrs["dwt_percentage"] = 0

        return attrs

    def set_client_type(self, data):
        unselected_types = JuristicPersonMixin.get_configured_person_types()

        if data.get("partnerType", "individual").lower() == "individual":
            unselected_types.remove("juristic_person_individual")
        else:
            label = data.get("label", "").lower()
            if label.endswith("trust"):
                unselected_types.remove("juristic_person_trust")
            else:
                unselected_types.remove("juristic_person_company")

        all(map(self.fields.pop, unselected_types))

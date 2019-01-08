import phonenumbers
import logging

from django.conf import settings
from django.utils import timezone
from django_countries.serializers import CountryFieldMixin
from faker import Faker
from faker_e164.providers import E164Provider
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.fields import empty

from ...core.api.serializers import NestingSerializer, NoNoneFieldsModelSerializer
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
from ...users.api.serializers import UserSerializerV1, UserSerializerV2
from ...zanibal.utils import (
    get_date_string_from_zanibal_timestamp,
    set_zanibal_timestamp_from_date,
)
from django.utils.translation import ugettext_lazy as _
from django.core.cache import cache
from datetime import datetime


DEFAULT_NONE = _("(none provided)")
redis_logger = logging.getLogger(REDIS_LOGGER)


def _validate_phone_number(value):
    """
    Convert national phone numbers to international phone numbers
    :param value: Phone number
    :return: The phone number in international format, with country dialing codes added etc.
    """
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
    """
    The details of the main contact person for an 'organization' type client is stored in the next of kin fields
    on the legacy Zanibal system. This function moves the contact details to the 'contacts' field so that they can be
    serialized correctly.

    :param serializer: The serializer being used for this client (usually a 'organization' or 'trust').
    :param data: The data to be serialized.
    :return: A data structure with the contact details moved from 'nexofKin' to 'contact'.
    """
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
    """
    Serializer mixin for setting a start date and client status based on legacy Zanibal data fields.
    """

    accountOpened = serializers.IntegerField(source="start")
    active = serializers.BooleanField(source="end")

    class Meta:
        abstract = True
        fields = ("active", "accountOpened")

    def validate_accountOpened(self, value):
        """
        Convert the Zanibal timestamp to a datetime.date object.
        """
        return get_date_string_from_zanibal_timestamp(value)

    def validate_active(self, value):
        """
        Set the 'end' date for a client record if it is no longer active.
        """
        if value is True:
            return None
        else:
            # Since we don't know when the client record was marked inactive we just set the end date to today.
            return timezone.now().strftime("%Y-%m-%d")

    def to_representation(self, instance):
        """
        Convert back to the legacy Zanibal format, converting dates to milliseconds.
        """
        instance.start = set_zanibal_timestamp_from_date(instance.start)
        return super().to_representation(instance)


class BankSerializerV1(serializers.ModelSerializer):
    setttlementBankName = serializers.CharField(source="name")

    class Meta:
        model = models.Bank
        fields = ("setttlementBankName",)

    @classmethod
    def _generate_bank_names(cls):
        """
        Convenience method for generating and caching a list of all of the available bank names. Improves performance
        during data migrations.
        """
        bank_names = [bank.name for bank in Bank.objects.all()]
        cache.set("bank_names", bank_names, 300)

    def validate_setttlementBankName(self, value):
        """
        Tries to correct the various duplicate bank names stored on the legacy Zanibal system by converting them to
        one of the unique names that have been created in the database.
        """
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
        raise ValidationError(_("Unknown bank name."), code="invalid_bank_name")


class BankSerializerV2(serializers.ModelSerializer):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.Bank
        fields = (
            "start",
            "end",
            "name",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )


class BankAccountSerializerV1(NestingSerializer, NoNoneFieldsModelSerializer):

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


class BankAccountSerializerV2(CountryFieldMixin, serializers.ModelSerializer):

    bank_name = BankSerializerV2()

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.BankAccount
        fields = (
            "start",
            "end",
            "bank_name",
            "account_holder",
            "account_number",
            "branch",
            "branch_code",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )


class AddressSerializerMixinV1:
    class Meta:
        abstract = True

    def _validate_state(self, value):
        """
        Tries to fix provinces stored on legacy Zanibal system.
        """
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

        raise ValidationError(_("Invalid province."), code="invalid_province")

    def _validate_country(self, value):
        """
        Replace country names stored on legacy Zanibal system with the equivalent 2-digit country code.
        """
        if value.lower() == "south africa":
            redis_logger.info(
                f"Replaced country string '{value}' with code 'ZA'",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            return "ZA"


class ResidentialAddressSerializerV1(
    AddressSerializerMixinV1, NoNoneFieldsModelSerializer
):
    """
    Serializer for residential addresses. Inherits validations from AddressSerializerMixinV1.
    """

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


class ResidentialAddressSerializerV2(serializers.ModelSerializer):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.ResidentialAddress
        fields = (
            "start",
            "end",
            "line_1",
            "line_2",
            "province",
            "city",
            "post_code",
            "country",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )


class PostalAddressSerializerV1(AddressSerializerMixinV1, NoNoneFieldsModelSerializer):
    """
    Serializer for postal addresses. Inherits validations from AddressSerializerMixinV1.
    """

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


class PostalAddressSerializerV2(serializers.ModelSerializer):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.PostalAddress
        fields = (
            "start",
            "end",
            "line_1",
            "line_2",
            "province",
            "city",
            "post_code",
            "country",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )


class AlternateContactSerializerV1(NoNoneFieldsModelSerializer):
    nexofKin = serializers.CharField(source="name", required=False, allow_blank=True)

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


class AlternateContactSerializerV2(serializers.ModelSerializer):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.AlternateContact
        fields = (
            "start",
            "end",
            "name",
            "phone",
            "email",
            "address",
            "relationship",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )


class ContactSerializerV1(NoNoneFieldsModelSerializer, NestingSerializer):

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

    alternate_contact = AlternateContactSerializerV1(required=False)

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
            "alternate_contact",
        )

    def validate(self, attrs):
        """
        Ensures that a valid address has been set for the contact on the legacy Zanibal system. If
        'general@atrade.co.za' is currently being used then use the alternate email instead (if available).

        Developer Note: at this stage the intention is to use the email address linked to the User object, not Contact,
        for all outbound client communication - so the email address stored here should just be fore reference purposes.
        """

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
                    _("User's email being re-directed to 'general@atrade.co.za' - no alternate email address found."),
                    code="redirected_email"
                )

        if settings.ZANIBAL_DATA_SCRAMBLE is True:
            # Scramble personal contact details for testing and dry runs.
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

            log_message = (
                f"Anonymized client account: {scramble_mapping['first_name'][0]} "
                f"{scramble_mapping['last_name'][0]} -> {scramble_mapping['first_name'][1]} "
                f"{scramble_mapping['last_name'][1]}, {scramble_mapping['email_address'][0]} -> "
                f"{scramble_mapping['email_address'][1]}, {scramble_mapping['cell_phone'][0]} -> "
                f"{scramble_mapping['cell_phone'][1]}"
            )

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


class ContactSerializerV2(serializers.ModelSerializer):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    alternate_contact = AlternateContactSerializerV2(required=False)

    class Meta:
        model = models.Contact
        fields = (
            "start",
            "end",
            "first_name",
            "middle_name",
            "last_name",
            "cell_phone",
            "home_phone",
            "work_phone",
            "email_address",
            "alternate_contact",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )


class JuristicPersonSerializerV1(CountryFieldMixin, NestingSerializer):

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
        """
        A value of '0' is stored on the legacy Zanibal system if a client does not have a tax number. This causes
        Django's uniqueness checks to fail - use an empty string instead.
        """
        if attrs == "0" or not attrs.replace("/", "").isdigit():
            redis_logger.info(
                f"Set blank tax number '{attrs}' to ''.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            attrs = ""

        return attrs

    def validate(self, attrs):
        """
        Replicates the residential address if no postal address was provided.
        """
        attrs = super().validate(attrs)

        if len(attrs.get("postal_address", [])) == 0:
            attrs["postal_address"] = attrs["residential_address"]
            redis_logger.info(
                f"No postal address provided: copied from residential address",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )

        return attrs

    def to_representation(self, instance):
        """
        FICA status is saved as using yes/no fields on the legacy Zanibal system, instead of True/False.
        """
        ret = super().to_representation(instance)

        if instance.fica_compliant is True:
            ret["ficaCompliant"] = "Y"
        else:
            ret["ficaCompliant"] = "N"

        return ret


class JuristicPersonSerializerV2(CountryFieldMixin, serializers.ModelSerializer):

    contact = ContactSerializerV2()

    bank_account = BankAccountSerializerV2()
    residential_address = ResidentialAddressSerializerV2()
    postal_address = PostalAddressSerializerV2(allow_null=True)

    class Meta:
        abstract = True
        fields = (
            "contact",
            "tax_number",
            "country_of_domicile",
            "resident_status",
            "fica_compliant",
            "bank_account",
            "residential_address",
            "postal_address",
        )


class IndividualSerializerV1(JuristicPersonSerializerV1, NoNoneFieldsModelSerializer):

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
        """
        Derives the client's date of birth from a valid ID number (if available).
        """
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
        """
        Cache identifier types the have been configured in the database to speed up migrations.
        """

        id_doc = IdentifierType.objects.get(type__startswith="Identity")
        drivers_license = IdentifierType.objects.get(type__startswith="Driver")
        passport = IdentifierType.objects.get(type__endswith="passport")

        identifier_type_mappings = {
            "I": (id_doc.id, id_doc.type),
            "R": (drivers_license.id, drivers_license.type),
            "P": (passport.id, passport.type),
        }

        cache.set("identifier_type_mappings", identifier_type_mappings, 300)
        return identifier_type_mappings

    @classmethod
    def _get_identifier_type_mapping(cls, id_type):
        """
        Converts legacy Zanibal 'I', 'R', 'P', identifiers to the relevant object ID of the matching IdentifierType that
        has been configured in the database.
        """
        identifier_type_mappings = cache.get(
            "identifier_type_mappings", cls._generate_identifier_type_mappings()
        )

        try:
            return identifier_type_mappings[id_type][0]
        except KeyError:
            raise ValidationError(_("Unknown identifier type."), code="invalid_identifier")

    @classmethod
    def _get_identifier_type_mapping_reverse(cls, id_object):
        """
        Given an IdentifierType object, map it back to the relevant Zanibal indentifierType character.
        :param id_object: The IdentifierType object linked to this client.
        :return: 'I', 'R', or 'P, depending on whether the IdentifierType is an Identity document, driver's license, or
        passport.
        """
        identifier_type_mappings = cache.get(
            "identifier_type_mappings", cls._generate_identifier_type_mappings()
        )

        for key, value in identifier_type_mappings.items():
            if value[1].lower() == id_object.type.lower():
                return key

        # Not found, use as-is
        return id_object.type

    def _pre_process_data(self, data):
        """
        Generate missing date of birth from ID number.
        """
        data["birthDate"] = data.get(
            "birthDate", self._generate_date_of_birth_from_id(data)
        )

        return data

    def _pre_process_instance(self, instance):
        """
        Convert date of birth back into milliseconds to match legacy Zanibal format.
        """
        instance.date_of_birth = set_zanibal_timestamp_from_date(instance.date_of_birth)

        return instance

    def _post_process_data(self, data):
        """
        Get object IDs for identifier types and sets a date of death for estate lates.
        """
        data["identifier_type"] = self._get_identifier_type_mapping(
            data["identifier_type"]
        )

        label = self.root.initial_data.get("label", "").lower()
        if label.startswith("e/l") or label.startswith("estate late"):
            # Estate late, set a date of death
            dod = timezone.now().strftime("%Y-%m-%d")
            data["date_of_death"] = dod
            redis_logger.info(
                f"Set date of death for estate late {label}.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )

        return data

    def _post_process_instance(self, instance, ret):
        ret["identifierType"] = self._get_identifier_type_mapping_reverse(
            instance.identifier_type
        )

        return ret

    def to_internal_value(self, data):
        data = self._pre_process_data(data)
        data = super().to_internal_value(data)
        data = self._post_process_data(data)

        return data

    def validate_birthDate(self, value):
        return get_date_string_from_zanibal_timestamp(value)

    def to_representation(self, instance):
        instance = self._pre_process_instance(instance)
        ret = super().to_representation(instance)
        ret = self._post_process_instance(instance, ret)

        return ret


class IndividualSerializerV2(JuristicPersonSerializerV2, serializers.ModelSerializer):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.Individual
        fields = (
            "start",
            "end",
            "contact",
            "tax_number",
            "country_of_domicile",
            "resident_status",
            "fica_compliant",
            "bank_account",
            "residential_address",
            "postal_address",
            "identifier",
            "identifier_type",
            "date_of_birth",
            "date_of_death",
            "date_of_insolvency",
            "nationality",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )


class CompanySerializerV1(JuristicPersonSerializerV1, NoNoneFieldsModelSerializer):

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

            log_message = (
                f"Anonymized company name: {original_name} -> {attrs['name']}."
            )

            redis_logger.info(
                log_message[:-2], extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS}
            )

        return attrs


class CompanySerializerV2(JuristicPersonSerializerV2, serializers.ModelSerializer):
    class Meta:
        model = models.Company
        fields = (
            "start",
            "end",
            "contact",
            "tax_number",
            "country_of_domicile",
            "resident_status",
            "fica_compliant",
            "bank_account",
            "residential_address",
            "postal_address",
            "identifier",
            "label",
            "tax_year_end",
        )


class TrustSerializerV1(JuristicPersonSerializerV1, NoNoneFieldsModelSerializer):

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


class TrustSerializerV2(JuristicPersonSerializerV2, serializers.ModelSerializer):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.Trust
        fields = (
            "start",
            "end",
            "contact",
            "tax_number",
            "country_of_domicile",
            "resident_status",
            "fica_compliant",
            "bank_account",
            "residential_address",
            "postal_address",
            "identifier",
            "label",
            "tax_year_end",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )


class ClientSerializerV1(
    AccountDateFrameSerializerMixinV1, NestingSerializer, NoNoneFieldsModelSerializer
):
    CHANNEL_MAPPINGS = {"OFFICE": "E", "WEB": "W"}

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
            # TODO: Handle collisions that could occur if multiple client group names start with the same letter.
            client_group_mappings[group.name[0]] = (group.id, group.name)

        cache.set("client_group_mappings", client_group_mappings, 300)
        return client_group_mappings

    @classmethod
    def _get_client_group_mapping(cls, group):
        client_group_mappings = cache.get(
            "client_group_mappings", cls._generate_client_group_mappings()
        )

        try:
            return client_group_mappings[group][0]
        except KeyError:
            raise ValidationError(_("Unknown client group."), code="invalid_client_group")

    @classmethod
    def _get_client_group_mapping_reverse(cls, group_object):
        client_group_mappings = cache.get(
            "client_group_mappings", cls._generate_client_group_mappings()
        )

        for key, value in client_group_mappings.items():
            if value[1].lower() == group_object.name.lower():
                return key

        # Not found, use as-is
        return group_object.name

    @classmethod
    def _get_channel_mapping(cls, channel):

        if channel in cls.CHANNEL_MAPPINGS:
            return Client.CHANNEL_CHOICES[cls.CHANNEL_MAPPINGS[channel]][0]
        else:
            raise ValidationError(_("Unknown channel"), code="invalid_channel")

    @classmethod
    def _get_channel_mapping_reverse(cls, channel_value):

        for key, value in cls.CHANNEL_MAPPINGS.items():
            if value.lower() == channel_value.lower():
                return key

        # Not found, use as-is
        return channel_value

    def _post_process_data(self, data):
        data["client_group"] = self._get_client_group_mapping(data["client_group"])
        data["channel"] = self._get_channel_mapping(data["channel"])

        return data

    def _post_process_instance(self, instance, ret):
        """
        Final touches for converting Client to legacy Zanibal format. Some fields need to be injected as part of the
        post-processing as we no longer store them in the database (e.g. label).
        """
        ret["customerGroupName"] = self._get_client_group_mapping_reverse(
            instance.client_group
        )
        ret["channel"] = self._get_channel_mapping_reverse(instance.channel)
        ret["id"] = int(ret["id"])
        ret["label"] = instance.get_full_name()

        if instance.is_individual:
            ret["partnerType"] = "INDIVIDUAL"
        else:
            ret["partnerType"] = "COMPANY"

        # TODO: Also need to set customerType once broker features are available.
        return ret

    def to_internal_value(self, data):
        data = super().to_internal_value(data)
        data = self._post_process_data(data)

        return data

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        ret = self._post_process_instance(instance, ret)

        return ret

    def validate_dWTExemptCd(self, value):
        """
        The legacy Zanibal system stored some strange defaults for dividend tax withholding codes. This method cleans
        them all up by replacing them with an empty string instead.
        """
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
        """
        Perform some basic dividend withholding tax code checks based on the client type.
        """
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
        """
        Tries to figure out what type of client can best be used to represent this client in the new system.
        """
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


class ClientSerializerV2(serializers.ModelSerializer):
    """
    Version 2 of the Client serializer - outputs JSON in the same format as stored internally in for the 'Client'
    model.
    """

    user = UserSerializerV2()
    juristic_person_individual = IndividualSerializerV2(allow_null=True, required=False)
    juristic_person_company = CompanySerializerV2(allow_null=True, required=False)
    juristic_person_trust = TrustSerializerV2(allow_null=True, required=False)

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.Client
        fields = (
            "uuid",
            "start",
            "end",
            "user",
            "account_id",
            "client_id",
            "channel",
            "client_group",
            "dwt_exemption_code",
            "dwt_percentage",
            "juristic_person_individual",
            "juristic_person_company",
            "juristic_person_trust",
            "terms_accepted",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )

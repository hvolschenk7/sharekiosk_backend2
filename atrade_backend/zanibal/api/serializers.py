import logging
from collections import OrderedDict
from datetime import datetime

from django.conf import settings
from django.utils import timezone
from django.utils.translation import ugettext_lazy as _
from faker import Faker
from faker_e164.providers import E164Provider
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from atrade_backend.clients.api.serializers import (
    BankSerializerV1,
    BankAccountSerializerV1,
    ResidentialAddressSerializerV1,
    PostalAddressSerializerV1,
    AlternateContactSerializerV1,
    ContactSerializerV1,
    JuristicPersonSerializerV1,
    IndividualSerializerV1,
    CompanySerializerV1,
    TrustSerializerV1,
    ClientSerializerV1,
    AccountDateFrameSerializerMixinV1,
)
from config.settings.base import REDIS_LOGGER
from ...clients.models import AddressModel, Bank
from ...core.logging.utils import EVENT_TYPE, EVENT_COLOR
from ...core.templatetags.logging_extras import SUCCESS, DANGER

DEFAULT_NONE = _("(none provided)")
redis_logger = logging.getLogger(REDIS_LOGGER)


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


class NoNoneFieldsModelSerializer(serializers.ModelSerializer):
    """
    Prevents any fields that have 'None' values from being serialized. Should probably only be used for the legacy
    Zanibal serializers where 'blank' and 'None' are more or less equivalent and can be ignored.
    """

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        ret = OrderedDict(list(filter(lambda x: x[1] is not None, ret.items())))

        return ret


class BankMigrationSerializerV1(BankSerializerV1):
    def validate_setttlementBankName(self, value):
        """
        Tries to correct the various duplicate bank names stored on the legacy Zanibal system by converting them to
        one of the unique names that have been created in the database.
        """
        low_value = value.lower()
        if low_value == "firstrand bank" or low_value == "first national bank":
            redis_logger.info(
                f"Mapped bank name from '{value}' to 'FNB'.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            value = "FNB"

        if low_value == "rmb":
            redis_logger.info(
                f"Mapped bank name from '{value}' to 'RMB Private Bank'.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            value = "RMB Private Bank"

        if low_value == "others banks":
            redis_logger.info(
                f"Mapped bank name from '{value}' to 'Other'.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            value = "Other"

        low_value = value.lower()

        if f"{low_value} bank" in (bank.name.lower() for bank in Bank.objects.all()):
            redis_logger.info(
                f"Mapped bank name from '{value}' to '{value} bank'.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            value += " bank"

        return super().validate_setttlementBankName(value)


class BankAccountMigrationSerializerV1(
    BankAccountSerializerV1, NoNoneFieldsModelSerializer
):
    bank_name = BankMigrationSerializerV1()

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


class AddressMigrationSerializerMixinV1:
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


class ResidentialAddressMigrationSerializerV1(
    ResidentialAddressSerializerV1,
    AddressMigrationSerializerMixinV1,
    NoNoneFieldsModelSerializer,
):
    """
    Serializer for residential addresses. Inherits validations from AddressSerializerMixinV1.
    """

    def to_internal_value(self, data):
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure
        try:
            ret["primaryState"] = self._validate_state(ret["primaryState"])
        except KeyError:
            # Province not set - ignore
            pass

        return super().to_internal_value(ret)

    def validate_primaryCountry(self, value):
        return self._validate_country(value)


class PostalAddressMigrationSerializerV1(
    PostalAddressSerializerV1,
    AddressMigrationSerializerMixinV1,
    NoNoneFieldsModelSerializer,
):
    """
    Serializer for postal addresses. Inherits validations from AddressSerializerMixinV1.
    """

    def to_internal_value(self, data):
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure
        try:
            ret["secondaryState"] = self._validate_state(ret["secondaryState"])
        except KeyError:
            # Province not set - ignore
            pass

        return super().to_internal_value(ret)

    def validate_secondaryCountry(self, value):
        return self._validate_country(value)


class AlternateContactMigrationSerializerV1(
    AlternateContactSerializerV1, NoNoneFieldsModelSerializer
):
    def validate_nextofKinPhone(self, value):
        number = super().validate_nextofKinPhone(value)

        if number != value:
            redis_logger.info(
                f"Converted number '{value}' to international format '{number}'",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
        return number


class ContactMigrationSerializerV1(NoNoneFieldsModelSerializer, ContactSerializerV1):
    def validate_cellPhone(self, value):
        number = super().validate_cellPhone(value)

        if number != value:
            redis_logger.info(
                f"Converted number '{value}' to international format '{number}'",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
        return number

    def validate_homePhone(self, value):
        number = super().validate_homePhone(value)

        if number != value:
            redis_logger.info(
                f"Converted number '{value}' to international format '{number}'",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
        return number

    def validate_officePhone(self, value):
        number = super().validate_officePhone(value)

        if number != value:
            redis_logger.info(
                f"Converted number '{value}' to international format '{number}'",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
        return number

    def validate(self, attrs):
        """
        Ensures that a valid address has been set for the contact on the legacy Zanibal system. If
        'general@atrade.co.za' is currently being used then use the alternate email instead (if available).

        Developer Note: at this stage the intention is to use the email address linked to the User object, not Contact,
        for all outbound client communication - so the email address stored here should just be for reference purposes.
        """

        attrs = super().validate(attrs)

        if attrs["email_address"] in self.EMAIL_PLACEHOLDERS:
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
                    _(
                        "User's email being re-directed - no alternate email address found."
                    ),
                    code="redirected_email",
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


class JuristicPersonMigrationSerializerV1(JuristicPersonSerializerV1):
    contact = ContactMigrationSerializerV1()

    bank_account = BankAccountMigrationSerializerV1()
    residential_address = ResidentialAddressMigrationSerializerV1()
    postal_address = PostalAddressMigrationSerializerV1(required=False)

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
        attrs = super().validate(attrs)

        # Rename country of domicile field.
        try:
            attrs["country_of_domicile"] = attrs["countryOfDomicile"]
            del attrs["countryOfDomicile"]
        except KeyError:
            # Use residential address as country of domicile
            attrs["country_of_domicile"] = attrs["residential_address"].get("country", None)

        # Copy residential address to postal address if no postal address is available
        if len(attrs.get("postal_address", [])) == 0:
            attrs["postal_address"] = attrs["residential_address"]
            redis_logger.info(
                f"No postal address provided: copied from residential address",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )

        # Set address countries to country of domicile if not available
        if attrs["postal_address"].get("country", None) is None:
            attrs["postal_address"]["country"] = attrs["country_of_domicile"]

        if attrs["residential_address"].get("country", None) is None:
            attrs["residential_address"]["country"] = attrs["country_of_domicile"]

        return attrs


class IndividualMigrationSerializerV1(
    IndividualSerializerV1,
    JuristicPersonMigrationSerializerV1,
    NoNoneFieldsModelSerializer,
):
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

    def to_internal_value(self, data):
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure
        # Generate missing date of birth from ID number.
        ret["birthDate"] = ret.get(
            "birthDate", self._generate_date_of_birth_from_id(ret)
        )

        ret = super().to_internal_value(ret)

        # Get object IDs for identifier types and sets a date of death for estate lates.
        label = self.root.initial_data.get("label", "").lower()

        if label.startswith("e/l") or label.startswith("estate late"):
            # Estate late, set a date of death
            dod = timezone.now().strftime("%Y-%m-%d")
            ret["date_of_death"] = dod
            redis_logger.info(
                f"Set date of death for estate late {label}.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )

        return ret


class CompanyMigrationSerializerV1(
    CompanySerializerV1,
    JuristicPersonMigrationSerializerV1,
    NoNoneFieldsModelSerializer,
):
    def to_internal_value(self, data):
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure

        ret = super().to_internal_value(ret)
        ret = _get_organization_contact(self, ret)

        return ret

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


class TrustMigrationSerializerV1(
    TrustSerializerV1, JuristicPersonMigrationSerializerV1, NoNoneFieldsModelSerializer
):
    def to_internal_value(self, data):
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure

        ret = super().to_internal_value(ret)
        ret = _get_organization_contact(self, ret)

        return ret


class ClientMigrationSerializerV1(
    ClientSerializerV1, AccountDateFrameSerializerMixinV1, NoNoneFieldsModelSerializer
):
    juristic_person_individual = IndividualMigrationSerializerV1(
        allow_null=True, required=False
    )
    juristic_person_company = CompanyMigrationSerializerV1(
        allow_null=True, required=False
    )
    juristic_person_trust = TrustMigrationSerializerV1(allow_null=True, required=False)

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

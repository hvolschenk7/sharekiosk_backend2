import logging
from datetime import datetime

from django.conf import settings
from django.utils import timezone
from django.utils.translation import ugettext_lazy as _
from djangoyearlessdate.forms import YearlessDateField
from djangoyearlessdate.helpers import YearlessDate
from faker import Faker
from faker_e164.providers import E164Provider
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from atrade_backend.clients import models
from atrade_backend.clients.api.serializers import (
    BankSerializerV1,
    BankAccountSerializerV1,
    ResidentialAddressSerializerV1,
    PostalAddressSerializerV1,
    AlternateContactSerializerV1,
    ContactSerializerV1,
    JuristicPersonSerializerV1,
    TrustSerializerV1,
    ClientSerializerV1,
    get_identifier_type_id, get_identifier_type_representation)
from atrade_backend.users.api.serializers import UserSerializerV1
from atrade_backend.zanibal.utils import get_date_from_zanibal_timestamp, get_zanibal_timestamp_from_date
from config.settings.base import REDIS_LOGGER
from ...clients.models import AddressModel, Bank, JURISTIC_PERSON_INDIVIDUAL, JURISTIC_PERSON_COMPANY
from ...core.logging.utils import EVENT_TYPE, EVENT_COLOR
from ...core.templatetags.logging_extras import SUCCESS, DANGER

DEFAULT_NONE = _("(none provided)")
redis_logger = logging.getLogger(REDIS_LOGGER)


class UserMigrationSerializerV1(UserSerializerV1):
    def _to_internal_value_pre(self, data):
        ret = super()._to_internal_value_pre(data)

        if settings.ZANIBAL_DATA_SCRAMBLE is True:
            ret["email"] = "portal@atrade.co.za"
            ret["password"] = "!Password123#"

        return ret


class BankMigrationSerializerV1(BankSerializerV1):
    # def __init__(self, instance=None, data=empty, **kwargs):
    #     super().__init__(instance=instance, data=data, **kwargs)
    #
    #     # Bank names need to exist already during migration - remove uniqueness check.
    #     self.fields["name"].validators = [
    #         validator
    #         for validator in self.fields["name"].validators
    #         if not isinstance(validator, UniqueValidator)
    #     ]

    def validate_name(self, value):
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
            value += " Bank"

        if not Bank.objects.filter(name=value).exists():
            raise ValidationError(_("Unknown bank name."), code="invalid_bank_name")

        return value


class BankAccountMigrationSerializerV1(
    BankAccountSerializerV1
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

    def validate_province(self, value):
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

    def validate_country(self, value):
        """
        Replace country names stored on legacy Zanibal system with the equivalent 2-digit country code.
        """
        if value.lower() == "south africa":
            redis_logger.info(
                f"Replaced country string '{value}' with code 'ZA'",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            return "ZA"

        return value


class ResidentialAddressMigrationSerializerV1(
    ResidentialAddressSerializerV1,
    AddressMigrationSerializerMixinV1,
):
    """
    Serializer for residential addresses. Inherits validations from AddressSerializerMixinV1.
    """
    pass


class PostalAddressMigrationSerializerV1(
    PostalAddressSerializerV1,
    AddressMigrationSerializerMixinV1,
):
    """
    Serializer for postal addresses. Inherits validations from AddressSerializerMixinV1.
    """
    pass


class AlternateContactMigrationSerializerV1(
    AlternateContactSerializerV1
):

    def validate_phone(self, value):
        number = super().validate_phone(value)

        if number != value:
            redis_logger.info(
                f"Converted number '{value}' to international format '{number}'",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
        return number


class ContactMigrationSerializerV1(ContactSerializerV1):

    alternate_contact = AlternateContactMigrationSerializerV1(required=False)

    def validate_cell_phone(self, value):
        number = super().validate_cell_phone(value)

        if number != value:
            redis_logger.info(
                f"Converted number '{value}' to international format '{number}'",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
        return number

    def validate_home_phone(self, value):
        number = super().validate_home_phone(value)

        if number != value:
            redis_logger.info(
                f"Converted number '{value}' to international format '{number}'",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
        return number

    def validate_work_phone(self, value):
        number = super().validate_work_phone(value)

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

        if settings.ZANIBAL_DATA_SCRAMBLE is False:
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

        return attrs

    def _to_internal_value_post(self, data):
        if settings.ZANIBAL_DATA_SCRAMBLE is True:
            # Scramble personal contact details for testing and dry runs.
            fake = Faker()
            fake.add_provider(E164Provider)

            scramble_mapping = {
                "first_name": (data["first_name"], fake.first_name()),
                "last_name": (data["last_name"], fake.last_name()),
                "email_address": (data["email_address"], "portal@atrade.co.za"),
                "cell_phone": (data["cell_phone"], fake.e164()),
            }

            for key, mapping in list(scramble_mapping.items()):
                data[key] = mapping[1]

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

        return data


class JuristicPersonMigrationSerializerV1(JuristicPersonSerializerV1):
    contact = ContactMigrationSerializerV1()

    bank_account = BankAccountMigrationSerializerV1()
    residential_address = ResidentialAddressMigrationSerializerV1()
    postal_address = PostalAddressMigrationSerializerV1(required=False)

    def validate_tax_number(self, value):
        """
        A value of '0' is stored on the legacy Zanibal system if a client does not have a tax number. This causes
        Django's uniqueness checks to fail - use an empty string instead.
        """
        if value == "0" or value == "N/A":
            redis_logger.info(
                f"Set blank tax number '{value}' to ''.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            value = ""

        return value

    def _to_internal_value_pre(self, data):
        ret = super()._to_internal_value_pre(data)

        # Copy residential address to postal address if no postal address is available
        postal_address_fields = [
            field.name for field in self.fields["postal_address"]
        ]
        if "postal_address" not in ret and "residential_address" in ret:
            ret["postal_address"] = {}  # Add postal address placeholder so long.

        if all(ret["postal_address"].get(field, None) is None for field in postal_address_fields):
            for field in postal_address_fields:
                try:
                    ret["postal_address"][field] = ret["residential_address"][field]
                except KeyError:
                    # Field does not exist - ignore
                    pass

            redis_logger.info(
                f"No postal address provided: copied from residential address",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )

        # Set address countries to 'country of domicile' if not available
        for address in ["residential_address", "postal_address"]:
            if ret[address].get("country", None) is None:
                ret[address]["country"] = ret["country_of_domicile"]

        return ret


class IndividualMigrationSerializerV1(
    JuristicPersonMigrationSerializerV1,
):
    class Meta:
        model = models.Individual
        fields = (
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
            "nationality",
        )

        field_mappings = {
            "tax_number": "taxIdNumber",
            "country_of_domicile": "countryOfDomicile",
            "resident_status": "residentStatus",
            "fica_compliant": "ficaCompliant",
            "identifier_type": "identifierType",
            "date_of_birth": "birthDate"
        }

    @classmethod
    def _generate_date_of_birth_from_id(cls, data):
        """
        Derives the client's date of birth from a valid ID number (if available).
        """
        dob = None
        try:
            if (
                data.get("date_of_birth", None) is None
                and (data["identifier_type"] == "I" or data["identifier_type"] == "R")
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

    def _to_internal_value_pre(self, data):
        ret = super()._to_internal_value_pre(data)

        if "date_of_birth" not in ret:
            ret["date_of_birth"] = get_date_from_zanibal_timestamp(
                self._generate_date_of_birth_from_id(ret)
            )
        elif type(ret["date_of_birth"]) == int:
            ret["date_of_birth"] = get_date_from_zanibal_timestamp(ret["date_of_birth"])

        ret["identifier_type"] = get_identifier_type_id(ret["identifier_type"])

        # Get object IDs for identifier types and sets a date of death for estate lates.
        label = data.get("label", "").lower()

        if label.startswith("e/l") or label.startswith("estate late"):
            # Estate late, set a date of death
            dod = timezone.now().strftime("%Y-%m-%d")
            ret["date_of_death"] = dod
            redis_logger.info(
                f"Set date of death for estate late {label}.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )

        return ret

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        ret["birthDate"] = get_zanibal_timestamp_from_date(instance.date_of_birth)

        ret["identifierType"] = get_identifier_type_representation(
            instance.identifier_type.type
        )

        return ret


class CompanyMigrationSerializerV1(
    JuristicPersonMigrationSerializerV1,
):
    class Meta:
        model = models.Company

        fields = (
            "contact",
            "tax_number",
            "country_of_domicile",
            "resident_status",
            "fica_compliant",
            "bank_account",
            "residential_address",
            "postal_address",
            "registration_number",
            "name",
            "tax_year_end",
        )

        field_mappings = {
            "tax_number": "taxIdNumber",
            "country_of_domicile": "countryOfDomicile",
            "resident_status": "residentStatus",
            "fica_compliant": "ficaCompliant",
            "registration_number": "identifier",
            "name": "label",
        }

    def _to_internal_value_pre(self, data):
        ret = super()._to_internal_value_pre(data)

        if "contact" in ret and "alternate_contact" in ret["contact"]:
            if ret["contact"].get("first_name", None) is None:
                ret["contact"]["first_name"] = "".join(ret["contact"]["alternate_contact"]["name"].split()[:-1])

            if ret["contact"].get("last_name", None) is None:
                ret["contact"]["last_name"] = "".join(ret["contact"]["alternate_contact"]["name"].split()[-1])

            if ret["contact"].get("cell_phone", None) is None:
                ret["contact"]["cell_phone"] = ret["contact"]["alternate_contact"]["phone"]

            if ret["contact"].get("email_address", None) is None:
                ret["contact"]["email_address"] = ret["contact"]["alternate_contact"]["email"]

        ret["tax_year_end"] = "0228"

        if settings.ZANIBAL_DATA_SCRAMBLE is True:
            fake = Faker()

            original_name = ret["name"]
            ret["name"] = fake.company()

            log_message = (
                f"Anonymized company name: {original_name} -> {ret['name']}."
            )

            redis_logger.info(
                log_message[:-2], extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS}
            )

        return ret

    def _to_representation_post(self, data):
        ret = super()._to_representation_post(data)

        try:
            del ret["tax_year_end"]  # Zanibal does not store tax_year_end
            del ret["label"]  # Will clash with label generated by client serializer
        except KeyError:
            pass

        ret["identifierType"] = "I"
        ret["nationality"] = ret["countryOfDomicile"]

        return ret


class TrustMigrationSerializerV1(
    TrustSerializerV1, JuristicPersonMigrationSerializerV1
):
    pass  # Only keep class definition to define inheritance hierarchy.


class ClientMigrationSerializerV1(
    ClientSerializerV1,
):

    user = UserMigrationSerializerV1()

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

        if attrs.get(JURISTIC_PERSON_INDIVIDUAL, None) is not None:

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

        if attrs.get(JURISTIC_PERSON_COMPANY, None) is not None:

            if attrs["dwt_percentage"] != 0:
                redis_logger.info(
                    f"Converted invalid dividend withholding tax percentage {attrs['dwt_percentage']} "
                    f"for companies to '0'.",
                    extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
                )
                attrs["dwt_percentage"] = 0

        return attrs

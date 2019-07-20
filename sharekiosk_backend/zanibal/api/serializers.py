import logging
from datetime import datetime

from django.conf import settings
from django.utils import timezone
from django.utils.translation import ugettext_lazy as _
from faker import Faker
from faker_e164.providers import E164Provider
from rest_framework.exceptions import ValidationError
from rest_framework.fields import empty

from sharekiosk_backend.clients import models
from sharekiosk_backend.clients.api.serializers import (
    BankSerializerV1,
    BankAccountSerializerV1,
    ResidentialAddressSerializerV1,
    PostalAddressSerializerV1,
    AlternateContactSerializerV1,
    ContactSerializerV1,
    JuristicPersonSerializerV1,
    ClientSerializerV1,
    get_identifier_type_id,
    get_identifier_type_representation,
    validate_phone_number,
)
from sharekiosk_backend.core.utils import rec_merge
from sharekiosk_backend.users.api.serializers import UserSerializerV1
from sharekiosk_backend.zanibal.utils import (
    get_date_from_zanibal_timestamp,
    get_zanibal_timestamp_from_date,
)
from config.settings.base import REDIS_LOGGER
from ...clients.models import (
    AddressModel,
    Bank,
    JURISTIC_PERSON_INDIVIDUAL,
    JURISTIC_PERSON_COMPANY,
    JURISTIC_PERSON_TRUST,
)
from ...core.logging.utils import EVENT_TYPE, EVENT_COLOR
from ...core.templatetags.logging_extras import SUCCESS, DANGER, WARNING

DEFAULT_NONE = _("(none provided)")
redis_logger = logging.getLogger(REDIS_LOGGER)


class DataScramblingSerializerMixin:
    """
    Mixin that can be used to scramble data by setting settings.ZANIBAL_DATA_SCRAMBLE to True.

    Scrambling takes place in 'to_internal_value', after all other pre-processing has been completed in
    '_to_internal_value_pre'.

    Note that scrambling is done only once, so if any of the serializer's data is changed these will not
    be scrambled. Either create a new serializer instance with the new data, or enhance this implementation
    to detect changes.
    """

    @property
    def is_scrambled(self):
        """
        :return: True if data for this serializer has already been scrambled. False otherwise.
        """
        try:
            return self._is_scrambled

        except AttributeError:
            self._is_scrambled = False
            return self._is_scrambled

    def _scramble_data(self, data):
        return data

    def to_internal_value(self, data):
        ret = super().to_internal_value(data)

        if settings.ZANIBAL_DATA_SCRAMBLE and not self.is_scrambled:
            ret = self._scramble_data(ret)
            self._is_scrambled = True

        return ret


class UserMigrationSerializerV1(DataScramblingSerializerMixin, UserSerializerV1):
    def _scramble_data(self, data):

        ret = super()._scramble_data(data)

        ret["email"] = "portal@atrade.co.za"
        ret["password"] = "!Password123#"

        return ret


class BankMigrationSerializerV1(BankSerializerV1):
    def _to_internal_value_pre(self, data):
        """
        Tries to correct the various duplicate bank names stored on the legacy Zanibal system by converting them to
        one of the unique names that have been created in the database.
        """
        ret = super()._to_internal_value_pre(data)

        if ret is empty:
            # No bank name provided - nothing to do
            return ret

        name = ret["name"]
        low_value = name.lower()

        if low_value == "firstrand bank" or low_value == "first national bank":
            redis_logger.info(
                f"Mapped bank name from '{name}' to 'FNB'.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            ret["name"] = "FNB"

        elif low_value == "rmb":
            redis_logger.info(
                f"Mapped bank name from '{name}' to 'RMB Private Bank'.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            ret["name"] = "RMB Private Bank"

        elif low_value == "others banks":
            redis_logger.info(
                f"Mapped bank name from '{name}' to 'Other'.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            ret["name"] = "Other"

        else:
            all_banks = [bank.name for bank in Bank.objects.all()]
            low_all_banks = [bank.lower() for bank in all_banks]

            bank_name_with_suffix = f"{low_value} bank"
            if bank_name_with_suffix in low_all_banks:
                new_name = all_banks[low_all_banks.index(bank_name_with_suffix)]
                # Bank does not have'bank' suffix.
                redis_logger.info(
                    f"Mapped bank name from '{name}' to '{new_name}'.",
                    extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
                )
                ret["name"] = new_name

            else:
                for idx, bank in enumerate(low_all_banks):
                    if low_value.startswith(bank) and len(low_value) > len(bank):
                        # Bank name has different suffix - discard and use official bank name.
                        redis_logger.info(
                            f"Mapped bank name from '{name}' to '{all_banks[idx]}'.",
                            extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
                        )

                        ret["name"] = all_banks[idx]
                        break
                    elif low_value == bank and name != all_banks[idx]:

                        # Bank exists but capitalization is different - fix.
                        redis_logger.info(
                            f"Fixed capitalization of bank name '{name}' to '{all_banks[idx]}'.",
                            extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
                        )
                        ret["name"] = all_banks[idx]
                        break

            if ret["name"] not in all_banks:
                # Giving up.
                raise ValidationError(
                    {"name": _("Unknown bank name.")}, code="invalid_bank_name"
                )

        return ret


class BankAccountMigrationSerializerV1(BankAccountSerializerV1):
    bank_name = BankMigrationSerializerV1()

    def _to_internal_value_pre(self, data):

        ret = super()._to_internal_value_pre(data)

        if ret is empty:
            return ret

        if "account_holder" not in ret:
            # Derive default account holder name from available name data
            name = data.get("label", None)

            if name is None:
                name = data.get("firstName", "")
                name = " ".join([name, data.get("lastName", "")]).strip()

            ret["account_holder"] = name
            redis_logger.info(
                f"Derived new bank account holder name '{ret['account_holder']}'.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )

        return ret


class AddressMigrationSerializerMixinV1:
    def _to_internal_value_pre(self, data):
        """
        Tries to fix provinces stored on legacy Zanibal system.
        """
        ret = super()._to_internal_value_pre(data)

        if ret is empty:
            return ret

        country = ret.get("country", "")
        if (
            country.lower() == "botswana"
        ):  # See https://github.com/pallidus-fintech/sharekiosk_backend/issues/50
            ret["country"] = "BW"

        if (
            country.lower() == "united kingdom"
        ):  # See https://github.com/pallidus-fintech/sharekiosk_backend/issues/50
            ret["country"] = "GB"

        province_name = ret.get("province", None)
        if (
            province_name is not None
            and province_name not in AddressModel.PROVINCE_CHOICES
        ):
            province_name = self._apply_province_name_fixes(province_name)
            province_name_lower = province_name.lower()

            # Not a valid choice, check capitalization
            for province in AddressModel.PROVINCE_CHOICES:
                if province_name_lower == province[0].lower():
                    redis_logger.info(
                        f"Fixed capitalization for province '{province_name}' to '{province[0]}'.",
                        extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
                    )
                    ret["province"] = province[0]
                    return ret

            raise ValidationError(
                {"province": _("Invalid province.")}, code="invalid_province"
            )

        return ret

    def _apply_province_name_fixes(self, value):
        orig_value = value
        low_value = value.lower()

        if (
            "natal" in low_value or "zulu" in low_value
        ) and low_value != "kwazulu-natal":
            value = "KwaZulu-Natal"
            redis_logger.info(
                f"Fixed capitalization for province '{orig_value}' to 'KwaZulu-Natal'.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )

        return value


class ResidentialAddressMigrationSerializerV1(
    AddressMigrationSerializerMixinV1, ResidentialAddressSerializerV1
):
    """
    Serializer for residential addresses. Inherits validations from AddressSerializerMixinV1.
    """

    pass


class PostalAddressMigrationSerializerV1(
    AddressMigrationSerializerMixinV1, PostalAddressSerializerV1
):
    """
    Serializer for postal addresses. Inherits validations from AddressSerializerMixinV1.
    """

    pass


class AlternateContactMigrationSerializerV1(AlternateContactSerializerV1):
    def validate_phone(self, value):
        number = super().validate_phone(value)

        if number != value:
            redis_logger.info(
                f"Converted alternate contact number '{value}' to international format '{number}'",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
        return number

    def _to_internal_value_pre(self, data):
        ret = super()._to_internal_value_pre(data)

        if ret is not empty and (
            ret is None or all(value == "" for value in ret.values())
        ):
            # No next of kin information available...
            return empty

        return ret


class ContactMigrationSerializerV1(DataScramblingSerializerMixin, ContactSerializerV1):

    alternate_contact = AlternateContactMigrationSerializerV1(
        required=False, allow_null=True
    )

    def validate_cell_phone(self, value):
        number = super().validate_cell_phone(value)

        if number != value:
            redis_logger.info(
                f"Converted cell number '{value}' to international format '{number}'",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
        return number

    def validate_home_phone(self, value):
        number = super().validate_home_phone(value)

        if number != value:
            redis_logger.info(
                f"Converted home number '{value}' to international format '{number}'",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
        return number

    def validate_work_phone(self, value):
        number = super().validate_work_phone(value)

        if number != value:
            redis_logger.info(
                f"Converted work number '{value}' to international format '{number}'",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
        return number

    def _to_internal_value_pre(self, data):
        """
        Ensures that a valid address has been set for the contact on the legacy Zanibal system. If
        'general@atrade.co.za' is currently being used then use the alternate email instead (if available).

        Developer Note: at this stage the intention is to use the email address linked to the User object, not Contact,
        for all outbound client communication - so the email address stored here should just be for reference purposes.
        """

        ret = super()._to_internal_value_pre(data)

        if ret is empty:
            return ret

        if settings.ZANIBAL_DATA_SCRAMBLE is False:

            if ret["email_address"] in self.EMAIL_PLACEHOLDERS:
                # Legacy placeholder - try to find user's real email address
                try:
                    ret["email_address"] = data["emailAddress2"]
                    redis_logger.info(
                        f"Set validated email address '{ret['email_address']}'",
                        extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
                    )
                except KeyError:
                    raise ValidationError(
                        {
                            "email_address": _(
                                "User's email being re-directed - no alternate email address found."
                            )
                        },
                        code="redirected_email",
                    )

        return ret

    def _scramble_data(self, data):

        ret = super()._scramble_data(data)

        # Scramble personal contact details for testing and dry runs.
        fake = Faker()
        fake.add_provider(E164Provider)

        scramble_mapping = {
            "first_name": (ret.get("first_name", ""), fake.first_name()),
            "last_name": (ret["last_name"], fake.last_name()),
            "email_address": (ret["email_address"], "portal@atrade.co.za"),
            "cell_phone": (ret["cell_phone"], validate_phone_number(fake.e164())),
        }

        for key, mapping in list(scramble_mapping.items()):
            ret[key] = mapping[1]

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

        return ret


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
        elif any(word in value.lower() for word in ["no", "not", "none"]):
            redis_logger.info(
                f"No tax number ({value})? Blanking out to ''.",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )
            value = ""

        return value

    def _to_internal_value_pre(self, data):
        ret = super()._to_internal_value_pre(data)

        # Copy residential address to postal address if no postal address is available
        postal_address_fields = [field.name for field in self.fields["postal_address"]]
        if "postal_address" not in ret and "residential_address" in ret:
            ret["postal_address"] = {}  # Add postal address placeholder so long.

        if all(
            ret["postal_address"].get(field, None) is None
            for field in postal_address_fields
        ):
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

        if ret["country_of_domicile"].lower() == "south africa":
            # Convert to two-character country code.
            ret["country_of_domicile"] = "ZA"

            redis_logger.info(
                "Converted country of domicile 'South Africa' to two character country code 'ZA'",
                extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
            )

        # Set the address' country to 'country of domicile' if not available
        for address in ["residential_address", "postal_address"]:
            if ret[address].get("country", None) is None:

                ret[address]["country"] = ret["country_of_domicile"]

                redis_logger.info(
                    f"No country provided for {getattr(self.Meta.model, address).field.verbose_name}. "
                    f"Using country of domicile '{ret['country_of_domicile']}.",
                    extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
                )

            if ret[address]["country"].lower() == "south africa":

                old_value = ret[address]["country"]
                ret[address]["country"] = "ZA"

                redis_logger.info(
                    f"Replaced {getattr(self.Meta.model, address).field.verbose_name} country string "
                    f"'{old_value}' with code '{ret[address]['country']}'",
                    extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS},
                )

        return ret


class IndividualMigrationSerializerV1(JuristicPersonMigrationSerializerV1):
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
            "date_of_birth": "birthDate",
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
                dob = (datetime.strptime(data["identifier"][0:6], "%y%m%d")).date()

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
            ret["date_of_birth"] = self._generate_date_of_birth_from_id(ret)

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
    DataScramblingSerializerMixin, JuristicPersonMigrationSerializerV1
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
            if (
                ret["contact"].get("first_name", None) is None
                or len(ret["contact"].get("first_name")) == 0
            ):
                alternate_contact_name = ret["contact"]["alternate_contact"][
                    "name"
                ].split()
                if len(alternate_contact_name) > 2:
                    redis_logger.info(
                        f"Name and surname check required for {alternate_contact_name}",
                        extra={EVENT_TYPE: "serializer", EVENT_COLOR: WARNING},
                    )

                ret["contact"]["first_name"] = " ".join(alternate_contact_name[:-1])

                ret["contact"]["last_name"] = alternate_contact_name[-1]

            if ret["contact"].get("cell_phone", None) is None:
                ret["contact"]["cell_phone"] = ret["contact"]["alternate_contact"][
                    "phone"
                ]

            if ret["contact"].get("email_address", None) is None:
                ret["contact"]["email_address"] = ret["contact"]["alternate_contact"][
                    "email"
                ]

            if (
                len(
                    [
                        value
                        for value in ret["contact"]["alternate_contact"]
                        if value != ""
                    ]
                )
                == 1
                and "name" in ret["contact"]["alternate_contact"]
            ):
                # 'name' is the only alternate contact details provided. We can omit all alternate contact details
                # after moving name to 'contact' above.
                ret["contact"]["alternate_contact"] = empty

        ret["tax_year_end"] = "0228"

        return ret

    def _scramble_data(self, data):
        ret = super()._scramble_data(data)

        fake = Faker()

        original_name = ret["name"]
        ret["name"] = fake.company()

        log_message = f"Anonymized company name: {original_name} -> {ret['name']}."

        redis_logger.info(
            log_message[:-2], extra={EVENT_TYPE: "serializer", EVENT_COLOR: SUCCESS}
        )

        return ret

    def _to_representation_post(self, data):
        ret = super()._to_representation_post(data)

        try:
            del ret["tax_year_end"]  # Zanibal does not store tax_year_end
        except KeyError:
            pass

        ret["identifierType"] = "I"
        ret["nationality"] = ret["countryOfDomicile"]

        return ret


class TrustMigrationSerializerV1(CompanyMigrationSerializerV1):
    class Meta:
        model = models.Trust

        fields = (
            "contact",
            "tax_number",
            "country_of_domicile",
            "resident_status",
            "fica_compliant",
            "bank_account",
            "residential_address",
            "postal_address",
            "trust_number",
            "name",
            "tax_year_end",
        )

        field_mappings = {
            "tax_number": "taxIdNumber",
            "country_of_domicile": "countryOfDomicile",
            "resident_status": "residentStatus",
            "fica_compliant": "ficaCompliant",
            "trust_number": "identifier",
            "name": "label",
        }


class ClientMigrationSerializerV1(ClientSerializerV1):
    class Meta:
        model = models.Client

        fields = (
            "uuid",
            "start",
            "end",
            "channel",
            "user",
            "zanibal_id",
            "zanibal_client_number",
            "account_id",
            "client_id",
            "client_group",
            "dwt_exemption_code",
            "dwt_percentage",
            JURISTIC_PERSON_INDIVIDUAL,
            JURISTIC_PERSON_COMPANY,
            JURISTIC_PERSON_TRUST,
            "terms_accepted",
            "registry_sync_active",
        )

        field_mappings = {
            "start": "accountOpened",
            "end": "active",
            "zanibal_id": "id",
            "zanibal_client_number": "name",
            "client_group": "customerGroupName",
            "dwt_exemption_code": "dWTExemptCd",
            "dwt_percentage": "dWTOverridePerc",
            "terms_accepted": "termsAndCondAccepted",
        }

    user = UserMigrationSerializerV1()

    juristic_person_individual = IndividualMigrationSerializerV1(
        allow_null=True, required=False
    )
    juristic_person_company = CompanyMigrationSerializerV1(
        allow_null=True, required=False
    )
    juristic_person_trust = TrustMigrationSerializerV1(allow_null=True, required=False)

    def _to_internal_value_pre(self, data):

        ret = super()._to_internal_value_pre(data)

        is_active = (
            "end" not in ret
        )  # Record is active if it has not been delimited with an end date
        ret["registry_sync_active"] = is_active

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

    def update(self, instance, validated_data):
        # Use ClientSerializerV1 for converting to internal values - prevents data migration conversions
        # from running again.
        validated_data = rec_merge(
            ClientSerializerV1(instance).to_internal_value(self.data), validated_data
        )
        return self._submit_form(validated_data, instance=instance)

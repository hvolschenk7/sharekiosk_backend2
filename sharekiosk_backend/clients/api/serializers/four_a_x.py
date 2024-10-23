import datetime
import copy
from decimal import Decimal
from functools import lru_cache
from typing import Sequence, Tuple, Mapping

from django.utils import timezone

from datetime import timezone as timezone_infor

from django.utils.translation import gettext_lazy as _
from django_countries.serializers import CountryFieldMixin
from phonenumber_field.validators import validate_international_phonenumber
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.fields import empty

from sharekiosk_backend.clients import models
from sharekiosk_backend.clients.api.serializers.core import (
    validate_phone_number,
    ClientSerializerMixin,
)

from sharekiosk_backend.clients.models import (
    IdentifierType,
    ClientGroup,
    JURISTIC_PERSON_INDIVIDUAL,
    JURISTIC_PERSON_COMPANY,
    JURISTIC_PERSON_TRUST,
    JuristicPersonMixin,
)
from sharekiosk_backend.core import utils
from sharekiosk_backend.core.api.serializers import (
    FlatJSONSerializer,
    DeleteNoneSerializerMixin,
    MappedFieldsSerializerMixin,
    UniqueFieldsMixin,
    BrokerValidationSerializerMixin,
)


@lru_cache(maxsize=2)
def _get_identifier_type_mappings(mappings: Sequence[Tuple[int, str]] = None):
    """
    This implementation is probably over-complicated, but it does offer the convenience of being able to define
    the identifier type mappings dynamically based on a handful of types that are expected to be pre-configured
    in the database. It also does some basic validation to ensure that mappings are available for all of the
    identifier types that currently exist in the database.

    :param mappings: The identifier types to be mapped as a sequence of (code, type) tuples.
    :return: Identifier type mappings for use in serializers.
    """

    if mappings is None:
        mappings = (
            (1, "Identity document"),
            (2, "International passport"),
            (4, "Driver's license"),
        )

    identifier_type_mappings = {}

    for code, type_name in mappings:
        id_, type_ = IdentifierType.objects.values_list("id", "type").get(
            type=type_name
        )
        identifier_type_mappings[code] = (id_, type_)

    if len(identifier_type_mappings) < IdentifierType.objects.count():
        raise ValidationError(
            _(
                "Unknown identifier types were found for which no mappings are configured"
            ),
            code="invalid_identifier",
        )

    return identifier_type_mappings


def get_identifier_type_id(id_type):
    """
    Finds the instance database ID for the identifier type provided.

    :param id_type: An Identifier instance or the text description for an Identifier instance.
    :return: The database ID of the matching identifier type.
    :raises: ValidationError if the id could not be retrieved.
    """
    try:
        # Try object
        return id_type.id
    except AttributeError:
        # Not an identifier type instance, continue.
        pass

    identifier_type_mappings = _get_identifier_type_mappings()

    try:
        # Look up ID by key
        return identifier_type_mappings[id_type][0]
    except KeyError:
        # Look up ID by value
        for key, value in identifier_type_mappings.items():
            if value[1].lower() == id_type.lower():
                return value[0]

        raise ValidationError(_("Unknown identifier type."), code="invalid_identifier")


def get_identifier_type_representation(id_type):
    """
    Given an IdentifierType type, map it back to the relevant registry id_type character.

    :param id_type: The IdentifierType object, database id, or full text description of the IdentifierType type
    linked to this client.
    :return: 'I', 'R', or 'P, depending on whether the IdentifierType is an Identity document, driver's license, or
    passport.
    """

    id_type_id = get_identifier_type_id(id_type)

    identifier_type_mappings = _get_identifier_type_mappings()

    for key, value in identifier_type_mappings.items():
        if value[0] == id_type_id:
            return key

    raise ValidationError(_("Unknown identifier type."), code="invalid_identifier")


@lru_cache(maxsize=2)
def _get_client_group_mappings(mappings: Sequence[Tuple[int, str]] = None):
    """
    This implementation is probably over-complicated, but it does offer the convenience of being able to define
    the client group mappings dynamically based on a handful of group names that are expected to be pre-configured
    in the database. It also does some basic validation to ensure that mappings are available for all of the
    client groups that currently exist in the database.

    :param mappings: The client group names to be mapped as a sequence of (code, name) tuples.
    :return: Client group name mappings for use in serializers.
    """
    if mappings is None:
        mappings = ((0, "Private"), (1, "Institutional"), (2, "Regular"))

    client_group_mappings = {}

    for code, group_name in mappings:
        group = ClientGroup.objects.get(name=group_name)
        client_group_mappings[code] = (group.id, group.name)

    if len(client_group_mappings) < ClientGroup.objects.count():
        raise ValidationError(
            _("Unknown client groups were found for which no mappings are configured"),
            code="invalid_client_group",
        )

    return client_group_mappings


def get_client_group_id(group):
    """
    A convenience method for looking up the database ID for a ClientGroup. This function is very permissive in terms
    of the range of input values that it will accept specifically so that we can accommodate looking up client groups
    at various points in the serialization / de-serialization process.

    :param group: Can be either a ClientGroup instance or the name of a ClientGroup instance.
    :return: The database id of the ClientGroup.
    """
    try:
        # Try object
        return group.id
    except AttributeError:
        # Not a group instance, continue.
        pass

    client_group_mappings = _get_client_group_mappings()

    try:
        # Look up group by key
        return client_group_mappings[group][0]
    except KeyError:
        # Look up group by value
        for key, value in client_group_mappings.items():
            if value[1].lower() == group.lower():
                return value[0]

        raise ValidationError(_("Unknown client group."), code="invalid_client_group")


def get_client_group_representation(group):

    group_id = get_client_group_id(group)

    client_group_mappings = _get_client_group_mappings()

    for key, value in client_group_mappings.items():
        if value[0] == group_id:
            return key

    raise ValidationError(_("Unknown client group."), code="invalid_client_group")


class BankSerializer4AX(
    FlatJSONSerializer,
    UniqueFieldsMixin,
    MappedFieldsSerializerMixin,
    serializers.ModelSerializer,
):
    class Meta:
        model = models.Bank
        fields = ("name",)

        field_mappings = {"name": "bank_name"}


class BankAccountSerializer4AX(
    FlatJSONSerializer,
    DeleteNoneSerializerMixin,
    CountryFieldMixin,
    MappedFieldsSerializerMixin,
    serializers.ModelSerializer,
):

    bank_name = BankSerializer4AX()

    class Meta:
        model = models.BankAccount
        fields = (
            "bank_name",
            "account_holder",
            "account_number",
            "branch",
            "branch_code",
        )

        field_mappings = {"account_holder": "account_name", "branch": "branch_name"}

    def _to_internal_value_pre(self, data):
        ret = {**data}
        try:
            # WORKAROUND: Resolve collision on 'bank_name' field
            if isinstance(ret["bank_name"], str):
                ret["bank_name"] = {"bank_name": ret["bank_name"]}
        except KeyError:
            # Already converted - continue
            pass

        ret = super()._to_internal_value_pre(ret)

        return ret

    def _to_representation_post(self, data):
        ret = super()._to_representation_post(data)

        try:
            # WORKAROUND: Resolve collision on 'bank_name' field
            if isinstance(ret["bank_name"], Mapping):
                ret["bank_name"] = ret.pop("bank_name")["bank_name"]
        except KeyError:
            # Already converted - continue
            pass

        return ret


class AddressSerializerMixin:
    """ Utility class for converting addresses between their one- and two-line representations """

    @classmethod
    def split_address_line(cls, address_line):
        try:
            line_1, line_2 = address_line.rsplit(",", maxsplit=1)
            return line_1.strip(), line_2.strip()
        except ValueError:
            # Only one address line available
            return address_line.strip()

    @classmethod
    def combine_address_lines(cls, *address_lines):
        return ", ".join(address_line.strip(", ") for address_line in address_lines)

    def _to_internal_value_pre(self, data):
        ret = super()._to_internal_value_pre(data)
        try:
            # WORKAROUND: Resolve collision on 'residential_address' field
            ret["line_1"], ret["line_2"] = self.split_address_line(ret["line_1"])
        except (KeyError, ValueError):
            # Address line already converted - continue
            pass

        return ret

    def _to_representation_post(self, data):
        ret = super()._to_representation_post(data)

        # Concatenate the address into one line
        mapped_field_name = self.Meta.field_mappings["line_1"]
        try:
            ret[mapped_field_name] = self.combine_address_lines(
                *(ret[mapped_field_name].strip(", "), ret["line_2"].strip(", "))
            )
            del ret["line_2"]
        except KeyError:
            # Already joined - continue
            pass

        return ret


class ResidentialAddressSerializer4AX(
    AddressSerializerMixin,
    FlatJSONSerializer,
    DeleteNoneSerializerMixin,
    MappedFieldsSerializerMixin,
    serializers.ModelSerializer,
):
    """
    Serializer for syncing residential addresses with the 4AX registry system.
    """

    class Meta:
        model = models.ResidentialAddress
        fields = ("line_1", "line_2", "city", "province", "country")

        field_mappings = {
            "line_1": "residential_address",
            "city": "residential_address_city",
            "province": "ward",
            "country": "country_of_domicile",
        }


class PostalAddressSerializer4AX(
    AddressSerializerMixin,
    FlatJSONSerializer,
    DeleteNoneSerializerMixin,
    MappedFieldsSerializerMixin,
    serializers.ModelSerializer,
):
    """
    Serializer for syncing postal address information with the 4AX registry system.
    """

    class Meta:
        model = models.PostalAddress
        fields = ("line_1", "line_2", "city", "post_code")

        field_mappings = {
            "line_1": "postal_address",
            "city": "postal_address_city",
            "post_code": "postal_code",
        }

        extra_kwargs = {
            "city": {"required": False},
        }


class ContactSerializer4AX(
    FlatJSONSerializer,
    DeleteNoneSerializerMixin,
    MappedFieldsSerializerMixin,
    serializers.ModelSerializer,
):

    """
    Serializer for syncing contact details with the 4AX registry system.
    """
    first_name = serializers.SerializerMethodField()

    class Meta:
        model = models.Contact
        fields = ("first_name", "last_name", "cell_phone", "email_address")

        field_mappings = {
            "last_name": "surname",
            "cell_phone": "cell_phone_number",
            "email_address": "email",
        }

    def __init__(self, instance=None, data=empty, **kwargs):
        super().__init__(instance=instance, data=data, **kwargs)

        # We'll re-format the phone number in a custom validator - remove 'validate_international_phonenumber'.
        self.fields["cell_phone"].validators = [
            validator
            for validator in self.fields["cell_phone"].validators
            if validator is not validate_international_phonenumber
        ]

    def validate_cell_phone(self, value):
        return validate_phone_number(value)

    def get_first_name(self, obj):
        return '{} {}'.format(obj.first_name, obj.middle_name or '')


class JuristicPersonSerializer4AX(
    FlatJSONSerializer,
    DeleteNoneSerializerMixin,
    MappedFieldsSerializerMixin,
    CountryFieldMixin,
    serializers.ModelSerializer,
):

    """
    Serializer for syncing juristic persons with the 4AX registry system.
    """

    contact = ContactSerializer4AX()
    bank_account = BankAccountSerializer4AX()

    country_of_domicile = serializers.CharField(max_length=2, required=False)

    residential_address = ResidentialAddressSerializer4AX()
    postal_address = PostalAddressSerializer4AX(allow_null=True)

    class Meta:
        abstract = True
        fields = (
            "contact",
            "bank_account",
            "tax_number",
            "country_of_domicile",
            "residential_address",
            "postal_address",
            "fica_compliant",
        )

        field_mappings = {"fica_compliant": "fica_status"}


class IndividualSerializer4AX(JuristicPersonSerializer4AX, serializers.ModelSerializer):
    class Meta:
        model = models.Individual
        fields = (
            "tax_number",
            "contact",
            "bank_account",
            "country_of_domicile",
            "residential_address",
            "postal_address",
            "identifier",
            "identifier_type",
            "date_of_birth",
            "nationality",
            "fica_compliant",
        )

        field_mappings = {
            **JuristicPersonSerializer4AX.Meta.field_mappings,
            "identifier": "id_number",
            "identifier_type": "id_type",
        }

    def _to_internal_value_pre(self, data):
        ret = {**data}
        try:
            ret.pop("investor_type")
        except KeyError:
            # Already removed - continue
            pass

        try:
            ret["id_type"] = get_identifier_type_id(ret["id_type"])
        except KeyError:
            # Already converted - ignore
            pass

        try:
            ret["date_of_birth"] = datetime.date.fromtimestamp(
                ret["date_of_birth"] / 1_000
            )
        except (KeyError, TypeError):
            # Already a date - ignore
            pass

        ret = super()._to_internal_value_pre(ret)
        return ret

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        ret["investor_type"] = 0  # Individual
        ret["id_type"] = get_identifier_type_representation(
            instance.identifier_type.type
        )

        dob = datetime.datetime.combine(
            instance.date_of_birth, datetime.datetime.min.time(), tzinfo=timezone_infor.utc
        )  # Get date as UTC

        ret["date_of_birth"] = int(dob.timestamp()) * 1_000

        return ret


class CompanySerializer4AX(JuristicPersonSerializer4AX, serializers.ModelSerializer):
    """
    Serializer for syncing this juristic person type with the 4AX registry system
    """

    class Meta:
        model = models.Company
        fields = (
            "tax_number",
            "contact",
            "bank_account",
            "country_of_domicile",
            "residential_address",
            "postal_address",
            "fica_compliant",
            "name",
            "registration_number",
        )

        field_mappings = {
            **JuristicPersonSerializer4AX.Meta.field_mappings,
            "name": "corporation_name",
            "registration_number": "id_number",
        }

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        ret["investor_type"] = 1  # Corporation
        ret["id_type"] = 3  # Company number
        ret["corporation_type"] = 3  # Proprietary limited company
        # Registry still requires various fields to be present even though they are not relevant for companies
        ret["date_of_birth"] = int(utils.EPOCH.timestamp()) * 1_000
        ret["nationality"] = instance.residential_address.country.code
        ret["country_of_domicile"] = instance.residential_address.country.code

        return ret


class TrustSerializer4AX(JuristicPersonSerializer4AX, serializers.ModelSerializer):
    """
    Serializer for syncing this juristic person type with the 4AX registry system
    """

    class Meta:
        model = models.Trust
        fields = (
            "tax_number",
            "contact",
            "bank_account",
            "country_of_domicile",
            "residential_address",
            "postal_address",
            "fica_compliant",
            "name",
            "trust_number",
        )

        field_mappings = {
            **JuristicPersonSerializer4AX.Meta.field_mappings,
            "name": "corporation_name",
            "trust_number": "id_number",
        }

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        ret["investor_type"] = 1  # Corporation
        ret["id_type"] = 4  # Other (trust number)
        ret["corporation_type"] = 5  # Trust
        # Registry still requires various fields to be present even though they are not relevant for trusts
        ret["date_of_birth"] = int(utils.EPOCH.timestamp()) * 1_000
        ret["nationality"] = instance.residential_address.country.code
        ret["country_of_domicile"] = instance.residential_address.country.code

        return ret


class CashInstructionSerializer4AX(
    FlatJSONSerializer,
    MappedFieldsSerializerMixin,
    DeleteNoneSerializerMixin,
    serializers.ModelSerializer,
):
    TYPE_MAPPINGS = {
        0: models.CashInstruction.TYPE_CHOICES.deposit,
        1: models.CashInstruction.TYPE_CHOICES.withdraw,
    }

    STATUS_MAPPINGS = {
        0: models.CashInstruction.STATUS_CHOICES.processed,
        3: models.CashInstruction.STATUS_CHOICES.rejected,
    }

    REJECTION_REASONS = {
        0: "None",
        1: "No funds",
        2: "Not FICA compliant",
        3: "Invalid client ID",
        4: "Invalid account ID",
        5: "Invalid broker ID",
        6: "Invalid broker rep ID",
        7: "Type mismatch",
    }

    class Meta:
        model = models.CashInstruction
        fields = (
            "type",
            "account",
            "registry_id",
            "amount",
            "reference",
            "status",
        )

        field_mappings = {
            "account": "account_id",
            "registry_id": "id",
            "reference": "broker_reference_id",
        }

        extra_kwargs = {
            "registry_id": {"write_only": True},
            "type": {"write_only": True},
            "status": {"write_only": True},
        }

    def _to_internal_value_pre(self, data):
        ret = copy.deepcopy(data)  # Need to make a deep copy due to nested structure

        if len(ret["items"]) != 1:
            # Validation check: 4AX does not currently support multiple items per instruction.
            raise ValidationError(
                _(
                    "Having multiple items per cash instruction is not currently supported."
                ),
                code="too_many_instructions",
            )

        # Although the registry API endpoint supports multiple instructions per message, they have only
        # enabled support for sending / receiving a single instruction at a time. We elevate the instruction
        # details to the root node so that the serializer can parse it as a single message.
        ret.update(**ret["items"].pop(0))
        del ret["items"]

        try:
            ret["type"] = self.TYPE_MAPPINGS[ret["type"]]
        except KeyError:
            raise ValidationError(
                _("Could not determine the type mapping for this cash instruction."),
                code="invalid_instruction_type",
            )

        try:
            ret["status"] = self.STATUS_MAPPINGS[ret["status"]]
        except KeyError:
            raise ValidationError(
                _("Could not determine the status mapping for this cash instruction."),
                code="invalid_status_code",
            )

        # TODO: Add handling of rejection status and reason text
        return super()._to_internal_value_pre(ret)

    def validate(self, attrs):
        # See https://www.django-rest-framework.org/community/3.0-announcement/#differences-between-modelserializer-validation-and-modelform  # noqa: E501
        instance = self.Meta.model(**attrs)
        instance.clean()
        return attrs

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        # 4AX expects the amount to always be positive
        ret["amount"] = str(abs(Decimal(ret["amount"])))
        # Create embedded 'items'
        ret["reference_id"] = ret.pop("broker_reference_id")
        ret["items"] = [
            {
                "account": ret.pop("account_id"),
                "amount": ret["amount"],
                "broker_reference_id": ret["reference_id"],
            }
        ]

        return ret


class ClientSerializer4AX(
    BrokerValidationSerializerMixin,
    FlatJSONSerializer,
    MappedFieldsSerializerMixin,
    DeleteNoneSerializerMixin,
    ClientSerializerMixin,
    serializers.ModelSerializer,
):

    """
    Serializer for syncing client records with the 4AX registry system.
    """

    juristic_person_individual = IndividualSerializer4AX(
        allow_null=True, required=False
    )
    juristic_person_company = CompanySerializer4AX(allow_null=True, required=False)
    juristic_person_trust = TrustSerializer4AX(allow_null=True, required=False)

    class Meta:
        model = models.Client

        fields = (
            "client_id",
            "accounts",
            "client_group",
            "dwt_exemption_code",
            "dwt_percentage",
            JURISTIC_PERSON_INDIVIDUAL,
            JURISTIC_PERSON_COMPANY,
            JURISTIC_PERSON_TRUST,
        )

        field_mappings = {
            "client_id": "id",
            "broker": "firm_id",  # Used by BrokerValidationSerializerMixin
            "client_group": "client_group_code",
            "dwt_exemption_code": "dwt_exempt_code",
            "dwt_percentage": "dwt_override_percent",
        }

        extra_kwargs = {"accounts": {"read_only": True}}

    @property
    def flat_data(self):
        ret = super().data
        ret = self.flatten_json_data(ret)

        # WORKAROUND: Resolve address-related field collisions
        for field_name in list(ret.keys()):
            for address_prefix in ["residential_address-", "postal_address-"]:
                if field_name.startswith(address_prefix):
                    ret[field_name.replace(address_prefix, "")] = ret.pop(field_name)
                    break

        return ret

    def update(self, instance, validated_data):
        raise NotImplementedError(
            "Updating a Client record from the 4AX registry is not currently supported."
        )

    def create(self, validated_data):
        raise NotImplementedError(
            "Creating a Client record from the 4AX registry is not currently supported."
        )

    def _set_juristic_person_type(self, instance=None, data=empty):
        """
        Tries to figure out what type of client can best be used to represent this client in the new system.
        """
        if instance is not None:
            # Prefer using the instance if it is available
            return super()._set_juristic_person_type(instance=instance, data=data)

        if data is empty or data is None:
            raise ValidationError(
                _("Could not determine the type of client for this client record."),
                code="invalid_juristic_person_type",
            )

        # Fall back to using data
        unselected_types = JuristicPersonMixin.get_configured_person_types()
        investor_type = None

        for juristic_person_type in unselected_types:
            try:
                investor_type = data[juristic_person_type]["investor_type"]
                break
            except KeyError:
                # Ok, try looking up the next juristic_person_type.
                continue
        else:
            # Attempt to parse data in 'flattened' format
            try:
                investor_type = data["investor_type"]
            except KeyError:
                # Attempt to parse data in 'form' format
                for type_ in unselected_types:
                    if any(field.startswith(type_) for field in data.keys()):
                        unselected_types.remove(type_)
                        break
                    else:
                        raise ValidationError(
                            _(
                                "Could not determine the type of client for this client record."
                            ),
                            code="invalid_juristic_person_type",
                        )

        if investor_type is not None:
            if investor_type == 0:
                # Individual
                unselected_types.remove(JURISTIC_PERSON_INDIVIDUAL)
            elif investor_type == 1:
                # Corporation
                if data[juristic_person_type]["corporation_type"] == 5:
                    # Trust
                    unselected_types.remove(JURISTIC_PERSON_TRUST)
                else:
                    # Treat all other 'companies' the same
                    # TODO: Add support for different company types?
                    unselected_types.remove(JURISTIC_PERSON_COMPANY)
            else:
                raise ValidationError(
                    _("Unknown investor type. Expected either '0' or '1'."),
                    code="invalid_investor_type",
                )

        self._prune_juristic_person_type_fields(unselected_types)

        if all(
            juristic_person_type in self.fields
            for juristic_person_type in JuristicPersonMixin.get_configured_person_types()
        ):
            raise ValidationError(
                _("Could not determine the type of client for this client record."),
                code="invalid_juristic_person_type",
            )

    def _to_internal_value_pre(self, data):
        ret = {**data}

        try:
            # WORKAROUND: Resolve collision on 'residential_address' field
            if isinstance(ret["residential_address"], str):
                ret["residential_address-line_1"] = ret.pop("residential_address")
        except KeyError:
            # Already converted - pass
            pass

        try:
            # WORKAROUND: Resolve collision on 'postal_address' field
            if isinstance(ret["postal_address"], str):
                ret["postal_address-line_1"] = ret.pop("postal_address")
        except KeyError:
            # Already converted - pass
            pass

        try:
            ret["client_group_code"] = get_client_group_id(ret["client_group_code"])
        except KeyError:
            # Client group already converted - ignore
            pass

        self._set_juristic_person_type(self.instance, ret)
        ret = super()._to_internal_value_pre(ret)

        return ret

    def validate(self, attrs):
        attrs = super().validate(attrs)

        try:
            if (
                self.instance
                and self.instance.account_id != self.initial_data["account_id"]
            ):
                # Don't allow changing the linked Account via serialization
                raise ValidationError(
                    detail={
                        "account_id": f"Account registry ID '{self.initial_data['account_id']}' "
                        f"in message does not match ID '{self.instance.account_id}' that is currently linked "
                        f"to this Client."
                    },
                    code="account_id_mismatch",
                )
        except KeyError:
            # 'account_id' not provided - ignore
            pass

        return attrs

    def _form_data_to_internal_value_pre(self, form_data):
        # Remove blank / empty date fields
        for date_field in [
            "client-end",
            f"{JURISTIC_PERSON_INDIVIDUAL}-date_of_birth",
            f"{JURISTIC_PERSON_INDIVIDUAL}-date_of_death",
            f"{JURISTIC_PERSON_INDIVIDUAL}-date_of_insolvency",
        ]:
            if form_data.get(date_field, None) == "":
                form_data[date_field] = empty

        form_data["bank_name"] = {"name": form_data["bank_account-bank_name"]}
        form_data["bank_account-bank_name"] = form_data["bank_name"]

        try:
            form_data[f"{JURISTIC_PERSON_COMPANY}-tax_year_end_0"] = form_data[
                f"{JURISTIC_PERSON_COMPANY}-tax_year_end"
            ].day
            form_data[f"{JURISTIC_PERSON_COMPANY}-tax_year_end_1"] = form_data[
                f"{JURISTIC_PERSON_COMPANY}-tax_year_end"
            ].month

            del form_data[f"{JURISTIC_PERSON_COMPANY}-tax_year_end"]
        except KeyError:
            # No tax year end
            pass

        try:
            form_data[f"{JURISTIC_PERSON_TRUST}-tax_year_end_0"] = form_data[
                f"{JURISTIC_PERSON_TRUST}-tax_year_end"
            ].day
            form_data[f"{JURISTIC_PERSON_TRUST}-tax_year_end_1"] = form_data[
                f"{JURISTIC_PERSON_TRUST}-tax_year_end"
            ].month

            del form_data[f"{JURISTIC_PERSON_TRUST}-tax_year_end"]
        except KeyError:
            # No tax year end
            pass

        return form_data

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        ret["client_group_code"] = get_client_group_representation(
            instance.client_group.name
        )

        try:
            # Only cater for a single account
            ret["account_id"] = ret["accounts"][0]
        except IndexError:
            # No account available
            ret["account_id"] = None

        del ret["accounts"]

        return ret

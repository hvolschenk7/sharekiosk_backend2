import base64
import datetime
import time

import phonenumbers
import pytz
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.validators import EMPTY_VALUES
from django.utils import timezone
from django.utils.translation import ugettext_lazy as _
from django_countries.serializers import CountryFieldMixin
from phonenumber_field.validators import validate_international_phonenumber
from phonenumbers import NumberParseException
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.fields import empty

from sharekiosk_backend.clients.forms import (
    IndividualClientForm,
    TrustClientForm,
    CompanyClientForm,
)
from sharekiosk_backend.clients.views import (
    _remove_alternate_contact_form_if_empty,
    _delete_alternate_contact_instance_if_empty,
)
from sharekiosk_backend.core.forms import NestedModelForm
from sharekiosk_backend.core.utils import rec_merge
from sharekiosk_backend.core.validators import isdigit
from sharekiosk_backend.market.models import FIXOrderMixin
from ...clients import models
from ...clients.models import (
    JuristicPersonMixin,
    IdentifierType,
    ClientGroup,
    Client,
    Individual,
    Company,
    Trust,
    JURISTIC_PERSON_INDIVIDUAL,
    JURISTIC_PERSON_TRUST,
    JURISTIC_PERSON_COMPANY,
    Bank,
    Document,
    DocumentType,
)
from ...core.api.serializers import (
    FlatJSONSerializer,
    MappedFieldsSerializerMixin,
    UniqueFieldsMixin,
    NoneToBlankSerializerMixin,
    DataProcessingSerializerMixin,
)
from ...users.api.serializers import UserSerializerV1, UserSerializerV2

DEFAULT_NONE = _("(none provided)")
CHANNEL_MAPPINGS = {"OFFICE": "E", "WEB": "W"}


def validate_phone_number(value):
    """
    Convert national phone numbers to international phone numbers, and run through standard Django
    international phone number field validation routines.

    :param value: Phone number
    :return: The phone number in international format, with country dialing codes added etc.
    """
    if value is None or len(value) == 0:
        return value

    try:
        number = phonenumbers.parse(value, region="ZA")
        international_number = phonenumbers.format_number(
            number, phonenumbers.PhoneNumberFormat.INTERNATIONAL
        )
        validate_international_phonenumber(
            international_number
        )  # Run number through standard field validation

        return international_number

    except NumberParseException as e:
        raise ValidationError(
            f"Invalid phone number: {e._msg}", code="invalid_phone_number"
        )


def _get_identifier_type_mappings():
    """
    Mappings for identifier types that have been configured in the database.
    """
    identifier_type_mappings = {
        "I": "Identity document",
        "R": "Driver's license",
        "P": "International passport",
    }

    total_types = IdentifierType.objects.count()

    if total_types > len(identifier_type_mappings):
        # Unknown types exist for which we do not have mappings. Fail early.
        raise ValidationError(
            _(
                "Unknown identifier types were found for which no mappings are configured"
            ),
            code="invalid_identifier",
        )

    mappings_found = {}

    for key, value in identifier_type_mappings.items():
        try:
            id_, type_ = IdentifierType.objects.values_list("id", "type").get(
                type=value
            )
            mappings_found[key] = (id_, type_)

        except IdentifierType.DoesNotExist:
            # Missing ID type - ignore
            pass

    if total_types != len(mappings_found):
        # Unknown types exist for which we do not have mappings. Fail early.
        raise ValidationError(
            _(
                "Unknown identifier types were found for which no mappings are configured"
            ),
            code="invalid_identifier",
        )

    return mappings_found


def get_identifier_type_id(id_type):
    """
    Finds the instance database ID for the identifier type provided.

    :param id_type: The identifier's database id, single-character legacy representation, or text description.
    :return: The database ID of the matching identifier type.
    :raises: ValidationError if the id could not be retrieved.
    """
    try:
        # Try object
        return id_type.id
    except AttributeError:
        # Not an identifier type instance, continue.
        pass

    try:
        # Try ID
        if IdentifierType.objects.filter(id=int(id_type)).exists():
            return int(id_type)
    except ValueError:
        # id_type is not an int that can be used to lookup an IdentifierType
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
    Given an IdentifierType type, map it back to the relevant legacy Zanibal indentifierType character.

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


def _get_client_group_mappings():
    """
    At this stage, the client group code is just the first character of the group name. Should only be used for
    v1 of the legacy serializers - prefer to use 'name' or database id for newer serializers.

    :return:
    """
    client_group_mappings = {}

    for group in ClientGroup.objects.all():
        if group.name[0] in client_group_mappings:
            # TODO: Handle collisions that could occur if multiple client group names start with the same letter.
            raise ValidationError(
                _("Duplicate client group."), code="invalid_client_group"
            )

        client_group_mappings[group.name[0]] = (group.id, group.name)

    return client_group_mappings


def get_client_group_id(group):
    """
    Returns the relevant ClientGroup instance's databased id.

    :param group: The ClientGroup identifier, either its  single character code, or full text. Providing the
    database ID as input is a no-op.
    :return: The database id of the ClientGroup.
    """
    try:
        # Try object
        return group.id
    except AttributeError:
        # Not a group instance, continue.
        pass

    try:
        # Try ID
        if ClientGroup.objects.filter(id=int(group)).exists():
            return int(group)
    except ValueError:
        # group is not an int that can be used to lookup a ClientGroup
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


def get_channel_internal(channel):
    """
    Retrieves the single character code for the given channel.

    :param channel: The channel name.
    :return: The single character representation for this channel.
    """
    try:
        return Client.CHANNEL_CHOICES[CHANNEL_MAPPINGS[channel]][0]
    except KeyError:
        for key, value in CHANNEL_MAPPINGS.items():
            if channel == value:
                return Client.CHANNEL_CHOICES[CHANNEL_MAPPINGS[key]][0]

        raise ValidationError(_("Unknown channel"), code="invalid_channel")


def get_channel_representation(channel_value):

    for key, value in CHANNEL_MAPPINGS.items():
        if value.lower() == channel_value.lower():
            return key

    # Not found, use as-is
    return channel_value


def get_bank_id(bank):
    """
    Returns the relevant Bank instance's database id.

    :param bank: The Bank name full text. Providing the database ID as input is a no-op.
    :return: The database id of the ClientGroup.
    """
    try:
        # Try object
        return bank.id
    except AttributeError:
        # Not a bank instance, continue.
        pass

    try:
        # Try ID
        if Bank.objects.filter(id=int(bank)).exists():
            return int(bank)
    except TypeError:
        # bank is not an int that can be used to lookup a Bank
        pass

    # Look up bank by name
    return Bank.objects.values_list("id", flat=True).get(name=bank["name"])


class BankSerializerV1(
    FlatJSONSerializer,
    NoneToBlankSerializerMixin,
    MappedFieldsSerializerMixin,
    UniqueFieldsMixin,
    serializers.ModelSerializer,
):
    class Meta:
        model = models.Bank
        fields = ("name",)

        field_mappings = {"name": "setttlementBankName"}


class BankSerializerV2(
    FlatJSONSerializer, UniqueFieldsMixin, serializers.ModelSerializer
):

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


class BankAccountSerializerV1(
    FlatJSONSerializer,
    NoneToBlankSerializerMixin,
    MappedFieldsSerializerMixin,
    serializers.ModelSerializer,
):

    bank_name = BankSerializerV1()

    class Meta:
        model = models.BankAccount
        fields = (
            "bank_name",
            "account_holder",
            "account_number",
            "branch_code",
            "branch",
        )

        field_mappings = {
            "account_holder": "setttlementBankAccountName",
            "account_number": "setttlementBankAccountNumber",
            "branch_code": "setttlementBankAccountSCode",
            "branch": "setttlementBankBranch",
        }


class BankAccountSerializerV2(
    FlatJSONSerializer, CountryFieldMixin, serializers.ModelSerializer
):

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


class CashInstructionSerializerV1(
    DataProcessingSerializerMixin, serializers.ModelSerializer
):

    account_id = serializers.CharField(
        max_length=10, validators=[isdigit], read_only=True
    )
    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.CashInstruction
        fields = (
            "client",
            "account_id",
            "instruction_type",
            "amount",
            "status",
            "status_message",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )

        extra_kwargs = {"status_message": {"required": False}}

    def _to_internal_value_pre(self, data):
        ret = super()._to_internal_value_pre(data)

        ret["client"] = Client.objects.values_list("id", flat=True).get(
            account_id=ret["account_id"]
        )
        return ret

    def validate(self, attrs):
        # noqa See https://www.django-rest-framework.org/community/3.0-announcement/#differences-between-modelserializer-validation-and-modelform
        instance = self.Meta.model(**attrs)
        instance.clean()
        return attrs

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        ret["account_id"] = instance.client.account_id
        del ret["client"]
        ret["client_name"] = instance.client.get_full_name()
        ret["instruction_type"] = instance.get_instruction_type_display()
        ret["amount"] = f"{format(float(ret['amount']), '.2f')}"
        ret["status"] = instance.get_status_display()

        return ret


class ResidentialAddressSerializerV1(
    FlatJSONSerializer,
    NoneToBlankSerializerMixin,
    MappedFieldsSerializerMixin,
    serializers.ModelSerializer,
):
    """
    Serializer for residential addresses
    """

    class Meta:
        model = models.ResidentialAddress
        fields = ("line_1", "line_2", "city", "province", "post_code", "country")

        field_mappings = {
            "line_1": "primaryAddress1",
            "line_2": "primaryAddress2",
            "city": "primaryCity",
            "province": "primaryState",
            "post_code": "primaryPostCode",
            "country": "primaryCountry",
        }


class ResidentialAddressSerializerV2(FlatJSONSerializer, serializers.ModelSerializer):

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


class PostalAddressSerializerV1(
    FlatJSONSerializer,
    NoneToBlankSerializerMixin,
    MappedFieldsSerializerMixin,
    serializers.ModelSerializer,
):
    """
    Serializer for postal addresses. Inherits validations from AddressSerializerMixinV1.
    """

    class Meta:
        model = models.PostalAddress
        fields = ("line_1", "line_2", "city", "province", "post_code", "country")

        field_mappings = {
            "line_1": "secondaryAddress1",
            "line_2": "secondaryAddress2",
            "city": "secondaryCity",
            "province": "secondaryState",
            "post_code": "secondaryPostCode",
            "country": "secondaryCountry",
        }


class PostalAddressSerializerV2(FlatJSONSerializer, serializers.ModelSerializer):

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


class AlternateContactSerializerV1(
    FlatJSONSerializer,
    NoneToBlankSerializerMixin,
    MappedFieldsSerializerMixin,
    serializers.ModelSerializer,
):
    class Meta:
        model = models.AlternateContact
        fields = ("name", "email", "address", "phone", "relationship")

        field_mappings = {
            "name": "alternateContactName",
            "email": "alternateContactEmailAddress",
            "address": "alternateContactAddress",
            "phone": "alternateContactPhone",
            "relationship": "alternateContactRelationship",
        }

        # We allow blank values in the serializer as this will enable use to signal
        # that an existing alternate contact, that is linked to a main contact, needs
        # to be deleted.
        extra_kwargs = {"name": {"allow_blank": True}}

    def __init__(self, instance=None, data=empty, **kwargs):
        super().__init__(instance=instance, data=data, **kwargs)

        # We'll re-format the phone number in a custom validator - remove 'validate_international_phonenumber'.
        self.fields["phone"].validators = [
            validator
            for validator in self.fields["phone"].validators
            if validator is not validate_international_phonenumber
        ]

    def validate_phone(self, value):
        return validate_phone_number(value)


class AlternateContactSerializerV2(FlatJSONSerializer, serializers.ModelSerializer):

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

        # We allow blank values in the serializer as this will enable use to signal
        # that an existing alternate contact, that is linked to a main contact, needs
        # to be deleted.
        extra_kwargs = {"name": {"allow_blank": True}}

    def __init__(self, instance=None, data=empty, **kwargs):
        super().__init__(instance=instance, data=data, **kwargs)

        # We'll re-format the phone number in a custom validator - remove 'validate_international_phonenumber'.
        self.fields["phone"].validators = [
            validator
            for validator in self.fields["phone"].validators
            if validator is not validate_international_phonenumber
        ]

    def validate_phone(self, value):
        return validate_phone_number(value)


class ContactSerializerV1(
    FlatJSONSerializer,
    NoneToBlankSerializerMixin,
    MappedFieldsSerializerMixin,
    serializers.ModelSerializer,
):

    EMAIL_PLACEHOLDERS = [
        "general@atrade.co.za",
        "portal@atrade.co.za",
        # "law@nwk.co.za",  # See https://github.com/pallidus-fintech/sharekiosk_backend/issues/48
    ]

    alternate_contact = AlternateContactSerializerV1(required=False, allow_null=True)

    class Meta:
        model = models.Contact
        fields = (
            "first_name",
            "middle_name",
            "last_name",
            "cell_phone",
            "home_phone",
            "work_phone",
            "email_address",
            "alternate_contact",
        )

        field_mappings = {
            "first_name": "firstName",
            "middle_name": "middleName",
            "last_name": "lastName",
            "cell_phone": "cellPhone",
            "home_phone": "homePhone",
            "work_phone": "officePhone",
            "email_address": "emailAddress1",
        }

    def __init__(self, instance=None, data=empty, **kwargs):
        super().__init__(instance=instance, data=data, **kwargs)

        # We'll re-format the phone number in a custom validator - remove 'validate_international_phonenumber'.
        for phone_field in ["cell_phone", "home_phone", "work_phone"]:
            self.fields[phone_field].validators = [
                validator
                for validator in self.fields[phone_field].validators
                if validator is not validate_international_phonenumber
            ]

    def _to_internal_value_pre(self, data):
        ret = super()._to_internal_value_pre(data)

        try:
            if all(
                value in EMPTY_VALUES for value in ret["alternate_contact"].values()
            ):
                # No alternate contact info provided - set to none to prevent further processing
                ret["alternate_contact"] = None
        except KeyError:
            # No alternate contact specified - no special processing
            pass
        except AttributeError as e:
            # OK if alternate contact is None, re-raise otherwise
            if ret["alternate_contact"] is not None:
                raise e

        return ret

    def _to_representation_post(self, data):

        ret = super()._to_representation_post(data)

        try:
            # Don't serialize the nested alternate contact serializer if empty - prevents field
            # collisions when data structure is flattened.
            if ret["alternate_contact"] is None:
                del ret["alternate_contact"]
        except KeyError:
            # No alternate contact specified - no special processing
            pass

        return ret

    def validate_cell_phone(self, value):
        return validate_phone_number(value)

    def validate_home_phone(self, value):
        return validate_phone_number(value)

    def validate_work_phone(self, value):
        return validate_phone_number(value)


class ContactSerializerV2(FlatJSONSerializer, serializers.ModelSerializer):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    alternate_contact = AlternateContactSerializerV2(required=False, allow_null=True)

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


class JuristicPersonSerializerV1(
    FlatJSONSerializer,
    NoneToBlankSerializerMixin,
    MappedFieldsSerializerMixin,
    CountryFieldMixin,
    serializers.ModelSerializer,
):

    contact = ContactSerializerV1()

    country_of_domicile = serializers.CharField(max_length=2, required=False)

    bank_account = BankAccountSerializerV1()
    residential_address = ResidentialAddressSerializerV1()
    postal_address = PostalAddressSerializerV1(allow_null=True)

    class Meta:
        abstract = True
        fields = (
            "contact",
            "tax_number",
            "vat_number",
            "country_of_domicile",
            "resident_status",
            "fica_compliant",
            "bank_account",
            "residential_address",
            "postal_address",
        )

        field_mappings = {
            "tax_number": "taxIdNumber",
            "vat_number": "vatIdNumber",
            "country_of_domicile": "countryOfDomicile",
            "resident_status": "residentStatus",
            "fica_compliant": "ficaCompliant",
        }

    def _to_representation_post(self, data):
        """
        FICA status is saved as using yes/no fields on the legacy Zanibal system, instead of True/False.
        """
        ret = super()._to_representation_post(data)

        if ret["ficaCompliant"] is True:
            ret["ficaCompliant"] = "Y"
        else:
            ret["ficaCompliant"] = "N"

        ret["countryOfDomicile"] = ret["residential_address"]["primaryCountry"]

        return ret


class JuristicPersonSerializerV2(
    FlatJSONSerializer, CountryFieldMixin, serializers.ModelSerializer
):

    contact = ContactSerializerV2()

    bank_account = BankAccountSerializerV2()
    residential_address = ResidentialAddressSerializerV2()
    postal_address = PostalAddressSerializerV2(allow_null=True)

    class Meta:
        abstract = True
        fields = (
            "contact",
            "tax_number",
            "vat_number",
            "resident_status",
            "fica_compliant",
            "bank_account",
            "residential_address",
            "postal_address",
        )


class IndividualSerializerV1(JuristicPersonSerializerV1, serializers.ModelSerializer):
    class Meta:
        model = models.Individual
        fields = (
            "contact",
            "tax_number",
            "vat_number",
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
            "vat_number": "vatIdNumber",
            "country_of_domicile": "countryOfDomicile",
            "resident_status": "residentStatus",
            "fica_compliant": "ficaCompliant",
            "identifier_type": "identifierType",
            "date_of_birth": "birthDate",
        }

    def _to_internal_value_pre(self, data):
        ret = super()._to_internal_value_pre(data)

        try:
            ret["identifier_type"] = get_identifier_type_id(ret["identifier_type"])
        except KeyError:
            # Identifier type not set, ignore.
            pass

        try:
            ret["date_of_birth"] = datetime.datetime.fromtimestamp(
                ret["date_of_birth"]
            ).date()
        except KeyError:
            # Date of birth not set, ignore.
            pass
        except TypeError as e:
            if isinstance(ret["date_of_birth"], datetime.date):
                # Already a date
                pass
            else:
                raise e

        return ret

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        ret["identifierType"] = get_identifier_type_representation(
            instance.identifier_type.type
        )

        dt = datetime.datetime.combine(
            instance.date_of_birth, datetime.datetime.min.time(), pytz.timezone("UTC")
        )  # Get date as UTC
        ret["birthDate"] = int(time.mktime(dt.timetuple()))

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
            "vat_number",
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


class MarketOrderListInputSerializerV1(serializers.Serializer):

    status = serializers.CharField(required=False, allow_null=True, default=None)
    start = serializers.DateTimeField(required=False, allow_null=True, default=None)
    end = serializers.DateTimeField(required=False, allow_null=True, default=None)

    def validate_start(self, value):
        try:
            # Convert datetime to earliest time for the given date
            return datetime.datetime.combine(value, datetime.time.min)
        except TypeError as e:
            if value is None:
                # Not a valid date, use as-is
                return value

            raise e

    def validate_end(self, value):
        try:
            # Convert datetime to latest time for the given date
            return datetime.datetime.combine(value, datetime.time.max)
        except TypeError as e:
            if value is None:
                # Not a valid date, use as-is
                return value

            raise e


class MarketOrderListSerializerV1(serializers.ModelSerializer):
    # Lightweight serializer for displaying long lists of orders.
    class Meta:
        model = models.MarketOrder
        fields = (
            "id",
            "security",
            "side",
            "quantity",
            "quantity_filled",
            "quantity_remaining",
            "price",
            "status",
            "start_date",
        )

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        ret["symbol"] = instance.security.symbol
        ret["side_display"] = instance.get_side_display()
        ret["status_display"] = instance.get_status_display()

        return ret


class MarketOrderSerializerV1(
    DataProcessingSerializerMixin, MarketOrderListSerializerV1
):

    account_id = serializers.CharField(
        max_length=10, validators=[isdigit], read_only=True
    )

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta(MarketOrderListSerializerV1.Meta):
        fields = MarketOrderListSerializerV1.Meta.fields + (
            "client",
            "account_id",
            "time_in_force",
            "expire_date",
            "transact_time",
            "status_text",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )

    def validate(self, attrs):
        # noqa See https://www.django-rest-framework.org/community/3.0-announcement/#differences-between-modelserializer-validation-and-modelform
        instance = self.Meta.model(**attrs)
        instance.clean()
        return attrs

    def _to_internal_value_pre(self, data):
        ret = super()._to_internal_value_pre(data)

        # Set order term if not specified
        term = ret.get("term", None)
        if term is not None:
            ret["time_in_force"] = FIXOrderMixin.TIME_IN_FORCE_CHOICES.till_date
            ret["expire_date"] = (
                timezone.now() + datetime.timedelta(days=int(ret["term"]))
            ).date()

        ret["client"] = Client.objects.values_list("id", flat=True).get(
            account_id=ret["account_id"]
        )
        return ret

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        ret["account_id"] = instance.client.account_id
        del ret["client"]

        try:
            start_date = instance.start_date.date()
        except AttributeError:
            # Start date not assigned by exchange yet, default to creation date in the interim.
            start_date = instance.created.date()

        if instance.time_in_force == FIXOrderMixin.TIME_IN_FORCE_CHOICES.day:
            ret["order_term"] = "One day"
        elif instance.time_in_force == FIXOrderMixin.TIME_IN_FORCE_CHOICES.till_date:
            ret["order_term"] = f"{(instance.expire_date - start_date).days} days"

        ret["security_desc"] = instance.security.security_desc
        ret["trade_value_estimate"] = instance.trade_value_estimate

        return ret


class CompanySerializerV1(JuristicPersonSerializerV1, serializers.ModelSerializer):
    class Meta:
        model = models.Company

        fields = (
            "registration_number",
            "contact",
            "vat_number",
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
            "registration_number": "identifier",
            "tax_number": "taxIdNumber",
            "vat_number": "vatIdNumber",
            "country_of_domicile": "countryOfDomicile",
            "resident_status": "residentStatus",
            "fica_compliant": "ficaCompliant",
            "name": "label",
        }

    def _to_representation_post(self, data):
        ret = super()._to_representation_post(data)

        ret["identifierType"] = "I"
        ret["nationality"] = ret["countryOfDomicile"]

        return ret


class CompanySerializerV2(JuristicPersonSerializerV2, serializers.ModelSerializer):
    class Meta:
        model = models.Company
        fields = (
            "start",
            "end",
            "contact",
            "tax_number",
            "vat_number",
            "resident_status",
            "fica_compliant",
            "bank_account",
            "residential_address",
            "postal_address",
            "identifier",
            "registration_number",
            "name",
            "tax_year_end",
        )


class TrustSerializerV1(JuristicPersonSerializerV1, serializers.ModelSerializer):
    class Meta:
        model = models.Trust

        fields = (
            "contact",
            "tax_number",
            "vat_number",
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
            "vat_number": "vatIdNumber",
            "vat_number": "vatIdNumber",
            "country_of_domicile": "countryOfDomicile",
            "resident_status": "residentStatus",
            "fica_compliant": "ficaCompliant",
            "trust_number": "identifier",
            "name": "label",
        }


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
            "vat_number",
            "resident_status",
            "fica_compliant",
            "bank_account",
            "residential_address",
            "postal_address",
            "identifier",
            "trust_number",
            "name",
            "tax_year_end",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )


class ClientSerializerMixin:
    def __init__(self, instance=None, data=empty, **kwargs):

        if instance is not None or data != empty:
            self._set_client_type(instance, data)
        super().__init__(instance=instance, data=data, **kwargs)

    def _filter_client_type_fields(self, unselected_types):
        """
        Removes the relevant client type fields from the serializer. This ensures that only fields
        for one specific client type will be serialized.

        :param unselected_types: The client types that should not be serialized.
        """
        if unselected_types != JuristicPersonMixin.get_configured_person_types():
            # Type was set, commit changes
            try:
                all(map(self.fields.pop, unselected_types))
            except KeyError:
                # Fields have already been updated - ignore
                pass

    def _set_client_type(self, instance=None, data=empty):
        """
        Tries to figure out what type of client model can best be used to represent this client in the new system.
        """

        unselected_types = JuristicPersonMixin.get_configured_person_types()

        if instance is not None:
            # Update type based on instance
            unselected_types.remove(instance.juristic_person_field_name)

        self._filter_client_type_fields(unselected_types)

        if all(
            client_type in self.fields
            for client_type in JuristicPersonMixin.get_configured_person_types()
        ):
            raise ValidationError(
                _("Could not determine the type of client for this client record."),
                code="invalid_client_type",
            )

    def _get_client_form_for_client_type(self):
        """
        Retrieves the relevant form that should be used to validate client data based on the type of client.

        :return: The client form for this client type.
        """
        if all(
            client_type in self.fields.keys()
            for client_type in JuristicPersonMixin.get_configured_person_types()
        ):
            # Client type fields have not been filtered yet, do so now.
            self._set_client_type(instance=self.instance, data=self.data)

        forms = set()

        if JURISTIC_PERSON_INDIVIDUAL in self.fields:
            forms.add(IndividualClientForm)

        if JURISTIC_PERSON_COMPANY in self.fields:
            forms.add(CompanyClientForm)

        if JURISTIC_PERSON_TRUST in self.fields:
            forms.add(TrustClientForm)

        if len(forms) != 1:
            raise ValidationError(
                _(
                    "Could not determine which form to use for serializing client record."
                ),
                code="invalid_client_type",
            )

        return forms.pop()

    def _form_data_to_representation_pre(self, form_data):
        """
        Do any last-minute conversion that might be necessary to get the serialized JSON data ready to be
        filled in on the form.

        :param form_data: validated JSON data for this client.
        :return: converted data, ready to be used to populate the form.
        """
        for k, v in {**form_data}.items():
            # Remove read-only values
            if (
                k.endswith("created_by")
                or k.endswith("modified_by")
                or k.endswith("created")
                or k.endswith("modified")
                or (k.endswith("-start") and k != "client-start")
                or (k.endswith("-end") and k != "client-end")
            ):
                del form_data[k]
                continue

            # Convert None values to empty strings to simulate submission via HTML form.
            if v is None:
                form_data[k] = ""

        # Remove read-only values
        try:
            del form_data["user-last_login"]
        except KeyError:
            # Not set - ignore
            pass

        try:
            form_data["client-start"] = str(form_data["client-start"])
        except KeyError:
            # Start date not defined - ignore.
            pass

        try:
            form_data["client-end"] = str(form_data["client-end"])
        except KeyError:
            # End date not defined - use blank.
            form_data["client-end"] = ""

        form_data["client-client_group"] = form_data[
            "client-client_group"
        ].id  # Use client ID for dropdown

        # Move bank name into the 'bank_account' section
        form_data["bank_account-bank_name"] = str(
            Bank.objects.values_list("id", flat=True).get(
                name=(form_data["bank_name-name"])
            )
        )
        del form_data["bank_name-name"]

        try:
            form_data[f"{JURISTIC_PERSON_INDIVIDUAL}-identifier_type"] = form_data[
                f"{JURISTIC_PERSON_INDIVIDUAL}-identifier_type"
            ].id  # Use object ID for identifier type.
        except KeyError:
            # Type not set - ignore
            pass

        try:
            form_data[f"{JURISTIC_PERSON_INDIVIDUAL}-date_of_birth"] = form_data[
                f"{JURISTIC_PERSON_INDIVIDUAL}-date_of_birth"
            ].strftime(
                "%Y-%m-%d"
            )  # Convert date to text string representation
        except KeyError:
            # Birth date not available - ignore
            pass

        try:
            # Set dropdown values for tax year end (date + month)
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
            # Set dropdown values for tax year end (date + month)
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

        try:
            if form_data["client-dwt_exemption_code"] == "0":
                form_data[
                    "client-dwt_exemption_code"
                ] = ""  # Enter blank exemption code for individual clients.
        except KeyError:
            # No DWT exemption code - ignore
            pass

        return form_data

    def _submit_form(self, validated_data, instance=None):
        """
        Prefer using the custom form for saving nested model instances, as opposed to something like
        drf-writable-nested (see: https://github.com/beda-software/drf-writable-nested). This ensures
        that the validation performed by the backend system (via forms) and API clients (via serializers)
        will always remain in sync.
        """
        # Simulate HTML form submissions, which always consists of flat key / value pairs and not nested JSON.
        form_data = self.flatten_json_data(
            validated_data, root_prefix=self.get_form_prefix()
        )  # HTML form data cannot be nested.

        form_data = self._form_data_to_representation_pre(form_data)

        # Bind the client data to the Client form.
        form_class = self._get_client_form_for_client_type()

        form = form_class(data=form_data, instance=instance)
        forms = form.get_nested_forms(data=form_data, instance=instance)

        # Check if any alternate contact details are provided.
        # By removing the form, we ensure that any existing alternate contacts for this juristic
        # person will be deleted when we save.
        forms = _remove_alternate_contact_form_if_empty(forms)

        errors = {}
        for form in forms.values():
            # Run through all of the form validations
            if not form.is_valid():
                errors[form.Meta.model.__name__] = {form.prefix: form.errors}

        if errors:
            raise serializers.ValidationError(errors)

        instance = NestedModelForm.save_forms(forms)
        _delete_alternate_contact_instance_if_empty(forms)

        return instance

    def create(self, validated_data):
        return self._submit_form(validated_data)

    def update(self, instance, validated_data):
        # Doing update - pull the current instance field values into form as well. This simulates
        # HTML form submission behaviour, where the entire form will always be filled in.
        validated_data = rec_merge(self.to_internal_value(self.data), validated_data)
        return self._submit_form(validated_data, instance=instance)

    def _to_internal_value_pre(self, data):

        ret = super()._to_internal_value_pre(data)

        self._set_client_type(self.instance, data)

        return ret


class ClientSerializerV1(
    FlatJSONSerializer,
    NoneToBlankSerializerMixin,
    MappedFieldsSerializerMixin,
    ClientSerializerMixin,
    serializers.ModelSerializer,
):

    user = UserSerializerV1(allow_null=True)

    juristic_person_individual = IndividualSerializerV1(allow_null=True, required=False)
    juristic_person_company = CompanySerializerV1(allow_null=True, required=False)
    juristic_person_trust = TrustSerializerV1(allow_null=True, required=False)

    class Meta:
        model = models.Client

        fields = (
            "uuid",
            "start",
            "end",
            "channel",
            "user",
            "account_id",
            "client_id",
            "client_group",
            "dwt_exemption_code",
            "dwt_percentage",
            JURISTIC_PERSON_INDIVIDUAL,
            JURISTIC_PERSON_COMPANY,
            JURISTIC_PERSON_TRUST,
            "terms_accepted",
        )

        field_mappings = {
            "start": "accountOpened",
            "end": "active",
            "client_group": "customerGroupName",
            "dwt_exemption_code": "dWTExemptCd",
            "dwt_percentage": "dWTOverridePerc",
            "terms_accepted": "termsAndCondAccepted",
        }

    @property
    def flat_data(self):
        ret = super().data

        # Remove values that are duplicated in user model.
        try:
            del ret["user"]["active"]
        except KeyError:
            pass

        try:
            del ret["user"]["emailAddress1"]
        except KeyError:
            pass

        try:
            del ret["juristic_person_company"][
                "label"
            ]  # Will clash with label generated by client serializer
        except KeyError:
            pass

        try:
            del ret["juristic_person_trust"][
                "label"
            ]  # Will clash with label generated by client serializer
        except KeyError:
            pass

        return self.flatten_json_data(ret)

    def _form_data_to_internal_value_pre(self, form_data):

        try:
            form_data["client-start"] = datetime.datetime.strptime(
                form_data["client-start"], "%Y-%m-%d"
            ).date()
        except KeyError:
            # Start date not defined - ignore.
            pass
        except TypeError as e:
            if isinstance(form_data["client-start"], datetime.date):
                # Already a date - ignore
                pass
            else:
                raise e

        try:
            if form_data["client-end"] != "":
                form_data["client-end"] = datetime.datetime.strptime(
                    form_data["client-end"], "%Y-%m-%d"
                ).date()
        except KeyError:
            # End date not defined - use blank.
            form_data["client-end"] = ""
        except TypeError as e:
            if isinstance(form_data["client-end"], datetime.date):
                # Already a date - ignore
                pass
            else:
                raise e

        form_data["client-client_group"] = get_client_group_representation(
            form_data["client-client_group"]
        )

        form_data["bank_name"] = {"name": form_data["bank_account-bank_name"]}

        form_data["bank_account-bank_name"] = form_data["bank_name"]

        try:
            form_data[
                f"{JURISTIC_PERSON_INDIVIDUAL}-identifier_type"
            ] = get_identifier_type_representation(
                form_data[f"{JURISTIC_PERSON_INDIVIDUAL}-identifier_type"]
            )
        except KeyError:
            # Type not set - ignore
            pass

        try:
            form_data[
                f"{JURISTIC_PERSON_INDIVIDUAL}-date_of_birth"
            ] = datetime.datetime.strptime(
                form_data[f"{JURISTIC_PERSON_INDIVIDUAL}-date_of_birth"], "%Y-%m-%d"
            ).date()
        except KeyError:
            # Birth date not available - ignore
            pass
        except TypeError as e:
            if isinstance(
                form_data[f"{JURISTIC_PERSON_INDIVIDUAL}-date_of_birth"], datetime.date
            ):
                # Already a date - ignore
                pass
            else:
                raise e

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

    def _set_client_type(self, instance=None, data=empty):
        """
        Tries to figure out what type of client can best be used to represent this client in the new system.
        """
        unselected_types = JuristicPersonMixin.get_configured_person_types()

        if data != empty and data is not None:
            # Assume data is in 'to_representation' format.
            partner_type = data.get(
                "partnerType", data.get(f"{self.get_form_prefix()}-partnerType", "")
            ).lower()

            if partner_type != "":
                # Set type based on legacy 'partnerType' field name.
                if partner_type == Individual._meta.verbose_name.title().lower():
                    unselected_types.remove(JURISTIC_PERSON_INDIVIDUAL)

                elif partner_type == "organization":
                    label = data.get(
                        "label", data.get(f"{self.get_form_prefix()}-label", "")
                    ).lower()
                    if label.endswith("trust"):
                        unselected_types.remove(JURISTIC_PERSON_TRUST)
                    else:
                        unselected_types.remove(JURISTIC_PERSON_COMPANY)
            else:
                # Data is in 'to_internal' format.
                for client_type in JuristicPersonMixin.get_configured_person_types():
                    if any(field.startswith(client_type) for field in data.keys()):
                        unselected_types.remove(client_type)
                        break

            # Set type based on model field names.
            unselected_types = [
                type_ for type_ in unselected_types if type_ not in data
            ]

        self._filter_client_type_fields(unselected_types)
        super()._set_client_type(instance=instance, data=data)

    def _to_internal_value_pre(self, data):

        self._set_client_type(self.instance, data)

        ret = super()._to_internal_value_pre(data)

        try:
            ret["start"] = datetime.datetime.fromtimestamp(ret["start"]).date()
        except KeyError:
            # No start date defined - ignore
            pass
        except TypeError as e:
            if not isinstance(ret["start"], datetime.date):
                # Not already a date - re-raise.
                raise e

        try:
            # The 'active' field is used by the nested UserSerializerV1. This ClientSerializerV1 maps the field
            # to 'end', and consumes it as part of the serialization process: inject it into the data set
            # again so that it is available to be used by UserSerializerV1.
            # See https://github.com/pallidus-fintech/atrade-portal/pull/261
            is_active = ret["end"] is True or ret["end"] in EMPTY_VALUES
            ret["user"]["active"] = is_active

            if ret["end"] is False:
                ret["end"] = timezone.now().date()
            else:
                del ret["end"]
        except KeyError:
            # No end date defined - ignore
            pass

        try:
            ret["client_group"] = get_client_group_id(ret["client_group"])
        except KeyError:
            # Client group not set - ignore
            pass

        try:
            ret["channel"] = get_channel_internal(ret["channel"])
        except KeyError:
            # Channel not set - ignore
            pass

        return ret

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        if instance.is_individual:
            ret["partnerType"] = "INDIVIDUAL"
        elif instance.is_company:
            ret["partnerType"] = "ORGANIZATION"
        elif instance.is_trust:
            ret["partnerType"] = "ORGANIZATION"
        else:
            raise ValidationError(
                _("Could not determine partner type."), code="invalid_identifier"
            )

        dt = datetime.datetime.combine(
            instance.start, datetime.datetime.min.time(), pytz.timezone("UTC")
        )  # Get date as UTC
        ret["accountOpened"] = int(time.mktime(dt.timetuple()))

        ret["active"] = instance.end is None

        ret["customerGroupName"] = get_client_group_representation(
            instance.client_group.name
        )

        ret["channel"] = get_channel_representation(instance.channel)

        ret["label"] = instance.get_full_name()
        if instance.is_trust and not ret["label"].endswith(" trust"):
            ret["label"] += " trust"

        return ret

    def _to_representation_post(self, data):
        ret = super()._to_representation_post(data)

        if ret["dWTExemptCd"] == "":
            ret["dWTExemptCd"] = "0"

        return ret


class ClientSerializerV2(
    FlatJSONSerializer, ClientSerializerMixin, serializers.ModelSerializer
):
    """
    Version 2 of the Client serializer - outputs JSON in the same format as stored internally in for the 'Client'
    model.
    """

    user = UserSerializerV2()
    juristic_person_individual = IndividualSerializerV2(allow_null=True, required=False)
    juristic_person_company = CompanySerializerV2(allow_null=True, required=False)
    juristic_person_trust = TrustSerializerV2(allow_null=True, required=False)

    client_type = serializers.CharField(required=False)

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.Client
        fields = (
            "uuid",
            "client_type",
            "start",
            "end",
            "user",
            "account_id",
            "client_id",
            "channel",
            "client_group",
            "dwt_exemption_code",
            "dwt_percentage",
            JURISTIC_PERSON_INDIVIDUAL,
            JURISTIC_PERSON_COMPANY,
            JURISTIC_PERSON_TRUST,
            "terms_accepted",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )

    def _form_data_to_internal_value_pre(self, form_data):
        form_data["bank_account-bank_name"] = {
            "name": form_data["bank_account-bank_name"]
        }

        try:
            if form_data[f"{JURISTIC_PERSON_INDIVIDUAL}-date_of_death"] == "":
                form_data[f"{JURISTIC_PERSON_INDIVIDUAL}-date_of_death"] = None
        except KeyError:
            # Not set - ignore
            pass

        try:
            if form_data[f"{JURISTIC_PERSON_INDIVIDUAL}-date_of_insolvency"] == "":
                form_data[f"{JURISTIC_PERSON_INDIVIDUAL}-date_of_insolvency"] = None
        except KeyError:
            # Not set - ignore
            pass

        return form_data

    def _set_client_type(self, instance=None, data=empty):
        """
        Tries to figure out what type of client can best be used to represent this client in the new system.
        """
        unselected_types = JuristicPersonMixin.get_configured_person_types()

        if data != empty and data is not None:
            try:
                client_type = data.get(
                    "client_type", data.get(f"{self.get_form_prefix()}-client_type", "")
                ).lower()
                if client_type == Individual._meta.verbose_name.title().lower():
                    unselected_types.remove(JURISTIC_PERSON_INDIVIDUAL)

                elif client_type == Company._meta.verbose_name.title().lower():
                    unselected_types.remove(JURISTIC_PERSON_COMPANY)

                elif client_type == Trust._meta.verbose_name.title().lower():
                    unselected_types.remove(JURISTIC_PERSON_TRUST)
            except KeyError:
                # No client type defined, will be handled by super class.
                pass

        self._filter_client_type_fields(unselected_types)
        super()._set_client_type(instance=instance, data=data)

    def _to_internal_value_pre(self, data):

        self._set_client_type(self.instance, data)

        ret = super()._to_internal_value_pre(data)

        try:
            if ret["end"] == "":
                ret["end"] = None
        except KeyError:
            # No end date defined - ignore
            pass

        return ret

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        ret["client_type"] = instance.type

        return ret


class DocumentSerializerV1(DataProcessingSerializerMixin, serializers.ModelSerializer):
    """
    Serializer for FICA documents.

    NOTE: The following additional fields need to be provided during de-serialization in order to create a new file:

        file_name: the name of hte file
        file_type: the file's MIME type
        file_content: the file's content, encoded as a base64 string
    """

    type = serializers.SlugRelatedField(
        queryset=DocumentType.objects, slug_field="type"
    )

    juristic_person_individual = serializers.SlugRelatedField(
        required=False, queryset=Individual.objects, slug_field="identifier"
    )
    juristic_person_company = serializers.SlugRelatedField(
        required=False, queryset=Company.objects, slug_field="registration_number"
    )
    juristic_person_trust = serializers.SlugRelatedField(
        required=False, queryset=Trust.objects, slug_field="trust_number"
    )

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = Document
        fields = (
            "type",
            "file",  # <- We'll create this dynamically based on the file information provided
            "status",
            JURISTIC_PERSON_INDIVIDUAL,
            JURISTIC_PERSON_COMPANY,
            JURISTIC_PERSON_TRUST,
            "created",
            "created_by",
            "modified",
            "modified_by",
        )

    def _filter_person_type_fields(self, unselected_types):
        """
        Removes the relevant juristic_person type fields from the serializer. This ensures that only fields
        for one specific person type will be serialized.

        :param unselected_types: The person types that should not be serialized.
        """
        if unselected_types != JuristicPersonMixin.get_configured_person_types():
            # Type was set, commit changes
            try:
                all(map(self.fields.pop, unselected_types))
            except KeyError:
                # Fields have already been updated - ignore
                pass

    def _set_juristic_person_type(self, instance=None, data=empty):
        """
        Tries to figure out what type of juristic_person model this document is attached to.
        """

        unselected_types = JuristicPersonMixin.get_configured_person_types()

        if instance is not None:
            # Update type based on instance
            unselected_types.remove(instance.juristic_person_field_name)

        if data != empty and data is not None:
            for person_type in JuristicPersonMixin.get_configured_person_types():
                if data.get(person_type, empty) is not empty:
                    unselected_types.remove(person_type)

        self._filter_person_type_fields(unselected_types)

        if all(
            person_type in self.fields
            for person_type in JuristicPersonMixin.get_configured_person_types()
        ):
            raise ValidationError(
                _(
                    "Could not determine the type of juristic person for this document record."
                ),
                code="invalid_person_type",
            )

    def _to_internal_value_pre(self, data):
        self._set_juristic_person_type(data=data)
        ret = super()._to_internal_value_pre(data)

        try:
            # Get file content
            file_content = base64.decodebytes(ret["file_content"].encode("utf-8"))

            # Create internal representation of the file.
            uploaded_file = SimpleUploadedFile(
                ret["file_name"], file_content, ret["file_type"]
            )
        except KeyError:
            raise ValidationError(
                _("Missing file information."), code="missing_file_info"
            )

        ret["file"] = uploaded_file  # Inject the newly created file into the ret.

        return ret

    def to_representation(self, instance):
        self._set_juristic_person_type(instance)

        return super().to_representation(instance)

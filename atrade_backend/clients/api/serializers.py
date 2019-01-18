from datetime import datetime

import phonenumbers
from django.utils import timezone
from django.utils.translation import ugettext_lazy as _
from django_countries.serializers import CountryFieldMixin
from phonenumber_field.validators import validate_international_phonenumber
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.fields import empty

from atrade_backend.clients.forms import (
    IndividualClientForm,
    TrustClientForm,
    CompanyClientForm,
)
from atrade_backend.core.forms import NestedModelForm
from atrade_backend.core.utils import rec_merge
from atrade_backend.users.models import User
from atrade_backend.zanibal.utils import (
    get_date_from_zanibal_timestamp,
    get_zanibal_timestamp_from_date,
)
from ...clients import models
from ...clients.models import (
    JuristicPersonMixin,
    IdentifierType,
    ClientGroup,
    Client,
    Individual,
    Company,
    Trust,
)
from ...core.api.serializers import NestingSerializer, MappedFieldsSerializerMixin, UniqueFieldsMixin
from ...users.api.serializers import UserSerializerV1, UserSerializerV2

DEFAULT_NONE = _("(none provided)")
CHANNEL_MAPPINGS = {"OFFICE": "E", "WEB": "W"}


def validate_phone_number(value):
    """
    Convert national phone numbers to international phone numbers

    :param value: Phone number
    :return: The phone number in international format, with country dialing codes added etc.
    """
    if value is None or len(value) == 0:
        return value

    number = phonenumbers.parse(value, "ZA")
    international_number = phonenumbers.format_number(
        number, phonenumbers.PhoneNumberFormat.INTERNATIONAL
    )
    return international_number


def _get_identifier_type_mappings():
    """
    Mappings for identifier types that have been configured in the database.
    """
    if IdentifierType.objects.count() > 3:
        # Only three types are known at present. Expand mappings here if more are added later.
        raise ValidationError(_("Unknown identifier type."), code="invalid_identifier")

    id_doc = IdentifierType.objects.get(type="Identity document")
    drivers_license = IdentifierType.objects.get(type="Driver's license")
    passport = IdentifierType.objects.get(type="International passport")

    identifier_type_mappings = {
        "I": (id_doc.id, id_doc.type),
        "R": (drivers_license.id, drivers_license.type),
        "P": (passport.id, passport.type),
    }

    return identifier_type_mappings


def get_identifier_type_id(id_type):
    """
    Finds the instance database ID for the identifier type provided.

    :param id_type: The identifier's database id, single-character legacy representation, or text description.
    :return: The database ID of the matching identifier type.
    :raises: ValidationError if the id could not be retrieved.
    """
    try:
        return id_type.id
    except AttributeError:
        # Not an identifier type instance, continue.
        pass

    try:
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

    :param id_type: The database id or full text description of the IdentifierType type linked to this client.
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
    At this stage, the client group code is just the first character of the group name.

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


def get_client_group_mapping_id(group):
    """
    Returns the relevant ClientGroup instance's databased ID.

    :param group: The ClientGroup identifier, either its  single character code, or full text. Providing the
    database ID as input is a no-op.
    :return: The database id of the ClientGroup.
    """
    try:
        return group.id
    except AttributeError:
        # Not a group instance, continue.
        pass

    try:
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
    client_group_mappings = _get_client_group_mappings()

    for key, value in client_group_mappings.items():
        if value[1].lower() == group.lower():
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


class ZanibalTimestamp2DateField(serializers.IntegerField):
    def to_internal_value(self, data):
        """
        Converts Zanibal timestamp format to date.datetime
        :param data: date in milliseconds
        :return: date as date.datetime
        """
        ret = super().to_internal_value(data)
        return get_date_from_zanibal_timestamp(ret)

    def to_representation(self, value):
        """
        Converts date.datetime to Zanibal timestamp format
        :param value: date as date.datetime
        :return: date in milliseconds
        """
        value = get_zanibal_timestamp_from_date(value)

        return super().to_representation(value)


class Boolean2DelimitedDateField(serializers.BooleanField):
    """
    Sets an 'end' date for the model based on the value of the boolean field.
    """

    def to_internal_value(self, data):
        """
        :param data: A boolean value that indicates whether this instance is active or not.
        :return: None if the record is active, the current date otherwise.
        """
        if super().to_internal_value(data) is True:
            return None

        return timezone.now().strftime("%Y-%m-%d")


class AccountDateFrameSerializerMixinV1(serializers.Serializer):
    """
    Serializer mixin for setting a start date and client status based on legacy Zanibal data fields.
    """

    accountOpened = ZanibalTimestamp2DateField(source="start")
    active = Boolean2DelimitedDateField(source="end", allow_null=True)

    class Meta:
        abstract = True
        fields = ("active", "accountOpened")

    def to_representation(self, instance):
        """
        Convert None to True for 'active' field.

        :param instance: A dateframed instance
        :return: A dictionary with an 'active' key to indicate the status of this instance.
        """
        ret = super().to_representation(instance)
        ret["active"] = ret.get("active", None) is None

        return ret


class BankSerializerV1(MappedFieldsSerializerMixin, UniqueFieldsMixin, serializers.ModelSerializer):
    class Meta:
        model = models.Bank
        fields = ("name",)

        field_mappings = {"name": "setttlementBankName"}


class BankSerializerV2(UniqueFieldsMixin, serializers.ModelSerializer):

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
    MappedFieldsSerializerMixin, NestingSerializer, serializers.ModelSerializer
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


class ResidentialAddressSerializerV1(
    MappedFieldsSerializerMixin, serializers.ModelSerializer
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


class PostalAddressSerializerV1(
    MappedFieldsSerializerMixin, serializers.ModelSerializer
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


class AlternateContactSerializerV1(
    MappedFieldsSerializerMixin, serializers.ModelSerializer
):
    class Meta:
        model = models.AlternateContact
        fields = ("name", "email", "address", "phone", "relationship")

        field_mappings = {
            "name": "nextofKin",
            "email": "nexofKinEmailAddress",
            "address": "nextofKinAddress",
            "phone": "nextofKinPhone",
            "relationship": "nextofKinRelationship",
        }

    def __init__(self, instance=None, data=empty, **kwargs):
        super().__init__(instance=instance, data=data, **kwargs)

        # We'll re-format the phone number in a custom validator - remove 'validate_international_phonenumber'.
        self.fields["phone"].validators = [
            validator
            for validator in self.fields["phone"].validators
            if validator is not validate_international_phonenumber
        ]

    # def to_internal_value(self, data):
    #     ret = super().to_internal_value(data)
    #     # ret = {
    #     #     **data
    #     # }  # Make a copy so that we do not change the original data structure
    #
    #     ret["phone"] = self.validate_phone(ret["phone"])
    #
    #     ret = super().to_internal_value(ret)
    #
    #     return ret

    def validate_phone(self, value):
        return validate_phone_number(value)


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


class ContactSerializerV1(
    MappedFieldsSerializerMixin, NestingSerializer, serializers.ModelSerializer
):

    EMAIL_PLACEHOLDERS = [
        "general@atrade.co.za",
        "portal@atrade.co.za",
        "law@nwk.co.za",
    ]

    alternate_contact = AlternateContactSerializerV1(required=False)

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

    def validate_cell_phone(self, value):
        return validate_phone_number(value)

    def validate_home_phone(self, value):
        return validate_phone_number(value)

    def validate_work_phone(self, value):
        return validate_phone_number(value)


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


class JuristicPersonSerializerV1(
    MappedFieldsSerializerMixin,
    CountryFieldMixin,
    NestingSerializer,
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
            "country_of_domicile",
            "resident_status",
            "fica_compliant",
            "bank_account",
            "residential_address",
            "postal_address",
        )

        field_mappings = {
            "tax_number": "taxIdNumber",
            "country_of_domicile": "countryOfDomicile",
            "resident_status": "residentStatus",
            "fica_compliant": "ficaCompliant",
        }

    def to_representation(self, instance):
        """
        FICA status is saved as using yes/no fields on the legacy Zanibal system, instead of True/False.
        """
        ret = super().to_representation(instance)

        if ret["ficaCompliant"] is True:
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
            "resident_status",
            "fica_compliant",
            "bank_account",
            "residential_address",
            "postal_address",
        )


class IndividualSerializerV1(JuristicPersonSerializerV1, serializers.ModelSerializer):

    # date_of_birth = ZanibalTimestamp2DateField()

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

    def to_internal_value(self, data):
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure

        # ret = self._to_internal_field_mappings(ret)

        try:
            self.safe_set(ret, "identifier_type", get_identifier_type_id(self.safe_get(ret, "identifier_type")))
        except KeyError:
            # Identifier type not set, ignore.
            pass

        try:
            self.safe_set(ret, "date_of_birth", get_date_from_zanibal_timestamp(self.safe_get(ret, "date_of_birth")))
        except KeyError:
            # Date of birth not set, ignore.
            pass
        except ValueError:
            # Already a date
            pass

        ret = super().to_internal_value(ret)
        return ret

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        ret["identifierType"] = get_identifier_type_representation(
            instance.identifier_type.type
        )

        ret["label"] = f"{instance.get_full_name()}"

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


class CompanySerializerV1(JuristicPersonSerializerV1, serializers.ModelSerializer):
    tax_year_end = serializers.CharField(required=False)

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


class CompanySerializerV2(JuristicPersonSerializerV2, serializers.ModelSerializer):
    class Meta:
        model = models.Company
        fields = (
            "start",
            "end",
            "contact",
            "tax_number",
            "resident_status",
            "fica_compliant",
            "bank_account",
            "residential_address",
            "postal_address",
            "identifier",
            "label",
            "tax_year_end",
        )


class TrustSerializerV1(JuristicPersonSerializerV1, serializers.ModelSerializer):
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


class ClientSerializerMixin:
    def __init__(self, instance=None, data=empty, **kwargs):

        if instance is not None or data != empty:
            self._set_client_type(instance, data)
        super().__init__(instance=instance, data=data, **kwargs)

    def _filter_client_type_fields(self, unselected_types):
        """
        Removes the relevant client type fields from the serializer. This ensures that only fields
        for one specific client type will be serialized.

        :param unselected_types: The client types that shoulc not be serialized.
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
        Tries to figure out what type of client can best be used to represent this client in the new system.
        """

        unselected_types = JuristicPersonMixin.get_configured_person_types()

        if instance is not None:
            # Update type based on instance
            if instance.is_individual:
                unselected_types.remove("juristic_person_individual")
            elif instance.is_company:
                unselected_types.remove("juristic_person_company")
            elif instance.is_trust is not None:
                unselected_types.remove("juristic_person_trust")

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

        if "juristic_person_individual" in self.fields:
            forms.add(IndividualClientForm)

        if "juristic_person_company" in self.fields:
            forms.add(CompanyClientForm)

        if "juristic_person_trust" in self.fields:
            forms.add(TrustClientForm)

        if len(forms) != 1:
            raise ValidationError(
                _(
                    "Could not determine which form to use for serializing client record."
                ),
                code="invalid_client_type",
            )

        return forms.pop()

    def _get_form_data(self, validated_data):
        form_data = self.flatten_json_data(validated_data, root_prefix="client")

        form_data["client-client_group"] = form_data["client-client_group"].id
        form_data["bank_account-bank_name"] = form_data["bank_name-name"]
        try:
            form_data["juristic_person_individual-identifier_type"] = form_data[
                "juristic_person_individual-identifier_type"
            ].id
        except KeyError:
            # Type not set - ignore
            pass

        try:
            form_data[
                "juristic_person_individual-date_of_birth"
            ] = form_data["juristic_person_individual-date_of_birth"].strftime(
                "%Y-%m-%d"
            )
        except KeyError:
            # Birth date not available - ignore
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
        if instance is not None:
            # Doing update - pull current instance fields into form as well
            validated_data = rec_merge(
                self.to_internal_value(self.data), validated_data
            )

        # TODO: Optimization - don't serialize instance / data again.
        # serializer = self.__class__(instance=instance, data=validated_data)
        # serializer.is_valid(raise_exception=True)
        # form_data = serializer.flat_data
        # form_data = self.flatten_json_data(validated_data, root_prefix="client")
        form_data = self._get_form_data(validated_data)

        # Bind the client data to the Client form.
        form_class = self._get_client_form_for_client_type()

        form = form_class(data=form_data, instance=instance)
        forms = form.get_nested_forms(data=form_data, instance=instance)

        try:
            # See if the user account for this client record already exists.
            if instance is None:
                forms["user"].instance = User.objects.get(
                    username=validated_data["user"]["username"]
                )
        except User.DoesNotExist:
            # User will be created as part of the form submission - ignore
            pass

        if "alternate_contact-name" not in form_data:
            forms.pop("alternate_contact")

        errors = {}
        for form in forms.values():
            # Run through all of the form validations
            if not form.is_valid():
                errors[form.Meta.model.__name__] = {form.prefix: form.errors}

        if errors:
            raise serializers.ValidationError(errors)

        return NestedModelForm.save_forms(forms)

    def create(self, validated_data):
        return self._submit_form(validated_data)

    def update(self, instance, validated_data):
        return self._submit_form(validated_data, instance=instance)


class ClientSerializerV1(
    MappedFieldsSerializerMixin,
    ClientSerializerMixin,
    NestingSerializer,
    serializers.ModelSerializer,
):

    user = UserSerializerV1(allow_null=True)

    juristic_person_individual = IndividualSerializerV1(allow_null=True, required=False)
    juristic_person_company = CompanySerializerV1(allow_null=True, required=False)
    juristic_person_trust = TrustSerializerV1(allow_null=True, required=False)

    class Meta:
        model = models.Client

        fields = (
            "channel",
            "user",
            "zanibal_id",
            "zanibal_client_number",
            "client_group",
            "dwt_exemption_code",
            "dwt_percentage",
            "juristic_person_individual",
            "juristic_person_company",
            "juristic_person_trust",
            "terms_accepted",
        )

        field_mappings = {
            "zanibal_id": "id",
            "zanibal_client_number": "name",
            "client_group": "customerGroupName",
            "dwt_exemption_code": "dWTExemptCd",
            "dwt_percentage": "dWTOverridePerc",
            "termsAndCondAccepted": "termsAndCondAccepted",
        }

    def _set_client_type(self, instance=None, data=empty):
        """
        Tries to figure out what type of client can best be used to represent this client in the new system.
        """
        unselected_types = JuristicPersonMixin.get_configured_person_types()

        if data != empty and data is not None:
            if "partnerType" in data:
                # Set type based on legacy 'partnerType' field name.
                if (
                    data.get("partnerType", "").lower()
                    == Individual._meta.verbose_name.title().lower()
                ):
                    unselected_types.remove("juristic_person_individual")
                else:
                    label = data.get("label", "").lower()
                    if label.endswith("trust"):
                        unselected_types.remove("juristic_person_trust")
                    else:
                        unselected_types.remove("juristic_person_company")

            # Set type based on model field names.
            unselected_types = [
                type_ for type_ in unselected_types if type_ not in data
            ]

        self._filter_client_type_fields(unselected_types)
        super()._set_client_type(instance=instance, data=data)

    def to_internal_value(self, data):
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure

        # ret = self._to_internal_field_mappings(ret)
        self._set_client_type(self.instance, ret)

        try:
            ret["customerGroupName"] = get_client_group_mapping_id(ret["customerGroupName"])
        except KeyError:
            # Client group not set, ignore
            pass

        try:
            ret["channel"] = get_channel_internal(ret["channel"])
        except KeyError:
            # Channel not set, ignore
            pass

        ret = super().to_internal_value(ret)

        return ret

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        ret["id"] = int(ret["id"])
        ret["customerGroupName"] = get_client_group_representation(
            instance.client_group.name
        )

        ret["channel"] = get_channel_representation(instance.channel)

        ret["label"] = instance.get_full_name()

        if instance.is_individual:
            ret["partnerType"] = "INDIVIDUAL"
        elif instance.is_company:
            ret["partnerType"] = "COMPANY"
        elif instance.is_trust:
            ret["partnerType"] = "COMPANY"
            if not ret["label"].endswith("trust"):
                ret["label"] += " trust"
        else:
            raise ValidationError(
                _("Could not determine partner type."), code="invalid_identifier"
            )

        return ret


class ClientSerializerV2(
    ClientSerializerMixin, NestingSerializer, serializers.ModelSerializer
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
            "zanibal_id",
            "zanibal_client_number",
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

    def _set_client_type(self, instance=None, data=empty):
        """
        Tries to figure out what type of client can best be used to represent this client in the new system.
        """
        unselected_types = JuristicPersonMixin.get_configured_person_types()

        if data != empty and data is not None:
            try:
                client_type = data["client_type"].lower()
                if client_type == Individual._meta.verbose_name.title().lower():
                    unselected_types.remove("juristic_person_individual")

                elif client_type == Company._meta.verbose_name.title().lower():
                    unselected_types.remove("juristic_person_company")

                elif client_type == Trust._meta.verbose_name.title().lower():
                    unselected_types.remove("juristic_person_trust")
            except KeyError:
                # No client type defined, will be handled by super class.
                pass

        self._filter_client_type_fields(unselected_types)
        super()._set_client_type(instance=instance, data=data)

    def to_internal_value(self, data):
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure

        # ret = self._to_internal_field_mappings(ret)

        self._set_client_type(self.instance, ret)
        ret = super().to_internal_value(ret)

        try:
            ret["client_group"] = ret["client_group"].id
        except KeyError:
            # Client group not set, ignore
            pass

        return ret

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        ret["client_type"] = instance.type

        return ret

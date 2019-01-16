import django_countries
import phonenumbers
from django.utils import timezone
from django.utils.translation import ugettext_lazy as _
from django_countries.serializers import CountryFieldMixin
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
    Bank,
    JuristicPersonMixin,
    IdentifierType,
    ClientGroup,
    Client,
)
from ...core.api.serializers import NestingSerializer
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


class BankSerializerV1(serializers.ModelSerializer):
    setttlementBankName = serializers.CharField(source="name")

    class Meta:
        model = models.Bank
        fields = ("setttlementBankName",)

    def validate_setttlementBankName(self, value):
        """
        Verify that the bank name exists in the database.
        """
        if value.lower() not in (bank.name.lower() for bank in Bank.objects.all()):
            raise ValidationError(_("Unknown bank name."), code="invalid_bank_name")

        return value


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


class BankAccountSerializerV1(NestingSerializer):

    bank_name = BankSerializerV1()
    setttlementBankAccountName = serializers.CharField(
        source="account_holder"
    )  # Not required: we can default this to the client's label

    setttlementBankAccountNumber = serializers.CharField(source="account_number")

    setttlementBankAccountSCode = serializers.CharField(
        allow_null=True, allow_blank=True, required=False, source="branch_code"
    )
    setttlementBankBranch = serializers.CharField(
        allow_null=True, allow_blank=True, required=False, source="branch"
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


class ResidentialAddressSerializerV1(serializers.ModelSerializer):
    """
    Serializer for residential addresses
    """

    primaryAddress1 = serializers.CharField(source="line_1")
    primaryAddress2 = serializers.CharField(
        allow_null=True, allow_blank=True, required=False, source="line_2"
    )

    primaryCity = serializers.CharField(source="city")
    primaryState = serializers.ChoiceField(
        choices=models.ResidentialAddress.PROVINCE_CHOICES,
        source="province",
        allow_null=True,
        allow_blank=True,
    )
    primaryPostCode = serializers.CharField(
        source="post_code", allow_null=True, allow_blank=True, required=False
    )
    primaryCountry = serializers.ChoiceField(
        choices=django_countries.countries.countries, source="country", required=False
    )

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


class PostalAddressSerializerV1(serializers.ModelSerializer):
    """
    Serializer for postal addresses. Inherits validations from AddressSerializerMixinV1.
    """

    secondaryAddress1 = serializers.CharField(source="line_1", required=False)
    secondaryAddress2 = serializers.CharField(
        allow_null=True, allow_blank=True, required=False, source="line_2"
    )

    secondaryCity = serializers.CharField(source="city", required=False)
    secondaryState = serializers.ChoiceField(
        choices=models.PostalAddress.PROVINCE_CHOICES, source="province", required=False
    )
    secondaryPostCode = serializers.CharField(
        source="post_code", allow_null=True, allow_blank=True, required=False
    )
    secondaryCountry = serializers.ChoiceField(
        choices=django_countries.countries.countries, source="country", required=False
    )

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


class AlternateContactSerializerV1(serializers.ModelSerializer):
    nexofKin = serializers.CharField(source="name", required=False, allow_blank=True)

    nexofKinEmailAddress = serializers.CharField(
        source="email", required=False, allow_null=True, allow_blank=True
    )

    nextofKinAddress = serializers.CharField(
        source="address", required=False, allow_null=True, allow_blank=True
    )
    nextofKinPhone = serializers.CharField(
        source="phone", required=False, allow_null=True, allow_blank=True
    )

    nextofKinRelationship = serializers.CharField(
        source="relationship", required=False, allow_null=True, allow_blank=True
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


class ContactSerializerV1(NestingSerializer):

    EMAIL_PLACEHOLDERS = [
        "general@atrade.co.za",
        "portal@atrade.co.za",
        "law@nwk.co.za",
    ]

    firstName = serializers.CharField(source="first_name", default=str(DEFAULT_NONE))
    middleName = serializers.CharField(
        allow_null=True, allow_blank=True, required=False, source="middle_name"
    )
    lastName = serializers.CharField(source="last_name", default=str(DEFAULT_NONE))

    cellPhone = serializers.CharField(source="cell_phone")
    homePhone = serializers.CharField(
        allow_null=True, allow_blank=True, required=False, source="home_phone"
    )
    officePhone = serializers.CharField(
        allow_null=True, allow_blank=True, required=False, source="work_phone"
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

    def validate_cellPhone(self, value):
        return validate_phone_number(value)

    def validate_homePhone(self, value):
        return validate_phone_number(value)

    def validate_officePhone(self, value):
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


class JuristicPersonSerializerV1(CountryFieldMixin, NestingSerializer):

    contact = ContactSerializerV1()

    taxIdNumber = serializers.CharField(
        source="tax_number", allow_null=True, allow_blank=True
    )

    countryOfDomicile = serializers.CharField(
        max_length=2, required=False,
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


class IndividualSerializerV1(JuristicPersonSerializerV1):

    identifier = serializers.CharField()
    identifierType = serializers.CharField(source="identifier_type")

    birthDate = ZanibalTimestamp2DateField(source="date_of_birth")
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

    def to_internal_value(self, data):
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure
        ret = super().to_internal_value(ret)

        try:
            ret["identifier_type"] = get_identifier_type_id(ret["identifier_type"])
        except KeyError:
            # Identifier type not set, ignore.
            pass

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


class CompanySerializerV1(JuristicPersonSerializerV1):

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


class TrustSerializerV1(JuristicPersonSerializerV1):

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

        if data != empty and data is not None:
            # Also check type based on data, which might differ from instance or only contain partial data.
            # NOTE: This only works because we assume that it should not be possible to change a client's type.
            if data.get("juristic_person_individual", None) is not None:
                unselected_types.remove("juristic_person_individual")
            elif data.get("juristic_person_company", None) is not None:
                unselected_types.remove("juristic_person_company")
            elif data.get("juristic_person_trust", None) is not None:
                unselected_types.remove("juristic_person_trust")

        if unselected_types != JuristicPersonMixin.get_configured_person_types():
            # Type was set, commit changes
            try:
                all(map(self.fields.pop, unselected_types))
            except KeyError:
                # Fields have already been updated - ignore
                pass

        if all(client_type in self.fields for client_type in JuristicPersonMixin.get_configured_person_types()):
            raise ValidationError(
                _(
                    "Could not determine the type of client for this client record."
                ),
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

        form_data = self.flatten_json_data(validated_data, root_prefix="client")

        # Bind the client data to the Client form.
        form_class = self._get_client_form_for_client_type()

        # Simulate selecting the bank name from the dropdown
        form_data["bank_account-bank_name"] = form_data["bank_name-name"]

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


class ClientSerializerV1(ClientSerializerMixin, NestingSerializer, serializers.ModelSerializer):

    channel = serializers.CharField()

    user = UserSerializerV1(allow_null=True)

    id = serializers.CharField(source="zanibal_id")
    name = serializers.CharField(source="zanibal_client_number")

    dWTExemptCd = serializers.CharField(
        source="dwt_exemption_code", allow_null=True, allow_blank=True, required=False
    )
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

    def _set_client_type(self, instance=None, data=empty):
        """
        Tries to figure out what type of client can best be used to represent this client in the new system.
        """
        unselected_types = JuristicPersonMixin.get_configured_person_types()

        if data != empty and data is not None and "partnerType" in data:
            if data.get("partnerType", "").lower() == "individual":
                unselected_types.remove("juristic_person_individual")
            else:
                label = data.get("label", "").lower()
                if label.endswith("trust"):
                    unselected_types.remove("juristic_person_trust")
                else:
                    unselected_types.remove("juristic_person_company")

        if unselected_types != JuristicPersonMixin.get_configured_person_types():
            # Type was set, commit changes
            try:
                all(map(self.fields.pop, unselected_types))
            except KeyError:
                # Fields have already been updated - ignore
                pass

        super()._set_client_type(instance=instance, data=data)

    def to_internal_value(self, data):
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure

        self._set_client_type(self.instance, data)
        ret = super().to_internal_value(ret)

        try:
            ret["client_group"] = get_client_group_mapping_id(ret["client_group"])
        except KeyError:
            # Client group not set, ignore
            pass

        try:
            ret["channel"] = get_channel_internal(ret["channel"])
        except KeyError:
            # Channel not set, ignore
            pass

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


class ClientSerializerV2(ClientSerializerMixin, NestingSerializer, serializers.ModelSerializer):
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
            "juristic_person_individual",
            "juristic_person_company",
            "juristic_person_trust",
            "terms_accepted",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        ret["client_type"] = instance.type

        return ret


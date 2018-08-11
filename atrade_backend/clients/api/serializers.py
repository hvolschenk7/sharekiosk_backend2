import phonenumbers
from rest_framework import serializers
from rest_framework.fields import empty
from rest_framework.serializers import Serializer

from ...clients import models
from ...clients.models import Client
from ...users.api.serializers import UserSerializer
from ...zanibal.utils import get_date_string_from_zanibal_timestamp
from django.utils.translation import ugettext_lazy as _


DEFAULT_NONE = _("(none provided)")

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


class BankAccountSerializerV1(serializers.ModelSerializer):

    bank_name = BankSerializerV1()
    setttlementBankAccountName = serializers.CharField(
        source="account_holder", required=False
    )  # Not required: we can default this to the client's label

    setttlementBankAccountNumber = serializers.IntegerField(source="account_number")

    setttlementBankAccountSCode = serializers.IntegerField(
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
        attrs = super(BankAccountSerializerV1, self).validate(attrs)

        if "account_holder" not in attrs:
            # Derive default account holder name from available name data
            # TODO: Log this event!
            client_data = self.root.initial_data
            name = client_data.get("label", None)
            if name is None:
                name = client_data.get("firstName", "")
                " ".join([name, client_data.get("lastName", "")]).strip()

            attrs["account_holder"] = name

        return attrs


class AddressSerializerV1(serializers.ModelSerializer):
    primaryAddress1 = serializers.CharField(source="line_1")
    primaryAddress2 = serializers.CharField(
        allow_blank=True, required=False, source="line_2"
    )

    primaryCity = serializers.CharField(source="city")
    primaryState = serializers.ChoiceField(
        choices=models.Address.PROVINCE_CHOICES, source="province"
    )
    primaryPostCode = serializers.IntegerField(source="post_code", required=False)

    class Meta:
        model = models.Address
        fields = (
            "primaryAddress1",
            "primaryAddress2",
            "primaryCity",
            "primaryState",
            "primaryPostCode",
        )


class ContactSerializerV1(serializers.ModelSerializer):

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

    emailAddress1 = serializers.CharField(source="email_address")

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

    def validate_cellPhone(self, value):
        # Convert national phone numbers to international phone numbers
        number = phonenumbers.parse(value, "ZA")
        return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.INTERNATIONAL)


class NextOfKinSerializerV1(serializers.ModelSerializer):
    nexofKin = serializers.CharField(source="name")
    nexofKinEmailAddress = serializers.CharField(source="email", required=False)

    nextofKinAddress = serializers.CharField(source="address", required=False)
    nextofKinPhone = serializers.CharField(source="phone", required=False)

    nextofKinRelationship = serializers.CharField(source="relationship", required=False)

    class Meta:
        model = models.NextOfKin
        fields = (
            "nexofKin",
            "nexofKinEmailAddress",
            "nextofKinAddress",
            "nextofKinPhone",
            "nextofKinRelationship",
        )


class JuristicPersonMixinV1(serializers.Serializer):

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
    address = AddressSerializerV1()

    class Meta:
        abstract = True
        fields = (
            "contact",
            "taxIdNumber",
            "countryOfDomicile",
            "residentStatus",
            "ficaCompliant",
            "bank_account",
            "address",
        )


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
            "address",
            "identifier",
            "identifierType",
            "birthDate",
            "nationality",
        )

    def validate_birthDate(self, value):
        return get_date_string_from_zanibal_timestamp(value)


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
            "address",
            "identifier",
            "label",
            "company_tax_year_end",
        )


class NestingSerializerMixin(serializers.Serializer):
    def to_internal_value(self, data):
        data = self.nest_json_data(self, data)
        return super(NestingSerializerMixin, self).to_internal_value(data)

    def to_representation(self, instance):
        ret = super(NestingSerializerMixin, self).to_representation(instance)
        return self.flatten_json_data(ret)

    @classmethod
    def flatten_json_data(cls, data, root_prefix=None):
        """
        Convert nested JSON data into a flat dictionary

        :param data: the JSON data to flatten
        :param root_prefix: specifying a root prefix will cause all field names to be
                       prefixed with the parent fields' name. If no prefix is provided
                       then the field names will not be modified.
        :return: A flat representation of the JSON structure.
        """
        instance_data = {}

        def flatten(data_field, name="", prefix=None):
            if isinstance(data_field, dict):
                for key, value in data_field.items():
                    if prefix is not None:
                        # Add prefixes to all nested data elements
                        if name is not None and len(name) > 0:
                            # Nesting level has increased; set new prefix
                            prefix = name
                    flatten(value, name=key, prefix=prefix)
            elif isinstance(data_field, list):
                i = 0
                for item in data_field:
                    flatten(item, name=name + str(i) + "_")
                    i += 1
            else:
                if prefix is not None and len(prefix) > 0:
                    instance_data[f"{prefix}-{name}"] = str(data_field)
                else:
                    instance_data[name] = str(data_field)

        flatten(data, prefix=root_prefix)
        return instance_data

    @classmethod
    def nest_json_data(cls, serializer, data, prune_data=False):
        def get_data_copy(key):
            return data[key]

        def get_data_pop(key):
            return data.pop(key)

        get_data = get_data_pop if prune_data else get_data_copy

        def nest(serializer, data):
            fields = serializer.fields
            field_data = {}
            for name, field in fields.items():
                # Check if there is any data available for the nested Serializer
                if isinstance(field, Serializer):
                    field_data[name] = nest(field, data)
                elif name in data:
                    field_data[name] = get_data(name)
            return field_data

        return nest(serializer, data)


class ClientSerializerVersion1(
    AccountOpenedSerializerMixin, NestingSerializerMixin, serializers.ModelSerializer
):

    user = UserSerializer()

    id = serializers.CharField(source="zanibal_id")
    name = serializers.CharField(source="zanibal_client_number")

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
            "termsAndCondAccepted",
            "juristic_person_individual",
            "juristic_person_organization",
        )

    def __init__(self, instance=None, data=empty, **kwargs):

        if data is not empty:
            self.set_client_type(data)

        super(ClientSerializerVersion1, self).__init__(
            instance=instance, data=data, **kwargs
        )

    # def create(self, validated_data):
    #     user = User(**validated_data.pop("user"))
    #     start_data = validated_data.pop("start")
    #
    #     try:
    #         juristic_person = IndividualSerializerV1().create(validated_data.pop("juristic_person_individual"))
    #     except KeyError:
    #         juristic_person = Organization(**validated_data.pop("juristic_person_organization"))
    #
    #     # bank_account_data = validated_data.pop("bank_account")
    #     # address_data = validated_data.pop("address")
    #
    #     client = Client(**validated_data)
    #
    #     client.zanibal_id = validated_data.get("zanibal_id")
    #     client.zanibal_client_number = validated_data.get("zanibal_client_number")
    #
    #     client.client_group = validated_data.get("client_group")
    #     client.terms_accepted = validated_data.get("terms_accepted"
    #                                                )
    #     # user = UserSerializer(**validated_data)
    #     return client

    def set_client_type(self, data):
        if (
            data.get("partnerType", Client.INDIVIDUAL.id).lower()
            == Client.INDIVIDUAL.id.lower()
        ):
            self.fields.pop("juristic_person_organization")
        else:
            self.fields.pop("juristic_person_individual")

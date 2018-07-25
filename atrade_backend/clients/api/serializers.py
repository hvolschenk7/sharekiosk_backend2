import datetime
from rest_framework import serializers
from rest_framework.fields import empty
from rest_framework.serializers import Serializer

from .. import models
from ...users.api.serializers import UserSerializer


class DateFramedSerializerMixin(serializers.Serializer):
    accountOpened = serializers.IntegerField(source="start")

    def validate_accountOpened(self, value):
        # It looks like Zanibal pads the date field with 3 extra zeros in the database?
        date = datetime.datetime.fromtimestamp(int(str(value)[:-3]))
        return date

    class Meta:
        abstract = True
        fields = ("accountOpened",)


class BankSerializer(serializers.ModelSerializer):
    setttlementBankName = serializers.CharField(source="name")

    class Meta:
        model = models.Bank
        fields = ("setttlementBankName",)


class BankAccountSerializer(serializers.ModelSerializer):

    bank_name = BankSerializer()
    setttlementBankAccountName = serializers.CharField(source="account_holder")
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


class AddressSerializer(serializers.ModelSerializer):
    primaryAddress1 = serializers.CharField(source="line_1")
    primaryAddress2 = serializers.CharField(
        allow_blank=True, required=False, source="line_2"
    )

    primaryCity = serializers.CharField(source="city")
    primaryState = serializers.ChoiceField(
        choices=models.Address.PROVINCE_CHOICES, source="address_province"
    )
    primaryPostCode = serializers.IntegerField(source="post_code")

    class Meta:
        model = models.Address
        fields = (
            "primaryAddress1",
            "primaryAddress2",
            "primaryCity",
            "primaryState",
            "primaryPostCode",
        )


class ContactSerializer(serializers.ModelSerializer):

    firstName = serializers.CharField(source="first_name")
    middleName = serializers.CharField(
        allow_blank=True, required=False, source="middle_name"
    )
    lastName = serializers.CharField(source="last_name")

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


class NextOfKinSerializer(ContactSerializer):
    # TODO map next of kin data to contact fields
    nexofKin = serializers.CharField(source="first_name")
    nexofKinEmailAddress = serializers.CharField(source="email_address")

    nextofKinAddress = serializers.CharField(source="address")
    nextofKinPhone = serializers.CharField(source="nok_phone")

    nextofKinRelationship = serializers.CharField(source="relationship")

    class Meta:
        model = models.NextOfKin
        fields = (
            "nexofKin",
            "nexofKinEmailAddress",
            "nextofKinAddress",
            "nextofKinPhone",
            "nextofKinRelationship",
        )


class JuristicPersonMixin(serializers.Serializer):

    contact = ContactSerializer(source="*")

    taxIdNumber = serializers.CharField(source="tax_number")

    countryOfDomicile = serializers.CharField(
        max_length=2, source="country_of_domicile"
    )
    residentStatus = serializers.ChoiceField(
        choices=models.JuristicPersonModel.RESIDENT_STATUS, source="resident_status"
    )

    ficaCompliant = serializers.BooleanField(source="fica_compliant", default=False)

    bank_account = BankAccountSerializer()
    address = AddressSerializer()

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


class IndividualSerializer(JuristicPersonMixin, serializers.ModelSerializer):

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


class OrganizationSerializer(JuristicPersonMixin, serializers.ModelSerializer):

    identifier = serializers.CharField(source="registration_number")
    label = serializers.CharField(source="company_name")

    # company_tax_year_end not currently maintained in Zanibal system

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


class NestedSerializerMixin(serializers.Serializer):
    def __init__(self, instance=None, data=empty, **kwargs):

        if data is not empty:
            data = NestedSerializerMixin.nest_json_data(self, data)

        super(NestedSerializerMixin, self).__init__(
            instance=instance, data=data, **kwargs
        )

    @classmethod
    def nest_json_data(cls, serializer, data, prune_data=False):

        field_data = {}
        fields = serializer.fields

        def get_data_copy(key):
            return data[key]

        def get_data_pop(key):
            return data.pop(key)

        get_data = get_data_pop if prune_data else get_data_copy

        for name, field in fields.items():
            # Check if there is any data available for the nested Serializer
            if isinstance(field, Serializer):
                field_data[name] = cls.nest_json_data(field, data)
            elif name in data:
                field_data[name] = get_data(name)

        return field_data


class ClientSerializerVersion1(
    DateFramedSerializerMixin, NestedSerializerMixin, serializers.ModelSerializer
):

    user = UserSerializer()

    id = serializers.CharField(source="zanibal_id")
    name = serializers.CharField(source="zanibal_client_number")

    customerGroupName = serializers.ChoiceField(
        choices=models.Client.CLIENT_GROUP_CHOICES, source="client_group"
    )

    juristic_person_individual = IndividualSerializer(
        allow_null=True, required=False, partial=True, source="*"
    )
    juristic_person_organization = OrganizationSerializer(
        allow_null=True, required=False, partial=True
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

    #
    # def create(self, validated_data):
    #     user = models.UserSerializer(**validated_data)
    #     client = Client()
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
        if data.get("partnerType", "INDIVIDUAL") == "INDIVIDUAL":
            self.fields.pop("juristic_person_organization")
        else:
            self.fields.pop("juristic_person_individual")

from rest_framework import serializers

from atrade_backend.users.api.serializers import UserMixin


class DateFramedMixin(serializers.Serializer):
    accountOpened = serializers.IntegerField(source="start")

    class Meta:
        fields = "start"


class BankMixin(serializers.Serializer):
    setttlementBankName = serializers.CharField(source="name")

    class Meta:
        fields = "name"


class BankAccountMixin(BankMixin, serializers.Serializer):
    setttlementBankAccountName = serializers.CharField(source="account_holder")
    setttlementBankAccountNumber = serializers.IntegerField(source="account_number")

    setttlementBankAccountSCode = serializers.IntegerField(
        allow_null=True, required=False, source="branch_code"
    )
    setttlementBankBranch = serializers.CharField(source="branch")

    class Meta:
        fields = ("account_holder", "account_number", "branch_code", "branch")


class AddressMixin(serializers.Serializer):

    primaryAddress1 = serializers.CharField(source="address_line_1")
    primaryAddress2 = serializers.CharField(
        allow_blank=True, required=False, source="address_line_2"
    )

    primaryCity = serializers.CharField(source="address_city")
    primaryState = serializers.CharField(max_length=50, source="address_province")
    primaryPostCode = serializers.IntegerField(source="address_post_code")

    class Meta:
        fields = (
            "address_line_1",
            "address_line_2",
            "address_city",
            "address_province",
            "address_post_code",
        )


class ContactMixin(serializers.Serializer):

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
        fields = (
            "first_name",
            "middle_name",
            "last_name",
            "cell_phone",
            "home_phone",
            "work_phone",
            "email_address",
        )


class NextOfKinMixin(serializers.Serializer):

    # TODO break 'nextofKin into first and last name when saving
    nexofKin = serializers.CharField(source="nok_name")
    nexofKinEmailAddress = serializers.CharField(source="nok_email_address")

    nextofKinAddress = serializers.CharField(source="nok_address")
    nextofKinPhone = serializers.CharField(source="nok_phone")

    nextofKinRelationship = serializers.CharField(source="relationship")

    class Meta:
        fields = (
            "nok_name",
            "nok_email_address",
            "nok_address",
            "nok_phone",
            "relationship",
        )


class JuristicPersonMixin(AddressMixin, BankAccountMixin, serializers.Serializer):

    taxIdNumber = serializers.CharField(source="tax_number")

    countryOfDomicile = serializers.CharField(
        max_length=2, source="country_of_domicile"
    )
    residentStatus = serializers.CharField(max_length=1, source="resident_status")

    ficaCompliant = serializers.BooleanField(source="fica_compliant")

    class Meta:
        fields = (
            "tax_number",
            "country_of_domicile",
            "resident_status",
            "fica_compliant",
        )


class IndividualMixin(ContactMixin, JuristicPersonMixin, serializers.Serializer):

    identifier = serializers.CharField()
    identifierType = serializers.CharField(max_length=1, source="identifier_type")

    birthDate = serializers.IntegerField(source="date_of_birth")
    nationality = serializers.CharField(max_length=2)

    class Meta:
        fields = ("identifier", "identifier_type", "date_of_birth", "nationality")


class OrganizationMixin(JuristicPersonMixin, serializers.Serializer):

    identifier = serializers.CharField(source="registration_number")
    label = serializers.CharField(source="company_name")
    # company_tax_year_end not currently maintained in Zanibal system

    class Meta(JuristicPersonMixin.Meta):
        fields = ("registration_number", "company_name", "company_tax_year_end")


class ZanibalClientSerializer(
    UserMixin,
    DateFramedMixin,
    OrganizationMixin,
    IndividualMixin,
    NextOfKinMixin,
    serializers.Serializer,
):

    id = serializers.CharField(source="zanibal_id")
    name = serializers.CharField(source="zanibal_client_number")
    customerGroupName = serializers.CharField(max_length=1, source="client_group")
    termsAndCondAccepted = serializers.BooleanField(source="terms_accepted")

    class Meta:
        fields = (
            "user",
            "zanibal_id",
            "zanibal_client_number",
            "client_group",
            "terms_accepted",
        )

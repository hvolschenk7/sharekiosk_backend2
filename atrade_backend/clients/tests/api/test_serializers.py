from datetime import datetime

import pytest
from django.conf import settings
from rest_framework.exceptions import ValidationError

from atrade_backend.clients.tests.factories import BankFactory
from ....clients.api import serializers
from ....core.api.serializers import NestingSerializer
from ...models import IdentifierType, ClientGroup, Bank
from ...api.serializers import (
    AccountDateFrameSerializerMixinV1,
    ClientSerializerVersion1,
    BankAccountSerializerV1,
    ContactSerializerV1,
    IndividualSerializerV1,
    JuristicPersonSerializerV1,
    AddressSerializerMixinV1,
    ResidentialAddressSerializerV1,
    PostalAddressSerializerV1,
    AlternateContactSerializerV1,
    _validate_phone_number,
    BankSerializerV1,
    CompanySerializerV1,
    TrustSerializerV1,
)


def test_validate_phone_number(valid_phone_numbers):
    for phone_number in valid_phone_numbers:
        assert _validate_phone_number(phone_number[0]) == phone_number[1]


def test_get_organization_contact_sets_first_and_last_name(
    zanibal_organization_data_sample
):
    serializer = CompanySerializerV1(data=zanibal_organization_data_sample)

    # Simulate NestingSerializer's 'to_internal_value' which would have run by this point
    data = NestingSerializer.nest_json_data(
        serializer, zanibal_organization_data_sample
    )

    processed_data = serializers._get_organization_contact(serializer, data)

    assert processed_data["contact"]["first_name"] == "Jane"
    assert processed_data["contact"]["last_name"] == "Doe"


def test_get_organization_contact_handles_long_names(zanibal_organization_data_sample):
    serializer = CompanySerializerV1(data=zanibal_organization_data_sample)
    zanibal_organization_data_sample["nexofKin"] = "John van der Meer"

    # Simulate NestingSerializer's 'to_internal_value' which would have run by this point
    data = NestingSerializer.nest_json_data(
        serializer, zanibal_organization_data_sample
    )

    processed_data = serializers._get_organization_contact(serializer, data)

    assert processed_data["contact"]["first_name"] == "John"
    assert processed_data["contact"]["last_name"] == "van der Meer"


def test_get_organization_contact_defaults_contact(zanibal_organization_data_sample):

    zanibal_organization_data_sample.pop("nexofKin")
    serializer = CompanySerializerV1(data=zanibal_organization_data_sample)

    # Simulate NestingSerializer's 'to_internal_value' which would have run by this point
    data = NestingSerializer.nest_json_data(
        serializer, zanibal_organization_data_sample
    )

    processed_data = serializers._get_organization_contact(serializer, data)

    assert processed_data["contact"]["first_name"] == serializers.DEFAULT_NONE
    assert processed_data["contact"]["last_name"] == serializers.DEFAULT_NONE


class TestAccountDateFrameSerializerMixinV1:
    def test_validate_accountOpened(self):
        date = datetime.now()
        timestamp = int(date.timestamp()) * 1000

        serializer = AccountDateFrameSerializerMixinV1()
        assert serializer.validate_accountOpened(timestamp) == date.strftime("%Y-%m-%d")

    def test_validate_active_true(self):
        serializer = AccountDateFrameSerializerMixinV1()
        assert serializer.validate_active(True) is None

    def test_validate_active_false(self):
        serializer = AccountDateFrameSerializerMixinV1()
        assert serializer.validate_active(False) == datetime.now().strftime("%Y-%m-%d")


class TestBankSerializerV1:
    @pytest.mark.django_db
    def test_validate_setttlementBankName(self):
        BankFactory.create()
        serializer = BankSerializerV1()
        serializer.validate_setttlementBankName(Bank.objects.all()[:1].get().name)

    @pytest.mark.django_db
    def test_validate_setttlementBankName_auto_suffix(self):
        serializer = BankSerializerV1()
        serializer.validate_setttlementBankName("Capitec")

    @pytest.mark.django_db
    def test_validate_setttlementBankName_firstrand(self):
        serializer = BankSerializerV1()
        serializer.validate_setttlementBankName("Firstrand Bank")

    @pytest.mark.django_db
    def test_validate_setttlementBankName_unknown_raises_exception(self):
        with pytest.raises(ValidationError):
            serializer = BankSerializerV1()
            serializer.validate_setttlementBankName("Unknown")


class TestBankAccountSerializerV1:
    @pytest.mark.django_db
    def test_validate_account_from_label(self, zanibal_individual_data_sample):
        serializer = BankAccountSerializerV1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)

        attrs = serializer.validated_data
        del attrs["account_holder"]

        attrs = serializer.validate(attrs)

        assert attrs["account_holder"] == "JOHN D DOE"

    @pytest.mark.django_db
    def test_validate_account_from_names(self, zanibal_individual_data_sample):
        del zanibal_individual_data_sample["label"]
        serializer = BankAccountSerializerV1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)

        attrs = serializer.validated_data
        del attrs["account_holder"]

        attrs = serializer.validate(attrs)

        assert attrs["account_holder"] == "John Doe"


class TestAddressSerializerMixinV1:
    class AddressSerializerTest(AddressSerializerMixinV1):
        pass

    def test_validate_country(self):

        serializer = self.AddressSerializerTest()
        assert serializer._validate_country("South Africa") == "ZA"
        assert serializer._validate_country("south africa") == "ZA"

    def test_validate_state(self):
        serializer = self.AddressSerializerTest()
        assert serializer._validate_state("NORTH WEST") == "North West"

    def test_validate_state_invalid_choice_raises_exception(self):
        with pytest.raises(ValidationError):
            serializer = self.AddressSerializerTest()
            serializer._validate_state("Nowhere")


class TestResidentialAddressSerializerV1:
    def test_validate_primaryCountry(self):
        serializer = ResidentialAddressSerializerV1()
        assert serializer.validate_primaryCountry("South Africa") == "ZA"
        assert serializer.validate_primaryCountry("south africa") == "ZA"

    @pytest.mark.django_db
    def test_pre_process_data_fixes_state(self, zanibal_individual_data_sample):
        zanibal_individual_data_sample["primaryState"] = "NORTH WEST"

        serializer = ResidentialAddressSerializerV1()
        assert (
            serializer._pre_process_data(zanibal_individual_data_sample)["primaryState"]
            == "North West"
        )

    @pytest.mark.django_db
    def test_pre_process_data_ignores_missing_state(
        self, zanibal_individual_data_sample
    ):
        zanibal_individual_data_sample.pop("primaryState")

        serializer = ResidentialAddressSerializerV1()
        assert "primaryState" not in serializer._pre_process_data(
            zanibal_individual_data_sample
        )

    @pytest.mark.django_db
    def test_to_internal_value_fixes_province(self, zanibal_individual_data_sample):
        zanibal_individual_data_sample["primaryState"] = "NORTH WEST"

        serializer = ResidentialAddressSerializerV1()
        assert (
            serializer.to_internal_value(zanibal_individual_data_sample)["province"]
            == "North West"
        )

    @pytest.mark.django_db
    def test_to_internal_value_raises_exception_for_missing_state(
        self, zanibal_individual_data_sample
    ):
        with pytest.raises(ValidationError):
            zanibal_individual_data_sample.pop("primaryState")

            serializer = ResidentialAddressSerializerV1()
            serializer.to_internal_value(zanibal_individual_data_sample)


class TestCompanySerializerV1:
    @pytest.mark.django_db
    def test_to_internal_value_sets_missing_contact_details(
        self, zanibal_organization_data_sample
    ):
        serializer = CompanySerializerV1(data=zanibal_organization_data_sample)
        # Simulate NestingSerializer's 'to_internal_value' which would have run by this point
        data = NestingSerializer.nest_json_data(
            serializer, zanibal_organization_data_sample
        )

        first_name, last_name = zanibal_organization_data_sample["nexofKin"].split(" ")
        data = serializer.to_internal_value(data)

        assert data["contact"]["first_name"] == first_name
        assert data["contact"]["last_name"] == last_name

    def test_scramble_data(self, zanibal_organization_data_sample):
        settings.ZANIBAL_DATA_SCRAMBLE = True
        serializer = CompanySerializerV1(data=zanibal_organization_data_sample)
        serializer.is_valid(raise_exception=True)

        assert serializer.validated_data["name"] != zanibal_organization_data_sample["label"]


class TestTrustSerializerV1:
    @pytest.mark.django_db
    def test_to_internal_value_sets_missing_contact_details(
        self, zanibal_organization_data_sample
    ):
        zanibal_organization_data_sample["label"] += " Trust"

        serializer = TrustSerializerV1(data=zanibal_organization_data_sample)
        # Simulate NestingSerializer's 'to_internal_value' which would have run by this point
        data = NestingSerializer.nest_json_data(
            serializer, zanibal_organization_data_sample
        )

        first_name, last_name = zanibal_organization_data_sample["nexofKin"].split(" ")
        data = serializer.to_internal_value(data)

        assert data["contact"]["first_name"] == first_name
        assert data["contact"]["last_name"] == last_name

    def test_scramble_data(self, zanibal_organization_data_sample):
        settings.ZANIBAL_DATA_SCRAMBLE = True
        serializer = CompanySerializerV1(data=zanibal_organization_data_sample)
        serializer.is_valid(raise_exception=True)

        assert serializer.validated_data["name"] != zanibal_organization_data_sample["label"]


class TestPostalAddressSerializerV1:
    def test_validate_secondaryCountry(self):
        serializer = PostalAddressSerializerV1()
        assert serializer.validate_secondaryCountry("South Africa") == "ZA"
        assert serializer.validate_secondaryCountry("south africa") == "ZA"

    @pytest.mark.django_db
    def test_pre_process_data_fixes_state(self, zanibal_individual_data_sample):
        zanibal_individual_data_sample["secondaryState"] = "NORTH WEST"

        serializer = PostalAddressSerializerV1()
        assert (
            serializer._pre_process_data(zanibal_individual_data_sample)[
                "secondaryState"
            ]
            == "North West"
        )

    @pytest.mark.django_db
    def test_pre_process_data_ignores_missing_state(
        self, zanibal_individual_data_sample
    ):

        serializer = PostalAddressSerializerV1()
        assert "secondaryState" not in serializer._pre_process_data(
            zanibal_individual_data_sample
        )

    @pytest.mark.django_db
    def test_to_internal_value_fixes_state(self, zanibal_individual_data_sample):

        zanibal_individual_data_sample["secondaryState"] = "NORTH WEST"
        serializer = PostalAddressSerializerV1()
        assert (
            serializer.to_internal_value(zanibal_individual_data_sample)["province"]
            == "North West"
        )

    @pytest.mark.django_db
    def test_to_internal_value_does_not_raise_exception_for_missing_state(
        self, zanibal_individual_data_sample
    ):
        serializer = PostalAddressSerializerV1()
        assert "province" not in serializer.to_internal_value(
            zanibal_individual_data_sample
        )


class TestContactSerializerV1:
    @pytest.mark.django_db
    def test_validate_secondary_email_address(self, zanibal_individual_data_sample):
        zanibal_individual_data_sample["emailAddress2"] = "test_email@nowhere.com"
        zanibal_individual_data_sample[
            "emailAddress1"
        ] = ContactSerializerV1.EMAIL_PLACEHOLDER

        serializer = ContactSerializerV1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)

        attrs = serializer.validated_data
        attrs = serializer.validate(attrs)

        assert attrs["email_address"] == "test_email@nowhere.com"

    @pytest.mark.django_db
    def test_validate_secondary_email_address_no_fallback(
        self, zanibal_individual_data_sample
    ):
        with pytest.raises(ValidationError):
            zanibal_individual_data_sample[
                "emailAddress1"
            ] = ContactSerializerV1.EMAIL_PLACEHOLDER

            serializer = ContactSerializerV1(data=zanibal_individual_data_sample)
            serializer.is_valid(raise_exception=True)

            attrs = serializer.validated_data
            serializer.validate(attrs)

    def test_validate_cellPhone(self, valid_phone_numbers):
        serializer = ContactSerializerV1()

        for phone_number in valid_phone_numbers:
            assert serializer.validate_cellPhone(phone_number[0]) == phone_number[1]

    def test_validate_homePhone(self, valid_phone_numbers):
        serializer = ContactSerializerV1()

        for phone_number in valid_phone_numbers:
            assert serializer.validate_homePhone(phone_number[0]) == phone_number[1]

    def test_validate_officePhone(self, valid_phone_numbers):
        serializer = ContactSerializerV1()

        for phone_number in valid_phone_numbers:
            assert serializer.validate_officePhone(phone_number[0]) == phone_number[1]

    def test_scramble_data(self, zanibal_individual_data_sample):
        settings.ZANIBAL_DATA_SCRAMBLE = True
        serializer = ContactSerializerV1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)

        attrs = serializer.validated_data
        attrs = serializer.validate(attrs)

        assert attrs["email_address"] != zanibal_individual_data_sample["emailAddress1"]
        assert attrs["cell_phone"] != zanibal_individual_data_sample["cellPhone"]
        assert attrs["first_name"] != zanibal_individual_data_sample["firstName"]
        assert attrs["last_name"] != zanibal_individual_data_sample["lastName"]


class TestAlternateContactSerializerV1:
    def test_validate_nextofKinPhone(self, valid_phone_numbers):
        serializer = AlternateContactSerializerV1()

        for phone_number in valid_phone_numbers:
            assert (
                serializer.validate_nextofKinPhone(phone_number[0]) == phone_number[1]
            )


class TestJuristicPersonMixinV1:

    # Class to instantiate abstract model
    class PersonSerializer(JuristicPersonSerializerV1):
        pass

    def test_validate_no_postal_address(self):

        serializer = self.PersonSerializer()

        address_info = {
            "residential_address": {
                "line_1": "123 Some Street\r\nSome City",
                "line_2": "Some City",
                "city": "Pretoria",
                "province": "Gauteng",
                "post_code": "0081",
            }
        }

        assert (
            serializer.validate(address_info)["postal_address"]
            == address_info["residential_address"]
        )

    def test_validate_taxIdNumber(self):
        serializer = self.PersonSerializer()
        assert serializer.validate_taxIdNumber("086/234/65/81") is "086/234/65/81"

    def test_validate_taxIdNumber_set_blank_if_no_tax_number(self):
        serializer = self.PersonSerializer()
        assert serializer.validate_taxIdNumber("0") is ""
        assert serializer.validate_taxIdNumber("N/A") is ""


class TestIndividualSerializerV1:

    individual_info = {
        "identifierType": "I",
        "identifier": "7703175014085",
        "nationality": "ZA",
    }

    def test_validate_birthDate(self):
        date = datetime.now()
        timestamp = int(date.timestamp()) * 1000

        serializer = IndividualSerializerV1()
        assert serializer.validate_birthDate(timestamp) == date.strftime("%Y-%m-%d")

    def test_generate_date_of_birth_from_id(self):
        serializer = IndividualSerializerV1()

        assert (
            serializer._generate_date_of_birth_from_id(self.individual_info)
            == datetime.strptime("770317", "%y%m%d").timestamp() * 1000
        )

    def test_generate_date_of_birth_from_drivers_license(self):
        serializer = IndividualSerializerV1()
        self.individual_info["identifierType"] = "R"

        assert (
            serializer._generate_date_of_birth_from_id(self.individual_info)
            == datetime.strptime("770317", "%y%m%d").timestamp() * 1000
        )

        self.individual_info["identifierType"] = "I"

    def test_generate_date_of_birth_from_id_no_info(self):
        serializer = IndividualSerializerV1()
        assert serializer._generate_date_of_birth_from_id({}) is None

    @pytest.mark.django_db
    def test_generate_identifier_type_mappings(self):
        mappings = IndividualSerializerV1._generate_identifier_type_mappings()
        assert len(mappings) == 3

        assert "R" in mappings
        assert "I" in mappings
        assert "P" in mappings

    @pytest.mark.django_db
    def test_get_identifier_type_mapping_driver(self):
        object_id = IndividualSerializerV1._get_identifier_type_mapping("R")
        assert IdentifierType.objects.get(id=object_id).type == "Driver's license"

    @pytest.mark.django_db
    def test_get_identifier_type_mapping_id(self):
        object_id = IndividualSerializerV1._get_identifier_type_mapping("I")
        assert IdentifierType.objects.get(id=object_id).type == "Identity document"

    @pytest.mark.django_db
    def test_get_identifier_type_mapping_passport(self):
        object_id = IndividualSerializerV1._get_identifier_type_mapping("P")
        assert IdentifierType.objects.get(id=object_id).type == "International passport"

    @pytest.mark.django_db
    def test_get_identifier_type_mapping_unknown_type_raises_exception(self):
        with pytest.raises(ValidationError):
            IndividualSerializerV1._get_identifier_type_mapping("XYZ")

    def test_pre_process_data_sets_birth_date(self, zanibal_individual_data_sample):
        serializer = IndividualSerializerV1()

        zanibal_individual_data_sample.pop("birthDate")
        assert "birthDate" in serializer._pre_process_data(
            zanibal_individual_data_sample
        )

    @pytest.mark.django_db
    def test_post_process_data_maps_identifier_type(
        self, zanibal_individual_data_sample
    ):
        serializer = IndividualSerializerV1(data=zanibal_individual_data_sample)

        serializer.is_valid(raise_exception=True)
        object_id = IndividualSerializerV1._get_identifier_type_mapping(
            zanibal_individual_data_sample["identifierType"]
        )
        assert (
            serializer.validated_data["identifier_type"]
            == IdentifierType.objects.get(id=object_id).id
        )

    @pytest.mark.django_db
    def test_post_process_data_sets_date_of_death_for_deceased_estates(
        self, zanibal_individual_data_sample
    ):
        test_prefixes = ["E/L", "Estate late"]
        orig_label = zanibal_individual_data_sample["label"]
        for prefix in test_prefixes:
            zanibal_individual_data_sample["label"] = f"{prefix} {orig_label}"

            serializer = IndividualSerializerV1(data=zanibal_individual_data_sample)
            serializer.is_valid(raise_exception=True)

            assert "date_of_death" in serializer.validated_data

    @pytest.mark.django_db
    def test_to_internal_value_sets_birthdate(self, zanibal_individual_data_sample):
        serializer = IndividualSerializerV1(data={})
        zanibal_individual_data_sample.pop("birthDate")
        assert "date_of_birth" in serializer.to_internal_value(
            zanibal_individual_data_sample
        )

    @pytest.mark.django_db
    def test_to_internal_value_maps_identifier_type(
        self, zanibal_individual_data_sample
    ):
        serializer = IndividualSerializerV1(data={})

        object_id = IndividualSerializerV1._get_identifier_type_mapping(
            zanibal_individual_data_sample["identifierType"]
        )
        assert (
            serializer.to_internal_value(zanibal_individual_data_sample)[
                "identifier_type"
            ]
            == object_id
        )


class TestClientSerializerVersion1:
    @pytest.mark.django_db
    def test_generate_client_group_mappings(self):
        mappings = ClientSerializerVersion1._generate_client_group_mappings()
        assert len(mappings) == 3

        assert "R" in mappings
        assert "P" in mappings
        assert "I" in mappings

    @pytest.mark.django_db
    def test_get_client_group_mapping(self):
        assert (
            "Regular"
            == ClientGroup.objects.get(
                id=ClientSerializerVersion1._get_client_group_mapping("R")
            ).name
        )

        assert (
            "Private"
            == ClientGroup.objects.get(
                id=ClientSerializerVersion1._get_client_group_mapping("P")
            ).name
        )

        assert (
            "Institutional"
            == ClientGroup.objects.get(
                id=ClientSerializerVersion1._get_client_group_mapping("I")
            ).name
        )

    @pytest.mark.django_db
    def test_get_client_group_mapping_invalid_raises_exception(self):
        with pytest.raises(ValidationError):
            ClientSerializerVersion1._get_client_group_mapping("invalid")

    def test_set_client_type_individual(self):

        serializer = ClientSerializerVersion1()

        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_company" in serializer.fields.keys()

        serializer.set_client_type({"partnerType": "INDIVIDUAL"})
        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_company" not in serializer.fields.keys()

    def test_set_client_type_company(self):

        serializer = ClientSerializerVersion1()

        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_company" in serializer.fields.keys()

        serializer.set_client_type({"partnerType": "ORGANIZATION"})
        assert "juristic_person_individual" not in serializer.fields.keys()
        assert "juristic_person_company" in serializer.fields.keys()

    def test_validate_exemption_code(self):

        serializer = ClientSerializerVersion1()
        assert serializer.validate_dWTExemptCd("64F(a)") == "64F(a)"

    def test_validate_exemption_code_convert_zero_to_blank(self):

        serializer = ClientSerializerVersion1()
        assert serializer.validate_dWTExemptCd("0") == ""
        assert serializer.validate_dWTExemptCd(0) == ""

    def test_validate_exemption_code_zanibal_default(self):

        serializer = ClientSerializerVersion1()
        assert serializer.validate_dWTExemptCd("824") == ""

    @pytest.mark.django_db
    def test_validate_individual_fix_dwt(self, zanibal_individual_data_sample):

        zanibal_individual_data_sample["dWTExemptCd"] = "123"
        zanibal_individual_data_sample["dWTOverridePerc"] = 0

        serializer = ClientSerializerVersion1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)
        attrs = serializer.validated_data

        assert attrs["dwt_exemption_code"] == ""
        assert attrs["dwt_percentage"] == 20

    @pytest.mark.django_db
    def test_validate_company_fix_dwt(self, zanibal_organization_data_sample):
        serializer = ClientSerializerVersion1(data=zanibal_organization_data_sample)
        serializer.is_valid(raise_exception=True)
        attrs = serializer.validated_data

        assert attrs["dwt_exemption_code"] == ""
        assert attrs["dwt_percentage"] == 0

    def test_get_channel_mapping_office(self):
        assert ClientSerializerVersion1._get_channel_mapping("OFFICE") == "E"

    def test_get_channel_mapping_web(self):
        assert ClientSerializerVersion1._get_channel_mapping("WEB") == "W"

    def test_get_channel_mapping_invalid_raises_exception(self):
        with pytest.raises(ValidationError):
            ClientSerializerVersion1._get_channel_mapping("invalid")

    @pytest.mark.django_db
    def test_post_process_data_maps_group_and_channel(self):

        data = {"client_group": "R", "channel": "OFFICE"}

        data = ClientSerializerVersion1()._post_process_data(data)

        assert data["client_group"] == ClientGroup.objects.get(name="Regular").id
        assert data["channel"] == "E"

    @pytest.mark.django_db
    def test_to_internal_maps_group_and_channel(self, zanibal_individual_data_sample):

        serializer = ClientSerializerVersion1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)

        assert (
            serializer.validated_data["client_group"]
            == ClientGroup.objects.get(name="Regular").id
        )
        assert serializer.validated_data["channel"] == "E"

    @pytest.mark.django_db
    def test_deserialization(self, zanibal_individual_data_sample):

        serializer = ClientSerializerVersion1(data=zanibal_individual_data_sample)

        serializer.is_valid(raise_exception=True)
        validated_data = serializer.validated_data

        # Do a few spot checks
        assert (
            validated_data["user"]["username"]
            == zanibal_individual_data_sample["portalUserName"]
        )
        assert (
            validated_data["juristic_person_individual"]["bank_account"]["bank_name"][
                "name"
            ]
            == zanibal_individual_data_sample["setttlementBankName"]
        )

from datetime import datetime

import pytest
from rest_framework.exceptions import ValidationError

from ....zanibal import utils
from ...models import Client, Individual
from ...api.serializers import (
    AccountDateFrameSerializerMixinV1,
    ClientSerializerVersion1,
    BankAccountSerializerV1,
    ContactSerializerV1,
    IndividualSerializerV1,
    JuristicPersonMixinV1,
    AddressSerializerMixinV1,
    ResidentialAddressSerializerV1,
    PostalAddressSerializerV1,
    NextOfKinSerializerV1,
    _validate_phone_number,
)


def test_validate_phone_number(valid_phone_numbers):
    for phone_number in valid_phone_numbers:
        assert _validate_phone_number(phone_number[0]) == phone_number[1]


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

    def test_validate_state_invalid_choice(self):
        with pytest.raises(ValidationError):
            serializer = self.AddressSerializerTest()
            serializer._validate_state("Nowhere")


class TestResidentialAddressSerializerV1:
    def test_validate_primaryCountry(self):
        serializer = ResidentialAddressSerializerV1()
        assert serializer.validate_primaryCountry("South Africa") == "ZA"
        assert serializer.validate_primaryCountry("south africa") == "ZA"

    @pytest.mark.django_db
    def test_to_internal_value_fixes_state(self, zanibal_individual_data_sample):
        zanibal_individual_data_sample["primaryState"] = "NORTH WEST"

        serializer = ResidentialAddressSerializerV1()
        assert (
            serializer.to_internal_value(zanibal_individual_data_sample)["province"]
            == "North West"
        )

    @pytest.mark.django_db
    def test_to_internal_value_ignores_no_state(self, zanibal_individual_data_sample):
        with pytest.raises(ValidationError):
            zanibal_individual_data_sample.pop("primaryState")

            serializer = ResidentialAddressSerializerV1()
            serializer.to_internal_value(zanibal_individual_data_sample)


class TestPostalAddressSerializerV1:
    def test_validate_secondaryCountry(self):
        serializer = PostalAddressSerializerV1()
        assert serializer.validate_secondaryCountry("South Africa") == "ZA"
        assert serializer.validate_secondaryCountry("south africa") == "ZA"

    @pytest.mark.django_db
    def test_to_internal_value_fixes_state(self, zanibal_individual_data_sample):

        zanibal_individual_data_sample["secondaryState"] = "NORTH WEST"
        serializer = PostalAddressSerializerV1()
        assert (
            serializer.to_internal_value(zanibal_individual_data_sample)["province"]
            == "North West"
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


class TestNextOfKinSerializerV1:
    def test_validate_nextofKinPhone(self, valid_phone_numbers):
        serializer = NextOfKinSerializerV1()

        for phone_number in valid_phone_numbers:
            assert (
                serializer.validate_nextofKinPhone(phone_number[0]) == phone_number[1]
            )


class TestJuristicPersonMixinV1:

    # Class to instantiate abstract model
    class PersonSerializer(JuristicPersonMixinV1):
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


class TestIndividualSerializerV1:

    individual_info = {
        "identifierType": Individual.IDENTIFIER_TYPE_CHOICES.I,
        "identifier": "7703175014085",
        "nationality": "ZA",
    }

    @pytest.mark.django_db
    def test_to_internal_value_sets_birthdate(self, zanibal_individual_data_sample):
        serializer = IndividualSerializerV1()

        date_of_birth = utils.get_date_string_from_zanibal_timestamp(zanibal_individual_data_sample["birthDate"])

        zanibal_individual_data_sample.pop("birthDate")
        assert (
            serializer.to_internal_value(zanibal_individual_data_sample)[
                "date_of_birth"
            ]
            == date_of_birth
        )

    def test_validate_birthDate(self):
        date = datetime.now()
        timestamp = int(date.timestamp()) * 1000

        serializer = IndividualSerializerV1()
        assert serializer.validate_birthDate(timestamp) == date.strftime("%Y-%m-%d")

    def test_generate_date_of_birth_from_id(self):
        serializer = IndividualSerializerV1()

        assert serializer._generate_date_of_birth_from_id(self.individual_info)[
            "birthDate"
        ] == datetime.strptime("770317", "%y%m%d").timestamp() * 1000

    def test_generate_date_of_birth_from_id_no_info(self):
        serializer = IndividualSerializerV1()

        assert "birthDate" not in serializer._generate_date_of_birth_from_id({})


class TestClientSerializerVersion1:
    def test_set_client_type_individual(self):

        serializer = ClientSerializerVersion1()

        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_organization" in serializer.fields.keys()

        serializer.set_client_type({"partnerType": Client.INDIVIDUAL})
        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_organization" not in serializer.fields.keys()

    def test_set_client_type_organization(self):

        serializer = ClientSerializerVersion1()

        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_organization" in serializer.fields.keys()

        serializer.set_client_type({"partnerType": Client.ORGANIZATION})
        assert "juristic_person_individual" not in serializer.fields.keys()
        assert "juristic_person_organization" in serializer.fields.keys()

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
    def test_validate_organization_fix_dwt(self, zanibal_individual_data_sample):

        zanibal_individual_data_sample["partnerType"] = "ORGANIZATION"
        zanibal_individual_data_sample["dWTExemptCd"] = "0"
        zanibal_individual_data_sample["dWTOverridePerc"] = 20

        serializer = ClientSerializerVersion1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)
        attrs = serializer.validated_data

        assert attrs["dwt_exemption_code"] == ""
        assert attrs["dwt_percentage"] == 0

    @pytest.mark.django_db
    def test_to_internal_value_sets_channel(self, zanibal_individual_data_sample):
        serializer = ClientSerializerVersion1()

        assert (
            serializer.to_internal_value(zanibal_individual_data_sample)["channel"]
            == "E"
        )

        zanibal_individual_data_sample["channel"] = "WEB"
        assert (
            serializer.to_internal_value(zanibal_individual_data_sample)["channel"]
            == "W"
        )

    @pytest.mark.django_db
    def test_to_internal_value_unknown_channel(self, zanibal_individual_data_sample):
        with pytest.raises(ValidationError):
            serializer = ClientSerializerVersion1()

            zanibal_individual_data_sample["channel"] = "xyz"
            serializer.to_internal_value(zanibal_individual_data_sample)["channel"]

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

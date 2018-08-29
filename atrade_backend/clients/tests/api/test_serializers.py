from datetime import datetime

import pytest
from rest_framework.exceptions import ValidationError

from ...models import Client, Individual
from ...api.serializers import (
    AccountDateFrameSerializerMixinV1,
    ClientSerializerVersion1,
    BankAccountSerializerV1,
    ContactSerializerV1,
    IndividualSerializerV1,
    JuristicPersonMixinV1,
    AddressSerializerMixinV1)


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

    def test_validate_primaryCountry(self):

        serializer = self.AddressSerializerTest()
        assert serializer._validate_country("South Africa") == "ZA"
        assert serializer._validate_country("south africa") == "ZA"

    def test_validate_primaryState(self):
        serializer = self.AddressSerializerTest()
        assert serializer._validate_state("NORTH WEST") == "North West"

    def test_validate_primaryState_invalid_choice(self):
        with pytest.raises(ValidationError):
            serializer = self.AddressSerializerTest()
            serializer._validate_state("Nowhere")


class ResidentialAddressSerializerV1:
    def test_to_internal_value_fixes_state(self):

        data = {
            "primaryState": "NORTH WEST",
        }

        serializer = self.ResidentialAddressSerializerV1()
        assert serializer.to_internal_value(data)["primaryState"] == "North West"


class PostalAddressSerializerV1:
    def test_to_internal_value_fixes_state(self):

        data = {
            "secondaryState": "NORTH WEST",
        }

        serializer = self.PostalAddressSerializerV1()
        assert serializer.to_internal_value(data)["secondaryState"] == "North West"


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

    def test_validate_phone_number(self, zanibal_individual_data_sample):
        serializer = ContactSerializerV1()

        assert serializer.validate_cellPhone("0831234567") == "+27 83 123 4567"
        assert serializer.validate_cellPhone("(012)1234567") == "+27 12 123 4567"
        assert serializer.validate_cellPhone("+1 555 1234567") == "+1 555-123-4567"

        assert serializer.validate_cellPhone("") == ""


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

        assert serializer.to_internal_value(zanibal_individual_data_sample)[
                   "date_of_birth"
               ] == datetime.strptime("770317", "%y%m%d").strftime("%Y-%m-%d")

    def test_validate_birthDate(self):
        date = datetime.now()
        timestamp = int(date.timestamp()) * 1000

        serializer = IndividualSerializerV1()
        assert serializer.validate_birthDate(timestamp) == date.strftime("%Y-%m-%d")

    def _generate_date_of_birth_from_id(self):
        serializer = IndividualSerializerV1()

        assert serializer._generate_date_of_birth_from_id(self.individual_info)[
            "date_of_birth"
        ] == datetime.strptime("770317", "%y%m%d")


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

        assert serializer.to_internal_value(zanibal_individual_data_sample)["channel"] == "E"

        zanibal_individual_data_sample["channel"] = "WEB"
        assert serializer.to_internal_value(zanibal_individual_data_sample)["channel"] == "W"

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

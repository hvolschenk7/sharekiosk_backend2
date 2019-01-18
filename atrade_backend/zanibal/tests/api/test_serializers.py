import random
from datetime import datetime

import pytest
from django.db import models
from django.conf import settings
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from atrade_backend.clients.models import Client, IdentifierType
from atrade_backend.clients.tests.factories import (
    BankFactory,
    IndividualFactory,
    CompanyFactory,
    TrustFactory,
)
from atrade_backend.zanibal.tests.api.conftest import (
    zanibal_individual_data_sample,
    zanibal_organization_data_sample,
)
from ...api.serializers import (
    ClientMigrationSerializerV1,
    BankAccountMigrationSerializerV1,
    ContactMigrationSerializerV1,
    IndividualMigrationSerializerV1,
    JuristicPersonMigrationSerializerV1,
    ResidentialAddressMigrationSerializerV1,
    PostalAddressMigrationSerializerV1,
    CompanyMigrationSerializerV1,
    TrustMigrationSerializerV1,
    AddressMigrationSerializerMixinV1,
    BankMigrationSerializerV1,
    NoNoneFieldsModelSerializer,
    _get_organization_contact,
    DEFAULT_NONE,
    UserMigrationSerializerV1,
)
from ....core.api.serializers import NestingSerializer


def test_get_organization_contact_sets_first_and_last_name(
    zanibal_organization_data_sample
):
    serializer = CompanyMigrationSerializerV1(data=zanibal_organization_data_sample)

    # Simulate NestingSerializer's 'to_internal_value' which would have run by this point
    data = NestingSerializer.nest_json_data(
        serializer, zanibal_organization_data_sample
    )

    processed_data = _get_organization_contact(serializer, data)

    assert processed_data["contact"]["first_name"] == "Jane"
    assert processed_data["contact"]["last_name"] == "Doe"


def test_get_organization_contact_handles_long_names(zanibal_organization_data_sample):
    serializer = CompanyMigrationSerializerV1(data=zanibal_organization_data_sample)
    zanibal_organization_data_sample["nexofKin"] = "John van der Meer"

    # Simulate NestingSerializer's 'to_internal_value' which would have run by this point
    data = NestingSerializer.nest_json_data(
        serializer, zanibal_organization_data_sample
    )

    processed_data = _get_organization_contact(serializer, data)

    assert processed_data["contact"]["first_name"] == "John"
    assert processed_data["contact"]["last_name"] == "van der Meer"


def test_get_organization_contact_defaults_contact(zanibal_organization_data_sample):

    zanibal_organization_data_sample.pop("nexofKin")
    serializer = CompanyMigrationSerializerV1(data=zanibal_organization_data_sample)

    # Simulate NestingSerializer's 'to_internal_value' which would have run by this point
    data = NestingSerializer.nest_json_data(
        serializer, zanibal_organization_data_sample
    )

    processed_data = _get_organization_contact(serializer, data)

    assert processed_data["contact"]["first_name"] == DEFAULT_NONE
    assert processed_data["contact"]["last_name"] == DEFAULT_NONE


class DummyModel(models.Model):
    field_1 = models.CharField(max_length=1)

    field_2 = models.CharField(max_length=1)

    class Meta:
        managed = False  # Don't try to run migrations for this model during testing.


class DummySerializer(NoNoneFieldsModelSerializer):
    field_1 = serializers.CharField()
    field_2 = serializers.CharField()

    class Meta:
        model = DummyModel
        fields = "__all__"


class TestNoNoneFieldsModelSerializer:
    def test_to_representation_removes_fields_that_are_none(self):
        serializer = DummySerializer()
        data = serializer.to_representation(
            DummyModel(field_1=None, field_2="test_123")
        )

        assert len(data) == 1
        assert "field_2" in data


class TestUserMigrationSerializerV1:
    def test_scramble_data(self, zanibal_user_data_sample):
        settings.ZANIBAL_DATA_SCRAMBLE = True
        serializer = UserMigrationSerializerV1(data=zanibal_user_data_sample)
        serializer.is_valid(raise_exception=True)

        attrs = serializer.validated_data
        attrs = serializer.validate(attrs)

        assert attrs["email"] != zanibal_user_data_sample["emailAddress1"]


class TestBankMigrationSerializerV1:
    def test_validate_name(self):
        bank = BankFactory.build()
        serializer = BankMigrationSerializerV1()

        assert serializer.validate_name(bank.name)

    def test_validate_name_unknown_raises_exception(self):
        with pytest.raises(ValidationError):
            serializer = BankMigrationSerializerV1()

            serializer.validate_name("Unknown")

    def test_validate_name_auto_suffix(self):
        serializer = BankMigrationSerializerV1()
        assert serializer.validate_name("Capitec") == "Capitec Bank"

    def test_validate_name_firstrand(self):
        serializer = BankMigrationSerializerV1()
        assert serializer.validate_name("Firstrand Bank") == "FNB"
        assert serializer.validate_name("first national bank") == "FNB"

    def test_validate_name_rmb(self):
        serializer = BankMigrationSerializerV1()
        assert serializer.validate_name("rmb") == "RMB Private Bank"

    def test_validate_name_others(self):
        serializer = BankMigrationSerializerV1()
        assert serializer.validate_name("others banks") == "Other"


class TestBankAccountMigrationSerializerV1:
    def test_validate_sets_account_holder_from_label(
        self, zanibal_individual_data_sample
    ):
        serializer = BankAccountMigrationSerializerV1(
            data=zanibal_individual_data_sample
        )
        serializer.is_valid(raise_exception=True)

        attrs = serializer.validated_data
        del attrs["account_holder"]

        attrs = serializer.validate(attrs)

        assert attrs["account_holder"] == "JOHN D DOE"

    def test_validate_sets_account_holder_from_names(
        self, zanibal_individual_data_sample
    ):
        del zanibal_individual_data_sample["label"]
        serializer = BankAccountMigrationSerializerV1(
            data=zanibal_individual_data_sample
        )
        serializer.is_valid(raise_exception=True)

        attrs = serializer.validated_data
        del attrs["account_holder"]

        attrs = serializer.validate(attrs)

        assert attrs["account_holder"] == "John Doe"


class TestAddressMigrationSerializerMixinV1:
    @pytest.mark.parametrize(
        "address_serializer",
        [ResidentialAddressMigrationSerializerV1, PostalAddressMigrationSerializerV1],
    )
    def test_validate_country(self, address_serializer):

        serializer = address_serializer()
        assert serializer.validate_country("South Africa") == "ZA"
        assert serializer.validate_country("south africa") == "ZA"

    @pytest.mark.parametrize(
        "address_serializer",
        [ResidentialAddressMigrationSerializerV1, PostalAddressMigrationSerializerV1],
    )
    def test_validate_state(self, address_serializer):
        serializer = address_serializer()
        assert serializer.validate_province("NORTH WEST") == "North West"

    @pytest.mark.parametrize(
        "address_serializer",
        [ResidentialAddressMigrationSerializerV1, PostalAddressMigrationSerializerV1],
    )
    def test_validate_state_invalid_choice_raises_exception(self, address_serializer):
        with pytest.raises(ValidationError):
            serializer = address_serializer()
            serializer.validate_province("Nowhere")


class TestContactMigrationSerializerV1:
    def test_validate_secondary_email_address(self, zanibal_individual_data_sample):
        zanibal_individual_data_sample["emailAddress2"] = "test_email@nowhere.com"
        zanibal_individual_data_sample["emailAddress1"] = random.choice(
            ContactMigrationSerializerV1.EMAIL_PLACEHOLDERS
        )

        serializer = ContactMigrationSerializerV1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)

        attrs = serializer.validated_data
        attrs = serializer.validate(attrs)

        assert attrs["email_address"] == "test_email@nowhere.com"

    def test_validate_secondary_email_address_no_fallback(
        self, zanibal_individual_data_sample
    ):
        with pytest.raises(ValidationError):
            zanibal_individual_data_sample["emailAddress1"] = random.choice(
                ContactMigrationSerializerV1.EMAIL_PLACEHOLDERS
            )

            serializer = ContactMigrationSerializerV1(
                data=zanibal_individual_data_sample
            )
            serializer.is_valid(raise_exception=True)

            attrs = serializer.validated_data
            serializer.validate(attrs)

    def test_scramble_data(self, zanibal_individual_data_sample):
        zanibal_individual_data_sample["emailAddress2"] = "test_email@nowhere.com"
        settings.ZANIBAL_DATA_SCRAMBLE = True
        serializer = ContactMigrationSerializerV1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)

        attrs = serializer.validated_data
        attrs = serializer.validate(attrs)

        assert attrs["email_address"] != zanibal_individual_data_sample["emailAddress1"]
        assert attrs["cell_phone"] != zanibal_individual_data_sample["cellPhone"]
        assert attrs["first_name"] != zanibal_individual_data_sample["firstName"]
        assert attrs["last_name"] != zanibal_individual_data_sample["lastName"]


class TestJuristicPersonMigrationSerializerV1:
    @pytest.mark.parametrize(
        "juristic_person_serializer",
        [
            IndividualMigrationSerializerV1,
            CompanyMigrationSerializerV1,
            TrustMigrationSerializerV1,
        ],
    )
    def test_validate_tax_number(self, juristic_person_serializer):
        serializer = juristic_person_serializer()
        assert serializer.validate_tax_number("086/234/65/81") is "086/234/65/81"

    @pytest.mark.parametrize(
        "juristic_person_serializer",
        [
            IndividualMigrationSerializerV1,
            CompanyMigrationSerializerV1,
            TrustMigrationSerializerV1,
        ],
    )
    def test_validate_tax_number_set_blank_if_no_tax_number(
        self, juristic_person_serializer
    ):
        serializer = juristic_person_serializer()
        assert serializer.validate_tax_number("0") is ""
        assert serializer.validate_tax_number("N/A") is ""

    def test_to_internal_value_copies_residential_address_to_postal_address_if_required_individual(
        self, zanibal_individual_data_sample
    ):
        serializer = IndividualMigrationSerializerV1()

        ret = serializer.to_internal_value(zanibal_individual_data_sample)

        assert ret["postal_address"] == ret["residential_address"]

    def test_to_internal_value_copies_residential_address_to_postal_address_if_required_company(
        self, zanibal_organization_data_sample
    ):
        serializer = CompanyMigrationSerializerV1()
        del zanibal_organization_data_sample["secondaryAddress1"]
        del zanibal_organization_data_sample["secondaryCity"]
        del zanibal_organization_data_sample["secondaryCountry"]
        del zanibal_organization_data_sample["secondaryPostCode"]
        del zanibal_organization_data_sample["secondaryState"]

        ret = serializer.to_internal_value(zanibal_organization_data_sample)

        assert ret["postal_address"] == ret["residential_address"]

    @pytest.mark.parametrize(
        "juristic_person_serializer",
        [
            IndividualMigrationSerializerV1,
            CompanyMigrationSerializerV1,
            TrustMigrationSerializerV1,
        ],
    )
    def test_to_internal_value_sets_address_country_to_country_of_domicile_if_required(
        self, juristic_person_serializer
    ):
        serializer = juristic_person_serializer()

        address_info = {
            "country_of_domicile": "ZA",
            "residential_address": {
                "line_1": "123 Some Street\r\nSome City",
                "line_2": "Some City",
                "city": "Pretoria",
                "province": "Gauteng",
                "post_code": "0081",
            },
        }

        assert (
            serializer.to_internal_value(address_info)["residential_address"]["country"]
            == address_info["country_of_domicile"]
        )


class TestIndividualMigrationSerializerV1:

    individual_info = {
        "identifierType": "I",
        "identifier": "7703175014085",
        "nationality": "ZA",
    }

    def test_generate_date_of_birth_from_id(self):
        serializer = IndividualMigrationSerializerV1()

        assert (
            serializer._generate_date_of_birth_from_id(self.individual_info)
            == datetime.strptime("770317", "%y%m%d").timestamp() * 1000
        )

    def test_generate_date_of_birth_from_drivers_license(self):
        serializer = IndividualMigrationSerializerV1()
        self.individual_info["identifierType"] = "R"

        assert (
            serializer._generate_date_of_birth_from_id(self.individual_info)
            == datetime.strptime("770317", "%y%m%d").timestamp() * 1000
        )

        self.individual_info["identifierType"] = "I"

    def test_generate_date_of_birth_from_id_no_info(self):
        serializer = IndividualMigrationSerializerV1()
        assert serializer._generate_date_of_birth_from_id({}) is None

    def test_to_internal_value_sets_birth_date(self, zanibal_individual_data_sample):
        zanibal_individual_data_sample.pop("birthDate")
        serializer = IndividualMigrationSerializerV1()

        assert "date_of_birth" in serializer.to_internal_value(
            zanibal_individual_data_sample
        )

    def test_to_internal_value_sets_date_of_death_for_deceased_estates(
        self, zanibal_individual_data_sample
    ):
        test_prefixes = ["E/L", "Estate late"]
        orig_label = zanibal_individual_data_sample["label"]
        for prefix in test_prefixes:
            zanibal_individual_data_sample["label"] = f"{prefix} {orig_label}"

            serializer = IndividualMigrationSerializerV1(
                data=zanibal_individual_data_sample
            )
            serializer.is_valid(raise_exception=True)

            assert "date_of_death" in serializer.validated_data

    def test_to_representation_maps_identifier_type(self):
        serializer = IndividualMigrationSerializerV1()
        individual = IndividualFactory.build(
            identifier_type=IdentifierType.objects.get(type="Identity document")
        )

        assert serializer.to_representation(individual)["identifierType"] == "I"

    def test_to_representation_set_label_for_estate_lates(self):
        individual = IndividualFactory.build(date_of_death=timezone.now())
        serializer = IndividualMigrationSerializerV1(individual)
        data = serializer.to_representation(individual)

        assert "Estate Late" in data["label"]


class TestCompanyMigrationSerializerV1:
    def test_to_internal_value_sets_missing_contact_details(
        self, zanibal_organization_data_sample
    ):
        serializer = CompanyMigrationSerializerV1(data=zanibal_organization_data_sample)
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
        serializer = CompanyMigrationSerializerV1(data=zanibal_organization_data_sample)
        serializer.is_valid(raise_exception=True)

        assert (
            serializer.validated_data["name"]
            != zanibal_organization_data_sample["label"]
        )


class TestTrustMigrationSerializerV1:
    def test_to_internal_value_sets_missing_contact_details(
        self, zanibal_organization_data_sample
    ):
        zanibal_organization_data_sample["label"] += " Trust"

        serializer = TrustMigrationSerializerV1(data=zanibal_organization_data_sample)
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
        serializer = CompanyMigrationSerializerV1(data=zanibal_organization_data_sample)
        serializer.is_valid(raise_exception=True)

        assert (
            serializer.validated_data["name"]
            != zanibal_organization_data_sample["label"]
        )


class TestClientMigrationSerializerV1:
    def test_validate_exemption_code(self):

        serializer = ClientMigrationSerializerV1()
        assert serializer.validate_dWTExemptCd("64F(a)") == "64F(a)"

    def test_validate_exemption_code_convert_zero_to_blank(self):

        serializer = ClientMigrationSerializerV1()
        assert serializer.validate_dWTExemptCd("0") == ""
        assert serializer.validate_dWTExemptCd(0) == ""

    def test_validate_exemption_code_zanibal_default(self):

        serializer = ClientMigrationSerializerV1()
        assert serializer.validate_dWTExemptCd("824") == ""

    def test_validate_individual_fix_dwt(self, zanibal_individual_data_sample):

        zanibal_individual_data_sample["dWTExemptCd"] = "123"
        zanibal_individual_data_sample["dWTOverridePerc"] = 0

        serializer = ClientMigrationSerializerV1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)
        attrs = serializer.validated_data

        assert attrs["dwt_exemption_code"] == ""
        assert attrs["dwt_percentage"] == 20

    def test_validate_company_fix_dwt(self, zanibal_organization_data_sample):
        serializer = ClientMigrationSerializerV1(data=zanibal_organization_data_sample)
        serializer.is_valid(raise_exception=True)
        attrs = serializer.validated_data

        assert attrs["dwt_exemption_code"] == ""
        assert attrs["dwt_percentage"] == 0

    def test_deserialization(self, zanibal_individual_data_sample):

        serializer = ClientMigrationSerializerV1(data=zanibal_individual_data_sample)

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

    def test_idempotency_of_conversion_between_zanibal_and_internal_formats(
        self, zanibal_individual_data_sample
    ):
        # Use sample Zanibal REST API data to create a new client instance
        serializer = ClientMigrationSerializerV1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        db_client = Client.objects.get(zanibal_id=zanibal_individual_data_sample["id"])

        # Serialize the newly created client instance to JSON again.
        serializer = ClientMigrationSerializerV1(instance=db_client)
        ret = serializer.to_representation(serializer.instance)

        # These fields will never match: passwords are now encrypted, labels are based on 'get_full_name', and
        # phone numbers will have been converted to international format.
        exclude = ["portalPassword", "label", "nextofKinPhone"]

        # Make sure fields are identical
        fields_to_compare = set(zanibal_individual_data_sample.keys()).intersection(
            set(ret.keys())
        ) - set(exclude)

        for key in fields_to_compare:
            if key == "uuid":
                continue  # Skip as we are using the test data structure to create a new record
            assert zanibal_individual_data_sample[key] == ret[key]

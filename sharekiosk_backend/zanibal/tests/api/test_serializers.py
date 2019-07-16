import random
from datetime import datetime, date
from unittest import mock

import pytest
from django.conf import settings
from django.contrib import auth
from rest_framework.exceptions import ValidationError

from sharekiosk_backend.clients.models import Client, IdentifierType
from sharekiosk_backend.clients.tests.factories import IndividualFactory
from sharekiosk_backend.zanibal.utils import (
    get_date_from_zanibal_timestamp,
    get_zanibal_timestamp_from_date,
)
from ...api.serializers import (
    ClientMigrationSerializerV1,
    BankAccountMigrationSerializerV1,
    ContactMigrationSerializerV1,
    IndividualMigrationSerializerV1,
    ResidentialAddressMigrationSerializerV1,
    PostalAddressMigrationSerializerV1,
    CompanyMigrationSerializerV1,
    TrustMigrationSerializerV1,
    BankMigrationSerializerV1,
    UserMigrationSerializerV1,
)


class TestUserMigrationSerializerV1:
    def test_to_internal_value_scrambles_data(self, zanibal_user_data_sample):
        settings.ZANIBAL_DATA_SCRAMBLE = True
        serializer = UserMigrationSerializerV1()
        internal_data = serializer.to_internal_value(zanibal_user_data_sample)

        assert internal_data["email"] != zanibal_user_data_sample["emailAddress1"]


class TestBankMigrationSerializerV1:
    def test_to_internal_value_pre_name_unknown_raises_exception(self):
        with pytest.raises(ValidationError):
            serializer = BankMigrationSerializerV1()

            serializer._to_internal_value_pre({"name": "Unknown"})

    def test_to_internal_value_pre_name_auto_suffix(self, bank_fixtures):
        serializer = BankMigrationSerializerV1()
        assert serializer._to_internal_value_pre({"name": "CAPITEC"}) == {
            "name": "Capitec Bank"
        }

    def test_to_internal_value_pre_name_firstrand(self, bank_fixtures):
        serializer = BankMigrationSerializerV1()
        assert serializer._to_internal_value_pre({"name": "Firstrand Bank"}) == {
            "name": "FNB"
        }
        assert serializer._to_internal_value_pre({"name": "first national bank"}) == {
            "name": "FNB"
        }

    def test_to_internal_value_pre_name_rmb(self, bank_fixtures):
        serializer = BankMigrationSerializerV1()
        assert serializer._to_internal_value_pre({"name": "rmb"}) == {
            "name": "RMB Private Bank"
        }

    def test_to_internal_value_pre_name_others(self, bank_fixtures):
        serializer = BankMigrationSerializerV1()
        assert serializer._to_internal_value_pre({"name": "others banks"}) == {
            "name": "Other"
        }


class TestBankAccountMigrationSerializerV1:
    def test_to_internal_value_pre_sets_account_holder_from_label(
        self, zanibal_individual_data_sample, bank_fixtures
    ):
        del zanibal_individual_data_sample["setttlementBankAccountName"]

        serializer = BankAccountMigrationSerializerV1()
        ret = serializer._to_internal_value_pre(zanibal_individual_data_sample)

        assert ret["account_holder"] == "WEIRD DANIEL UNUSUAL"

    def test_to_internal_value_pre_sets_account_holder_from_names(
        self, zanibal_individual_data_sample, bank_fixtures
    ):
        del zanibal_individual_data_sample["setttlementBankAccountName"]
        del zanibal_individual_data_sample["label"]

        serializer = BankAccountMigrationSerializerV1()
        ret = serializer._to_internal_value_pre(zanibal_individual_data_sample)

        assert ret["account_holder"] == "Weirdname Unusualsurname"


class TestAddressMigrationSerializerMixinV1:
    @pytest.mark.parametrize(
        "address_serializer",
        [ResidentialAddressMigrationSerializerV1, PostalAddressMigrationSerializerV1],
    )
    def test_to_internal_value_pre_fixes_province_capitalization(
        self, address_serializer
    ):
        address_data = {
            "primaryAddress1": "123 Some Street\r\nSome City",
            "primaryAddress2": "Some City",
            "primaryCity": "Pretoria",
            "primaryCountry": "ZA",
            "primaryPostCode": "0081",
            "primaryState": "NORTH WEST",
            "secondaryAddress1": "123 W 12th Street, 33L",
            "secondaryCity": "New York",
            "secondaryCountry": "US",
            "secondaryPostCode": "10016",
            "secondaryState": "NORTH WEST",
        }

        serializer = address_serializer()
        ret = serializer._to_internal_value_pre(address_data)

        assert ret["province"] == "North West"

    @pytest.mark.parametrize(
        "address_serializer",
        [ResidentialAddressMigrationSerializerV1, PostalAddressMigrationSerializerV1],
    )
    def test_to_internal_value_pre_fixes_province_name(self, address_serializer):
        address_data = {
            "primaryAddress1": "123 Some Street\r\nSome City",
            "primaryAddress2": "Some City",
            "primaryCity": "Pretoria",
            "primaryCountry": "ZA",
            "primaryPostCode": "0081",
            "primaryState": "kwazulu natal",
            "secondaryAddress1": "123 W 12th Street, 33L",
            "secondaryCity": "New York",
            "secondaryCountry": "US",
            "secondaryPostCode": "10016",
            "secondaryState": "kwazulu natal",
        }

        serializer = address_serializer()
        ret = serializer._to_internal_value_pre(address_data)

        assert ret["province"] == "KwaZulu-Natal"

    @pytest.mark.parametrize(
        "address_serializer",
        [ResidentialAddressMigrationSerializerV1, PostalAddressMigrationSerializerV1],
    )
    def test_to_internal_value_pre_state_invalid_choice_raises_exception(
        self, address_serializer
    ):
        with pytest.raises(ValidationError):
            address_data = {
                "primaryAddress1": "123 Some Street\r\nSome City",
                "primaryAddress2": "Some City",
                "primaryCity": "Pretoria",
                "primaryCountry": "ZA",
                "primaryPostCode": "0081",
                "primaryState": "Gateng",
                "secondaryAddress1": "123 W 12th Street, 33L",
                "secondaryCity": "New York",
                "secondaryCountry": "US",
                "secondaryPostCode": "10016",
                "secondaryState": "NORTH WST",
            }

            serializer = address_serializer()
            serializer._to_internal_value_pre(address_data)

    @pytest.mark.parametrize(
        "address_serializer",
        [ResidentialAddressMigrationSerializerV1, PostalAddressMigrationSerializerV1],
    )
    def test_apply_province_fixes_fixes_province_names(self, address_serializer):
        serializer = address_serializer()
        assert serializer._apply_province_name_fixes("kwazulu natal") == "KwaZulu-Natal"
        assert (
            serializer._apply_province_name_fixes("kwa-zulu natal") == "KwaZulu-Natal"
        )
        assert serializer._apply_province_name_fixes("natal") == "KwaZulu-Natal"
        assert serializer._apply_province_name_fixes("kwazulunatal") == "KwaZulu-Natal"
        assert serializer._apply_province_name_fixes("KwaZulu Natal") == "KwaZulu-Natal"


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

    def test_to_internal_value_pre_scrambles_data(self, zanibal_individual_data_sample):
        zanibal_individual_data_sample["emailAddress2"] = "test_email@nowhere.com"
        settings.ZANIBAL_DATA_SCRAMBLE = True
        serializer = ContactMigrationSerializerV1()

        internal_data = serializer.to_internal_value(
            data=zanibal_individual_data_sample
        )

        assert (
            internal_data["email_address"]
            != zanibal_individual_data_sample["emailAddress1"]
        )
        assert (
            internal_data["cell_phone"] != zanibal_individual_data_sample["cellPhone"]
        )
        assert (
            internal_data["first_name"] != zanibal_individual_data_sample["firstName"]
        )
        assert internal_data["last_name"] != zanibal_individual_data_sample["lastName"]

        serializer = ContactMigrationSerializerV1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)
        assert (
            serializer.validated_data["email_address"]
            != zanibal_individual_data_sample["emailAddress1"]
        )
        assert (
            serializer.validated_data["cell_phone"]
            != zanibal_individual_data_sample["cellPhone"]
        )
        assert (
            serializer.validated_data["first_name"]
            != zanibal_individual_data_sample["firstName"]
        )
        assert (
            serializer.validated_data["last_name"]
            != zanibal_individual_data_sample["lastName"]
        )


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
        assert serializer.validate_tax_number("086/234/65/81") == "086/234/65/81"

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
        assert serializer.validate_tax_number("0") == ""
        assert serializer.validate_tax_number("N/A") == ""
        assert serializer.validate_tax_number("no tax") == ""
        assert serializer.validate_tax_number("not registered") == ""
        assert serializer.validate_tax_number("none available") == ""

    def test_to_internal_value_copies_residential_address_to_postal_address_if_required_individual(
        self, zanibal_individual_data_sample, bank_fixtures, identifier_type_fixtures
    ):
        serializer = IndividualMigrationSerializerV1()

        ret = serializer.to_internal_value(zanibal_individual_data_sample)

        assert ret["postal_address"] == ret["residential_address"]

    def test_to_internal_value_copies_residential_address_to_postal_address_if_required_company(
        self, zanibal_organization_data_sample, bank_fixtures
    ):
        serializer = CompanyMigrationSerializerV1()
        del zanibal_organization_data_sample["secondaryAddress1"]
        del zanibal_organization_data_sample["secondaryCity"]
        del zanibal_organization_data_sample["secondaryCountry"]
        del zanibal_organization_data_sample["secondaryPostCode"]
        del zanibal_organization_data_sample["secondaryState"]

        ret = serializer.to_internal_value(zanibal_organization_data_sample)

        assert ret["postal_address"] == ret["residential_address"]

    def test_to_internal_value_sets_address_country_to_country_of_domicile_if_required_individual(
        self, zanibal_individual_data_sample, bank_fixtures, identifier_type_fixtures
    ):
        del zanibal_individual_data_sample["primaryCountry"]

        serializer = IndividualMigrationSerializerV1()
        data = serializer.to_internal_value(zanibal_individual_data_sample)

        assert data["residential_address"]["country"] == "ZA"

    def test_to_internal_value_sets_address_country_to_country_of_domicile_if_required_company(
        self, zanibal_organization_data_sample, bank_fixtures
    ):
        del zanibal_organization_data_sample["primaryCountry"]

        serializer = CompanyMigrationSerializerV1()
        data = serializer.to_internal_value(zanibal_organization_data_sample)

        assert data["residential_address"]["country"] == "US"

    def test_to_internal_value_no_bank_details_raises_validation_error(
        self, zanibal_organization_data_sample, bank_fixtures
    ):
        with pytest.raises(ValidationError):
            zanibal_organization_data_sample = {
                k: v
                for k, v in zanibal_organization_data_sample.items()
                if not k.startswith("setttlementBank")
            }

            serializer = CompanyMigrationSerializerV1()
            serializer.to_internal_value(zanibal_organization_data_sample)


class TestIndividualMigrationSerializerV1:

    individual_info = {
        "identifier_type": "I",
        "identifier": "7703175014085",
        "nationality": "ZA",
    }

    def test_generate_date_of_birth_from_id(self):
        serializer = IndividualMigrationSerializerV1()

        dob = serializer._generate_date_of_birth_from_id(self.individual_info)
        assert dob == datetime.strptime("770317", "%y%m%d").date()

    def test_generate_date_of_birth_from_drivers_license(self):
        serializer = IndividualMigrationSerializerV1()
        self.individual_info["identifierType"] = "R"

        dob = serializer._generate_date_of_birth_from_id(self.individual_info)
        assert dob == datetime.strptime("770317", "%y%m%d").date()

        self.individual_info["identifierType"] = "I"

    def test_generate_date_of_birth_from_id_no_info(self):
        serializer = IndividualMigrationSerializerV1()
        assert serializer._generate_date_of_birth_from_id({}) is None

    def test_to_internal_value_pre_sets_birth_date(
        self, zanibal_individual_data_sample, bank_fixtures, identifier_type_fixtures
    ):
        zanibal_individual_data_sample.pop("birthDate")
        serializer = IndividualMigrationSerializerV1()

        assert "date_of_birth" in serializer._to_internal_value_pre(
            zanibal_individual_data_sample
        )

    def test_to_internal_value_pre_converts_zanibal_timestamp_to_date(
        self, zanibal_individual_data_sample, bank_fixtures, identifier_type_fixtures
    ):
        serializer = IndividualMigrationSerializerV1()

        dob = serializer._to_internal_value_pre(zanibal_individual_data_sample)[
            "date_of_birth"
        ]
        assert isinstance(dob, date)

        assert dob == get_date_from_zanibal_timestamp(
            zanibal_individual_data_sample["birthDate"]
        )

    def test_to_internal_value_pre_sets_date_of_death_for_deceased_estates(
        self, zanibal_individual_data_sample, bank_fixtures, identifier_type_fixtures
    ):
        test_prefixes = ["E/L", "Estate late"]
        orig_label = zanibal_individual_data_sample["label"]

        serializer = IndividualMigrationSerializerV1()
        for prefix in test_prefixes:
            zanibal_individual_data_sample["label"] = f"{prefix} {orig_label}"

            ret = serializer._to_internal_value_pre(zanibal_individual_data_sample)
            assert "date_of_death" in ret

    def test_to_representation_converts_date_to_zanibal_timestamp(
        self, identifier_type_fixtures
    ):
        serializer = IndividualMigrationSerializerV1()
        individual = IndividualFactory.build()

        dob_timestamp = serializer.to_representation(individual)["birthDate"]

        assert type(dob_timestamp) == int
        assert dob_timestamp == get_zanibal_timestamp_from_date(
            individual.date_of_birth
        )

    def test_to_representation_maps_identifier_type(self, identifier_type_fixtures):
        serializer = IndividualMigrationSerializerV1()
        individual = IndividualFactory.build(
            identifier_type=IdentifierType.objects.get(type="Identity document")
        )

        assert serializer.to_representation(individual)["identifierType"] == "I"


class TestCompanyMigrationSerializerV1:
    def test_to_internal_value_pre_defaults_tax_year_end(
        self, zanibal_organization_data_sample, bank_fixtures
    ):
        serializer = CompanyMigrationSerializerV1()

        ret = serializer._to_internal_value_pre(zanibal_organization_data_sample)

        assert ret["tax_year_end"] == "0228"

    def test_to_internal_value_pre_sets_main_contact_details(
        self, zanibal_organization_data_sample, bank_fixtures
    ):
        serializer = CompanyMigrationSerializerV1()

        ret = serializer._to_internal_value_pre(zanibal_organization_data_sample)

        assert all(
            field in ret["contact"]
            for field in ["first_name", "last_name", "cell_phone", "email_address"]
        )

    def test_to_internal_value_scrambles_data(
        self, zanibal_organization_data_sample, bank_fixtures
    ):
        settings.ZANIBAL_DATA_SCRAMBLE = True
        serializer = CompanyMigrationSerializerV1()

        ret = serializer.to_internal_value(zanibal_organization_data_sample)

        assert ret["name"] != zanibal_organization_data_sample["label"]


class TestTrustMigrationSerializerV1:
    def test_scramble_data(self, zanibal_organization_data_sample, bank_fixtures):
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

    def test_validate_individual_leaves_existing_dwt_combination_as_is(
        self,
        zanibal_individual_data_sample,
        bank_fixtures,
        identifier_type_fixtures,
        client_group_fixtures,
    ):

        zanibal_individual_data_sample["dWTExemptCd"] = "123"
        zanibal_individual_data_sample["dWTOverridePerc"] = 10

        serializer = ClientMigrationSerializerV1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)
        attrs = serializer.validated_data

        assert attrs["dwt_exemption_code"] == "123"
        assert attrs["dwt_percentage"] == 10

    def test_validate_company_fix_dwt(
        self, zanibal_organization_data_sample, bank_fixtures, client_group_fixtures
    ):
        serializer = ClientMigrationSerializerV1(data=zanibal_organization_data_sample)
        serializer.is_valid(raise_exception=True)
        attrs = serializer.validated_data

        assert attrs["dwt_percentage"] == 0

    def test_flat_data_serialization(
        self,
        zanibal_individual_data_sample,
        zanibal_organization_data_sample,
        bank_fixtures,
        identifier_type_fixtures,
        client_group_fixtures,
    ):
        with mock.patch.object(auth.get_user_model(), "has_perm", return_value=True):

            for data_sample in [
                zanibal_individual_data_sample,
                zanibal_organization_data_sample,
            ]:
                serializer = ClientMigrationSerializerV1(data=data_sample)
                serializer.is_valid(raise_exception=True)
                serializer.save()

                exclude = [
                    "allowDebit Balance",
                    "allowDebitBalance",
                    "businessOfficeName",
                    "cashAcct",
                    "cashAcctBalance",
                    "criminalConviction",
                    "customerType",
                    "countryOfDomicile",  # Prefer new two-character country code, which is still backward compatible.
                    "ecrmId",
                    "enrollInContribScheme",
                    "iWTExemptCd",
                    "iWTOverridePerc",
                    "moneyLaunderingRisk",
                    "motherMaidenName",
                    "picture",
                    "pictureFileName",
                    "pictureMimeType",
                    "politicallyExposed",
                    "portalPasswordToken",
                    "portalPassword",
                    "title",
                    "registry_sync_active",
                ]

                if "secondaryAddress1" not in data_sample:
                    # Compensate for sample Zanibal data not being well formed: does not include postal address
                    exclude += [
                        "secondaryAddress1",
                        "secondaryAddress2",
                        "secondaryCity",
                        "secondaryState",
                        "secondaryPostCode",
                        "secondaryCountry",
                    ]

                different = [  # These fields will never be exactly the same again as they are re-formatted
                    "uuid",  # Re-generated for each new instance.
                    "label",  # New labels will be generated based on client data
                    "cellPhone",  # All phone numbers are converted to international format.
                    "officePhone",
                    "homePhone",
                    "nextofKinPhone",
                    "setttlementBankName",
                ]

                if data_sample["partnerType"] == "ORGANIZATION":
                    exclude += [
                        "firstName",  # Ignore next of kin fields that were copied to main contact
                        "middleName",
                        "lastName",
                        "birthDate",  # Does not make sense to have for organization?
                    ]

                expected = {
                    k: v
                    for k, v in data_sample.items()
                    if k not in exclude and k not in different
                }
                data = serializer.flat_data

                fields_to_compare = set(list(data.keys()) + list(data_sample.keys()))
                fields_to_compare = [
                    field
                    for field in fields_to_compare
                    if field not in exclude + different
                ]

                assert all(
                    field in data.keys() for field in different
                )  # Make sure fields that differ are still in the output

                # Find field differences - intentionally verbose to make debugging easier.
                for field in fields_to_compare:
                    # Uncomment these lines when debugging to find differing fields.
                    # if data[field] != expected.get(field, ""):
                    #     continue
                    assert data[field] == expected.get(
                        field, ""
                    )  # Treat missing fields as blank for comparison purposes

    def test_idempotency_of_conversion_between_zanibal_and_internal_formats(
        self,
        zanibal_individual_data_sample,
        bank_fixtures,
        identifier_type_fixtures,
        client_group_fixtures,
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

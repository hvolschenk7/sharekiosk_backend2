from datetime import datetime

import pytest
from django.conf import settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from atrade_backend.clients.forms import IndividualClientForm
from atrade_backend.clients.tests.factories import (
    BankFactory,
    IndividualClientFactory,
    IndividualFactory,
    IdentifierTypeFactory,
)
from atrade_backend.core.forms import NestedModelForm
from atrade_backend.zanibal.utils import set_zanibal_timestamp_from_date
from ....clients.api import serializers
from ....core.api.serializers import NestingSerializer
from ...models import IdentifierType, ClientGroup, Bank
from ...api.serializers import (
    AccountDateFrameSerializerMixinV1,
    ClientSerializerV1,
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
        date = timezone.now()
        timestamp = int(date.timestamp()) * 1000

        serializer = AccountDateFrameSerializerMixinV1()
        assert serializer.validate_accountOpened(timestamp) == date.strftime("%Y-%m-%d")

    def test_validate_active_true(self):
        serializer = AccountDateFrameSerializerMixinV1()
        assert serializer.validate_active(True) is None

    def test_validate_active_false(self):
        serializer = AccountDateFrameSerializerMixinV1()
        assert serializer.validate_active(False) == timezone.now().strftime("%Y-%m-%d")

    def test_to_representation(self):
        serializer = AccountDateFrameSerializerMixinV1()
        bank = BankFactory.build()
        start_date = bank.start

        assert serializer.to_representation(bank)[
            "accountOpened"
        ] == set_zanibal_timestamp_from_date(start_date)


class TestBankSerializerV1:
    @pytest.mark.django_db
    def test_validate_setttlementBankName(self, banks):
        BankFactory.create()
        serializer = BankSerializerV1()
        serializer.validate_setttlementBankName(Bank.objects.all()[:1].get().name)

    @pytest.mark.django_db
    def test_validate_setttlementBankName_auto_suffix(self, banks):
        serializer = BankSerializerV1()
        serializer.validate_setttlementBankName("Capitec")

    @pytest.mark.django_db
    def test_validate_setttlementBankName_firstrand(self, banks):
        serializer = BankSerializerV1()
        serializer.validate_setttlementBankName("Firstrand Bank")

    @pytest.mark.django_db
    def test_validate_setttlementBankName_unknown_raises_exception(self, banks):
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

        assert (
            serializer.validated_data["name"]
            != zanibal_organization_data_sample["label"]
        )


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

        assert (
            serializer.validated_data["name"]
            != zanibal_organization_data_sample["label"]
        )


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


class TestJuristicPersonSerializerV1:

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

    def test_to_representation(self):
        serializer = self.PersonSerializer()

        person = IndividualFactory.build(fica_compliant=True)
        assert serializer.to_representation(person)["ficaCompliant"] == "Y"

        person.fica_compliant = False
        assert serializer.to_representation(person)["ficaCompliant"] == "N"


class TestIndividualSerializerV1:

    individual_info = {
        "identifierType": "I",
        "identifier": "7703175014085",
        "nationality": "ZA",
    }

    def test_validate_birthDate(self):
        date = timezone.now()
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
    def test_generate_identifier_type_mappings(self, identifier_types):
        mappings = IndividualSerializerV1._generate_identifier_type_mappings()
        assert len(mappings) == 3

        assert "R" in mappings
        assert "I" in mappings
        assert "P" in mappings

    @pytest.mark.django_db
    def test_get_identifier_type_mapping_driver(self, identifier_types):
        object_id = IndividualSerializerV1._get_identifier_type_mapping("R")
        assert IdentifierType.objects.get(id=object_id).type == "Driver's license"

    @pytest.mark.django_db
    def test_get_identifier_type_mapping_id(self, identifier_types):
        object_id = IndividualSerializerV1._get_identifier_type_mapping("I")
        assert IdentifierType.objects.get(id=object_id).type == "Identity document"

    @pytest.mark.django_db
    def test_get_identifier_type_mapping_passport(self, identifier_types):
        object_id = IndividualSerializerV1._get_identifier_type_mapping("P")
        assert IdentifierType.objects.get(id=object_id).type == "International passport"

    @pytest.mark.django_db
    def test_get_identifier_type_mapping_unknown_type_raises_exception(
        self, identifier_types
    ):
        with pytest.raises(ValidationError):
            IndividualSerializerV1._get_identifier_type_mapping("XYZ")

    @pytest.mark.django_db
    def test_get_identifier_type_mapping_reverse_driver(self, identifier_types):
        id_object = IdentifierType.objects.get(type="Driver's license")
        assert (
            IndividualSerializerV1._get_identifier_type_mapping_reverse(id_object)
            == "R"
        )

    @pytest.mark.django_db
    def test_get_identifier_type_mapping_reverse_id(self, identifier_types):
        id_object = IdentifierType.objects.get(type="Identity document")
        assert (
            IndividualSerializerV1._get_identifier_type_mapping_reverse(id_object)
            == "I"
        )

    @pytest.mark.django_db
    def test_get_identifier_type_mapping_reverse_passport(self, identifier_types):
        id_object = IdentifierType.objects.get(type="International passport")
        assert (
            IndividualSerializerV1._get_identifier_type_mapping_reverse(id_object)
            == "P"
        )

    @pytest.mark.django_db
    def test_get_identifier_type_mapping_unknown_type_no_op(self, identifier_types):
        id_object = IdentifierTypeFactory.build(type="some new type")
        assert (
            IndividualSerializerV1._get_identifier_type_mapping_reverse(id_object)
            == "some new type"
        )

    def test_pre_process_data_sets_birth_date(self, zanibal_individual_data_sample):
        serializer = IndividualSerializerV1()

        zanibal_individual_data_sample.pop("birthDate")
        assert "birthDate" in serializer._pre_process_data(
            zanibal_individual_data_sample
        )

    def test_pre_process_instance_converts_birth_date_to_millis(self):
        serializer = IndividualSerializerV1()
        individual = IndividualFactory.build()

        assert not isinstance(individual.date_of_birth, int)
        assert isinstance(
            serializer._pre_process_instance(individual).date_of_birth, int
        )

    @pytest.mark.django_db
    def test_post_process_data_maps_identifier_type(
        self, zanibal_individual_data_sample, identifier_types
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
        self, zanibal_individual_data_sample, identifier_types
    ):
        test_prefixes = ["E/L", "Estate late"]
        orig_label = zanibal_individual_data_sample["label"]
        for prefix in test_prefixes:
            zanibal_individual_data_sample["label"] = f"{prefix} {orig_label}"

            serializer = IndividualSerializerV1(data=zanibal_individual_data_sample)
            serializer.is_valid(raise_exception=True)

            assert "date_of_death" in serializer.validated_data

    @pytest.mark.django_db
    def test_post_process_instance_converts_identifier_type(self, identifier_types):
        serializer = IndividualSerializerV1()
        individual = IndividualFactory.build(
            identifier_type=IdentifierType.objects.get(type="Identity document")
        )

        assert (
            serializer._post_process_instance(individual, {})["identifierType"] == "I"
        )

    @pytest.mark.django_db
    def test_to_internal_value_sets_birthdate(
        self, zanibal_individual_data_sample, identifier_types
    ):
        serializer = IndividualSerializerV1(data={})
        zanibal_individual_data_sample.pop("birthDate")
        assert "date_of_birth" in serializer.to_internal_value(
            zanibal_individual_data_sample
        )

    @pytest.mark.django_db
    def test_to_internal_value_maps_identifier_type(
        self, zanibal_individual_data_sample, identifier_types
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


# Based on zanibal.models.ZanibalClientID.sync_client_form_zanibal_backend
# Prepares a flat JSON structure of the client for use with 'validated_client_upsert' below.
def save_client_instance(client_serializer, client_data):
    client_serializer.is_valid(raise_exception=True)

    alternate_contact = client_data.get("nexofKin", None)
    if (
        alternate_contact is not None
        and len(alternate_contact) > 0
        and client_data.get("partnerType", "").lower() == "individual"
    ):

        alternate_contact_serializer = serializers.AlternateContactSerializerV1(
            data=client_data
        )
        alternate_contact_serializer.is_valid(raise_exception=True)
        client_serializer.validated_data["alternate_contact"] = {
            **alternate_contact_serializer.validated_data
        }

    flat_data = NestingSerializer.flatten_json_data(
        client_serializer.validated_data, root_prefix="client"
    )

    return validated_client_upsert(flat_data)


# Based on zanibal.models.ZanibalClientID.validated_client_upsert
# Since version 1 of ClientSerializer does not have a 'save' method, we use the same form-based approach for creating
# instances from de-serialized data as we did during the data migration from Zanibal.
def validated_client_upsert(data):
    form_kwargs = {"data": data}
    client = None
    form_kwargs["instance"] = None

    form_class = IndividualClientForm

    data["bank_account-bank_name"] = data["bank_name-name"]

    form = form_class(data=data, instance=client)
    forms = form.get_nested_forms(**form_kwargs)

    if "alternate_contact-name" not in data:
        forms.pop("alternate_contact")

    client = NestedModelForm.save_forms(forms)
    user = client.user
    user.set_password(forms["user"].data["user-password"])
    user.save()

    return client


class TestClientSerializerV1:
    @pytest.mark.django_db
    def test_generate_client_group_mappings(self, client_groups):
        mappings = ClientSerializerV1._generate_client_group_mappings()
        assert len(mappings) == 3

        assert "R" in mappings
        assert "P" in mappings
        assert "I" in mappings

    @pytest.mark.django_db
    def test_get_client_group_mapping(self, client_groups):
        assert (
            "Regular"
            == ClientGroup.objects.get(
                id=ClientSerializerV1._get_client_group_mapping("R")
            ).name
        )

        assert (
            "Private"
            == ClientGroup.objects.get(
                id=ClientSerializerV1._get_client_group_mapping("P")
            ).name
        )

        assert (
            "Institutional"
            == ClientGroup.objects.get(
                id=ClientSerializerV1._get_client_group_mapping("I")
            ).name
        )

    @pytest.mark.django_db
    def test_get_client_group_mapping_reverse(self, client_groups):
        client_group = ClientGroup.objects.get(name="Regular")
        assert ClientSerializerV1._get_client_group_mapping_reverse(client_group) == "R"

        client_group = ClientGroup.objects.get(name="Private")
        assert ClientSerializerV1._get_client_group_mapping_reverse(client_group) == "P"

        client_group = ClientGroup.objects.get(name="Institutional")
        assert ClientSerializerV1._get_client_group_mapping_reverse(client_group) == "I"

    @pytest.mark.django_db
    def test_get_client_group_mapping_invalid_raises_exception(self):
        with pytest.raises(ValidationError):
            ClientSerializerV1._get_client_group_mapping("invalid")

    def test_set_client_type_individual(self):

        serializer = ClientSerializerV1()

        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_company" in serializer.fields.keys()

        serializer.set_client_type({"partnerType": "INDIVIDUAL"})
        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_company" not in serializer.fields.keys()

    def test_set_client_type_company(self):

        serializer = ClientSerializerV1()

        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_company" in serializer.fields.keys()

        serializer.set_client_type({"partnerType": "ORGANIZATION"})
        assert "juristic_person_individual" not in serializer.fields.keys()
        assert "juristic_person_company" in serializer.fields.keys()

    def test_validate_exemption_code(self):

        serializer = ClientSerializerV1()
        assert serializer.validate_dWTExemptCd("64F(a)") == "64F(a)"

    def test_validate_exemption_code_convert_zero_to_blank(self):

        serializer = ClientSerializerV1()
        assert serializer.validate_dWTExemptCd("0") == ""
        assert serializer.validate_dWTExemptCd(0) == ""

    def test_validate_exemption_code_zanibal_default(self):

        serializer = ClientSerializerV1()
        assert serializer.validate_dWTExemptCd("824") == ""

    @pytest.mark.django_db
    def test_validate_individual_fix_dwt(
        self, zanibal_individual_data_sample, client_groups, identifier_types
    ):

        zanibal_individual_data_sample["dWTExemptCd"] = "123"
        zanibal_individual_data_sample["dWTOverridePerc"] = 0

        serializer = ClientSerializerV1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)
        attrs = serializer.validated_data

        assert attrs["dwt_exemption_code"] == ""
        assert attrs["dwt_percentage"] == 20

    @pytest.mark.django_db
    def test_validate_company_fix_dwt(
        self, zanibal_organization_data_sample, client_groups
    ):
        serializer = ClientSerializerV1(data=zanibal_organization_data_sample)
        serializer.is_valid(raise_exception=True)
        attrs = serializer.validated_data

        assert attrs["dwt_exemption_code"] == ""
        assert attrs["dwt_percentage"] == 0

    def test_get_channel_mapping_office(self):
        assert ClientSerializerV1._get_channel_mapping("OFFICE") == "E"

    def test_get_channel_mapping_web(self):
        assert ClientSerializerV1._get_channel_mapping("WEB") == "W"

    def test_get_channel_mapping_invalid_raises_exception(self):
        with pytest.raises(ValidationError):
            ClientSerializerV1._get_channel_mapping("invalid")

    def test_get_channel_mapping_reverse(self):
        assert ClientSerializerV1._get_channel_mapping_reverse("E") == "OFFICE"
        assert ClientSerializerV1._get_channel_mapping_reverse("W") == "WEB"

    @pytest.mark.django_db
    def test_post_process_data_maps_group_and_channel(self, client_groups):

        data = {"client_group": "R", "channel": "OFFICE"}

        data = ClientSerializerV1()._post_process_data(data)

        assert data["client_group"] == ClientGroup.objects.get(name="Regular").id
        assert data["channel"] == "E"

    @pytest.mark.django_db
    def test_to_internal_maps_group_and_channel(
        self, zanibal_individual_data_sample, client_groups, identifier_types
    ):

        serializer = ClientSerializerV1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)

        assert (
            serializer.validated_data["client_group"]
            == ClientGroup.objects.get(name="Regular").id
        )
        assert serializer.validated_data["channel"] == "E"

    @pytest.mark.django_db
    def test_to_representation_sets_legacy_fields(
        self, client_groups, identifier_types
    ):
        client = IndividualClientFactory.create(
            client_group=ClientGroup.objects.get(name="Regular")
        )
        serializer = ClientSerializerV1(client)

        ret = serializer.to_representation(client)

        assert ret["customerGroupName"] == "R"
        assert ret["channel"] == "OFFICE"
        assert ret["id"] == int(client.zanibal_id)
        assert ret["label"] == client.get_full_name()
        assert ret["partnerType"] == "INDIVIDUAL"

    @pytest.mark.django_db
    def test_deserialization(
        self, zanibal_individual_data_sample, client_groups, identifier_types
    ):

        serializer = ClientSerializerV1(data=zanibal_individual_data_sample)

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

    def test_conversion_between_zanibal_and_internal_formats(
        self, zanibal_individual_data_sample, client_groups, identifier_types
    ):
        # Use sample Zanibal REST API data to create a new client instance
        serializer = ClientSerializerV1(data=zanibal_individual_data_sample)
        client = save_client_instance(serializer, zanibal_individual_data_sample)

        # Serialize the newly created client instance to JSON again.
        serializer = ClientSerializerV1(instance=client)
        data = serializer.to_representation(serializer.instance)

        # These fields will never match: passwords are now encrypted, labels are based on 'get_full_name', and
        # phone numbers will have been converted to international format.
        exclude = ["portalPassword", "label", "nextofKinPhone"]

        # Make sure fields are identical
        fields_to_compare = set(zanibal_individual_data_sample.keys()).intersection(
            set(data.keys())
        ) - set(exclude)
        for key in fields_to_compare:
            assert zanibal_individual_data_sample[key] == data[key]

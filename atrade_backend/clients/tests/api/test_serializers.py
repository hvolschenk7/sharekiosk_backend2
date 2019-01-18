import pytest
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from atrade_backend.clients.models import (
    IdentifierType,
    ClientGroup,
    Client,
    Individual,
    Company,
    Trust,
)
from atrade_backend.clients.tests.factories import (
    BankFactory,
    IndividualClientFactory,
    IndividualFactory,
    IdentifierTypeFactory,
    CompanyClientFactory,
    TrustClientFactory,
    CompanyFactory,
    TrustFactory,
)
from atrade_backend.zanibal.utils import get_zanibal_timestamp_from_date
from ...api.serializers import (
    ClientSerializerV1,
    ContactSerializerV1,
    AlternateContactSerializerV1,
    validate_phone_number,
    AccountDateFrameSerializerMixinV1,
    ZanibalTimestamp2DateField,
    Boolean2DelimitedDateField,
    JuristicPersonSerializerV1,
    IndividualSerializerV1,
    get_client_group_representation,
    get_client_group_mapping_id,
    get_identifier_type_representation,
    _get_client_group_mappings,
    get_identifier_type_id,
    _get_identifier_type_mappings,
    get_channel_internal,
    get_channel_representation,
    ClientSerializerMixin,
    ClientSerializerV2,
    CompanySerializerV1,
    TrustSerializerV1,
)


def test_validate_phone_number(valid_phone_numbers):
    for phone_number in valid_phone_numbers:
        assert validate_phone_number(phone_number[0]) == phone_number[1]


def test_validate_phone_number_none():
    assert validate_phone_number(None) is None


def test_get_identifier_type_mappings():
    mappings = _get_identifier_type_mappings()
    assert len(mappings) == 3

    assert "R" in mappings
    assert "I" in mappings
    assert "P" in mappings


def test_get_identifier_type_id_already_an_id():
    object_id = next(IdentifierType.objects.iterator()).id
    assert get_identifier_type_id(object_id) == object_id


def test_get_identifier_type_id_does_not_exist_object_id():
    with pytest.raises(ValidationError):
        get_identifier_type_id("123456789")


def test_get_identifier_type_id_does_not_exist_text():
    with pytest.raises(ValidationError):
        get_identifier_type_id("XYZ")


def test_get_identifier_type_id_driver():
    object_id = get_identifier_type_id("R")
    assert IdentifierType.objects.get(id=object_id).type == "Driver's license"


def test_get_identifier_type_id_driver_full_text():
    object_id = get_identifier_type_id("Driver's license")
    assert IdentifierType.objects.get(id=object_id).type == "Driver's license"


def test_get_identifier_type_id_id_document():
    object_id = get_identifier_type_id("I")
    assert IdentifierType.objects.get(id=object_id).type == "Identity document"


def test_get_identifier_type_id_id_document_full_text():
    object_id = get_identifier_type_id("Identity document")
    assert IdentifierType.objects.get(id=object_id).type == "Identity document"


def test_get_identifier_type_id_passport():
    object_id = get_identifier_type_id("P")
    assert IdentifierType.objects.get(id=object_id).type == "International passport"


def test_get_identifier_type_id_passport_full_text():
    object_id = get_identifier_type_id("International passport")
    assert IdentifierType.objects.get(id=object_id).type == "International passport"


def test_get_identifier_type_id_representation_driver():
    id_type = IdentifierType.objects.get(type="Driver's license").id
    assert get_identifier_type_representation(id_type) == "R"


def test_get_identifier_type_id_representation_driver_full_text():
    id_type = IdentifierType.objects.get(type="Driver's license").type
    assert get_identifier_type_representation(id_type) == "R"


def test_get_identifier_type_id_representation_id_document_full_text():
    id_type = IdentifierType.objects.get(type="Identity document").type
    assert get_identifier_type_representation(id_type) == "I"


def test_get_identifier_type_id_representation_passport_full_text():
    id_type = IdentifierType.objects.get(type="International passport").type
    assert get_identifier_type_representation(id_type) == "P"


def test_get_identifier_type_id_representation_does_not_exist():
    with pytest.raises(ValidationError):
        id_type = IdentifierTypeFactory.build(type="some new type").type
        get_identifier_type_representation(id_type)


def test_get_client_group_mappings():
    mappings = _get_client_group_mappings()
    assert len(mappings) == 3

    assert "R" in mappings
    assert "P" in mappings
    assert "I" in mappings


def test_get_client_group_mapping_id_regular():
    client_group = ClientGroup.objects.get(name="Regular")
    assert get_client_group_mapping_id("R") == client_group.id
    assert get_client_group_mapping_id("Regular") == client_group.id

    assert get_client_group_mapping_id(client_group.id) == client_group.id  # No-op
    assert (
        get_client_group_mapping_id(str(client_group.id)) == client_group.id
    )  # String conversion


def test_get_client_group_mapping_id_private():
    client_group = ClientGroup.objects.get(name="Private")
    assert get_client_group_mapping_id("P") == client_group.id


def test_get_client_group_mapping_id_institutional():
    client_group = ClientGroup.objects.get(name="Institutional")
    assert get_client_group_mapping_id("I") == client_group.id


def test_get_client_group_representation_regular():
    client_group = ClientGroup.objects.get(name="Regular")
    assert get_client_group_representation(client_group.name) == "R"


def test_get_client_group_representation_private():
    client_group = ClientGroup.objects.get(name="Private")
    assert get_client_group_representation(client_group.name) == "P"


def test_get_client_group_representation_institutional():
    client_group = ClientGroup.objects.get(name="Institutional")
    assert get_client_group_representation(client_group.name) == "I"


def test_get_client_group_mapping_invalid_raises_exception():
    with pytest.raises(ValidationError):
        get_client_group_mapping_id("invalid")


def test_get_channel_internal_office():
    assert get_channel_internal("OFFICE") == "E"


def test_get_channel_internal_web():
    assert get_channel_internal("WEB") == "W"


def test_get_channel_internal_invalid_raises_exception():
    with pytest.raises(ValidationError):
        get_channel_internal("invalid")


def test_get_channel_representation_office():
    assert get_channel_representation("E") == "OFFICE"


def test_get_channel_representation_web():
    assert get_channel_representation("W") == "WEB"


class TestZanibalTimestamp2DateField:
    def test_to_internal_value_converts_zanibal_timestamp_to_date(self):
        date = timezone.now()
        timestamp = int(date.timestamp()) * 1000

        field = ZanibalTimestamp2DateField()
        assert field.to_internal_value(timestamp).strftime("%Y-%m-%d") == date.strftime(
            "%Y-%m-%d"
        )

    def test_to_representation_converts_date_to_zanibal_timestamp(self):
        date = timezone.now()

        field = ZanibalTimestamp2DateField()
        assert field.to_representation(date) == get_zanibal_timestamp_from_date(date)


class TestBoolean2DelimitedDateField:
    def test_to_internal_value_true_returns_none(self):
        field = Boolean2DelimitedDateField()
        assert field.to_internal_value(True) is None

    def test_to_internal_value_false_sets_date_delimiter_to_today(self):
        date = timezone.now()

        field = Boolean2DelimitedDateField()
        assert field.to_internal_value(False) == date.strftime("%Y-%m-%d")


class TestAccountDateFrameSerializerMixinV1:
    def test_to_internal_value_sets_date_delimiter_to_today(self):
        date = timezone.now()
        timestamp = int(date.timestamp()) * 1000

        data = {"active": True, "accountOpened": timestamp}

        serializer = AccountDateFrameSerializerMixinV1(data=data)
        serializer.is_valid(raise_exception=True)

        ret = serializer.to_internal_value(data)

        assert ret["start"].strftime("%Y-%m-%d") == date.strftime("%Y-%m-%d")
        assert ret["end"] is None

    def test_to_representation_sets_active_to_true_if_no_end_date(self):
        bank = BankFactory.build()
        serializer = AccountDateFrameSerializerMixinV1(bank)

        data = serializer.to_representation(bank)
        assert data["accountOpened"] == get_zanibal_timestamp_from_date(bank.start)
        assert data["active"] is True

    def test_to_representation_sets_active_to_false_if_end_date(self):
        bank = BankFactory.build(end=timezone.now())
        serializer = AccountDateFrameSerializerMixinV1(bank)

        data = serializer.to_representation(bank)
        assert data["accountOpened"] == get_zanibal_timestamp_from_date(bank.start)
        assert data["active"] is False


class TestAlternateContactSerializerV1:
    def test_validate_phone(self, valid_phone_numbers):
        serializer = AlternateContactSerializerV1()

        for phone_number in valid_phone_numbers:
            assert serializer.validate_phone(phone_number[0]) == phone_number[1]


class TestContactSerializerV1:
    def test_validate_cell_phone(self, valid_phone_numbers):
        serializer = ContactSerializerV1()

        for phone_number in valid_phone_numbers:
            assert serializer.validate_cell_phone(phone_number[0]) == phone_number[1]

    def test_validate_home_phone(self, valid_phone_numbers):
        serializer = ContactSerializerV1()

        for phone_number in valid_phone_numbers:
            assert serializer.validate_home_phone(phone_number[0]) == phone_number[1]

    def test_validate_work_phone(self, valid_phone_numbers):
        serializer = ContactSerializerV1()

        for phone_number in valid_phone_numbers:
            assert serializer.validate_work_phone(phone_number[0]) == phone_number[1]


class TestJuristicPersonSerializerV1:
    @pytest.mark.parametrize(
        "person, juristic_person_serializer",
        [
            (IndividualFactory, IndividualSerializerV1),
            (CompanyFactory, CompanySerializerV1),
            (TrustFactory, TrustSerializerV1),
        ],
    )
    def test_to_representation_sets_fica_compliant(
        self, person, juristic_person_serializer
    ):
        serializer = juristic_person_serializer()
        person = person.build(fica_compliant=True)

        assert serializer.to_representation(person)["ficaCompliant"] == "Y"

        person.fica_compliant = False
        assert serializer.to_representation(person)["ficaCompliant"] == "N"


class TestIndividualSerializerV1:
    def test_to_internal_value_maps_identifiertype_to_object_id(self):
        individual = IndividualFactory.build()
        serializer = IndividualSerializerV1(individual)

        data = serializer.to_internal_value(data=serializer.flat_data)
        assert (
            data["identifier_type"].id
            == IdentifierType.objects.get(type=individual.identifier_type.type).id
        )

    def test_to_representation_maps_identifier_type(self):
        serializer = IndividualSerializerV1()
        individual = IndividualFactory.build(
            identifier_type=IdentifierType.objects.get(type="Identity document")
        )

        assert serializer.to_representation(individual)["identifierType"] == "I"

    def test_to_representation_set_label_for_estate_lates(self):
        individual = IndividualFactory.build(date_of_death=timezone.now())
        serializer = IndividualSerializerV1(individual)
        data = serializer.to_representation(individual)

        assert "Estate Late" in data["label"]


class DummyClientSerializer(ClientSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Client
        fields = (
            "juristic_person_individual",
            "juristic_person_company",
            "juristic_person_trust",
        )

        managed = False


class TestClientSerializerMixin:
    def test_set_client_type_individual_by_instance(self):

        individual = IndividualClientFactory.build()
        serializer = DummyClientSerializer()

        serializer._set_client_type(instance=individual, data=None)
        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_company" not in serializer.fields.keys()
        assert "juristic_person_trust" not in serializer.fields.keys()

    def test_set_client_type_company_by_instance(self):

        company = CompanyClientFactory.build()
        serializer = DummyClientSerializer()

        serializer._set_client_type(instance=company, data=None)
        assert "juristic_person_individual" not in serializer.fields.keys()
        assert "juristic_person_company" in serializer.fields.keys()
        assert "juristic_person_trust" not in serializer.fields.keys()

    def test_set_client_type_trust_by_instance(self):

        trust = TrustClientFactory.build()
        serializer = DummyClientSerializer()

        serializer._set_client_type(instance=trust, data=None)
        assert "juristic_person_individual" not in serializer.fields.keys()
        assert "juristic_person_company" not in serializer.fields.keys()
        assert "juristic_person_trust" in serializer.fields.keys()

    def test_get_client_form_for_client_type_returns_form(self):
        company = CompanyClientFactory.build()
        serializer = DummyClientSerializer(company)

        assert (
            serializer._get_client_form_for_client_type().__name__
            == "CompanyClientForm"
        )

    def test_get_client_form_for_client_type_raises_exception_if_no_instance_or_data_available(
        self
    ):
        with pytest.raises(ValidationError):
            serializer = DummyClientSerializer()
            serializer._get_client_form_for_client_type()


class TestClientSerializerV1:
    def test_set_client_type_individual_by_data(self):

        serializer = ClientSerializerV1()

        serializer._set_client_type(instance=None, data={"partnerType": "INDIVIDUAL"})
        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_company" not in serializer.fields.keys()
        assert "juristic_person_trust" not in serializer.fields.keys()

    def test_set_client_type_company_by_data(self):

        serializer = ClientSerializerV1()

        serializer._set_client_type(instance=None, data={"partnerType": "ORGANIZATION"})
        assert "juristic_person_individual" not in serializer.fields.keys()
        assert "juristic_person_company" in serializer.fields.keys()
        assert "juristic_person_trust" not in serializer.fields.keys()

    def test_set_client_type_trust_by_data(self):

        serializer = ClientSerializerV1()

        serializer._set_client_type(
            instance=None, data={"partnerType": "ORGANIZATION", "label": "ABC trust"}
        )
        assert "juristic_person_individual" not in serializer.fields.keys()
        assert "juristic_person_company" not in serializer.fields.keys()
        assert "juristic_person_trust" in serializer.fields.keys()

    @pytest.mark.django_db
    def test_create_creates_new_instance_in_db(self):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )
        full_name = client.get_full_name()

        # Prep data for some randomized client instance
        serializer = ClientSerializerV1(data=ClientSerializerV1(client).data)
        serializer.is_valid(raise_exception=True)

        serializer.save()
        db_client = Client.objects.get(
            juristic_person_individual__identifier=client.juristic_person_individual.identifier
        )

        assert db_client.get_full_name() == full_name

    @pytest.mark.django_db
    def test_update_updated_client_record_in_db(self):
        client = IndividualClientFactory.create(
            juristic_person_individual__identifier="7703175014085"
        )
        full_name = client.get_full_name()

        serializer = ClientSerializerV1(
            client,
            data={
                "juristic_person_individual": {
                    "contact": {"first_name": "John", "last_name": "Smith"}
                }
            },
            partial=True,
        )

        serializer.is_valid(raise_exception=True)
        serializer.save()

        db_client = Client.objects.get(
            juristic_person_individual__identifier=client.juristic_person_individual.identifier
        )

        assert db_client.get_full_name() != full_name
        assert db_client.get_full_name() == "John Smith"

    def test_to_internal_maps_group_and_channel(self):
        client = IndividualClientFactory.build()
        serializer = ClientSerializerV1(client)

        data = serializer.to_internal_value(serializer.data)

        assert (
            data["client_group"].id
            == ClientGroup.objects.get(name=client.client_group.name).id
        )
        assert data["channel"] == str(client.channel)

    def test_to_representation_sets_legacy_fields(self):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier_type=IdentifierType.objects.get(
                type="Identity document"
            )
        )
        serializer = ClientSerializerV1(client)

        ret = serializer.to_representation(client)

        assert ret["id"] == client.zanibal_id
        assert ret["customerGroupName"] == client.client_group.name[0]
        assert ret["channel"] == "OFFICE"
        assert ret["label"] == client.get_full_name()
        assert ret["partnerType"] == "INDIVIDUAL"

    def test_idempotency_of_serialization_and_deserialization(self):
        # Build a new client record.
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )

        # Serialize data
        serializer = ClientSerializerV1(client)
        data_1 = serializer.data
        flat_data_1 = serializer.flat_data

        # De-serialize data
        serializer = ClientSerializerV1(data=flat_data_1)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        flat_data_2 = serializer.flat_data

        # These fields will never match
        exclude = ["portalPassword"]

        # Make sure fields are identical
        fields_to_compare = set(flat_data_1.keys()).intersection(
            set(flat_data_1.keys())
        ) - set(exclude)

        for key in fields_to_compare:
            assert flat_data_1[key] == flat_data_2[key]


class TestClientSerializerV2:
    def test_set_client_type_individual_by_data(self):

        serializer = ClientSerializerV2()

        serializer._set_client_type(
            instance=None, data={"client_type": Individual._meta.verbose_name.title()}
        )
        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_company" not in serializer.fields.keys()
        assert "juristic_person_trust" not in serializer.fields.keys()

    def test_set_client_type_company_by_data(self):

        serializer = ClientSerializerV2()

        serializer._set_client_type(
            instance=None, data={"client_type": Company._meta.verbose_name.title()}
        )
        assert "juristic_person_individual" not in serializer.fields.keys()
        assert "juristic_person_company" in serializer.fields.keys()
        assert "juristic_person_trust" not in serializer.fields.keys()

    def test_set_client_type_trust_by_data(self):

        serializer = ClientSerializerV2()

        serializer._set_client_type(
            instance=None, data={"client_type": Trust._meta.verbose_name.title()}
        )
        assert "juristic_person_individual" not in serializer.fields.keys()
        assert "juristic_person_company" not in serializer.fields.keys()
        assert "juristic_person_trust" in serializer.fields.keys()

    def test_to_representation_sets_client_type(self):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier_type=IdentifierType.objects.get(
                type="Identity document"
            )
        )
        serializer = ClientSerializerV2(client)

        ret = serializer.to_representation(client)

        assert ret["client_type"] == client.type

    @pytest.mark.django_db
    def test_create_creates_new_instance_in_db(self):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )
        full_name = client.get_full_name()

        # Prep data for some randomized client instance
        serializer = ClientSerializerV2(data=ClientSerializerV2(client).data)
        serializer.is_valid(raise_exception=True)

        serializer.save()
        db_client = Client.objects.get(
            juristic_person_individual__identifier=client.juristic_person_individual.identifier
        )

        assert db_client.get_full_name() == full_name

    @pytest.mark.django_db
    def test_update_updated_client_record_in_db(self):
        client = IndividualClientFactory.create(
            juristic_person_individual__identifier="7703175014085"
        )
        full_name = client.get_full_name()

        serializer = ClientSerializerV2(
            client,
            data={
                "juristic_person_individual": {
                    "contact": {"firstName": "John", "lastName": "Smith"}
                }
            },
            partial=True,
        )

        serializer.is_valid(raise_exception=True)
        serializer.save()

        db_client = Client.objects.get(
            juristic_person_individual__identifier=client.juristic_person_individual.identifier
        )

        assert db_client.get_full_name() != full_name
        assert db_client.get_full_name() == "John Smith"

    def test_idempotency_of_serialization_and_deserialization(self):
        # Build a new client record.
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )

        # Serialize data
        serializer = ClientSerializerV2(client)
        data_1 = serializer.data

        # De-serialize data
        serializer = ClientSerializerV2(data=data_1)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        data_2 = serializer.data

        # These fields will never match
        exclude = ["portalPassword"]

        # Make sure fields are identical
        fields_to_compare = set(data_1.keys()).intersection(set(data_2.keys())) - set(
            exclude
        )

        for key in fields_to_compare:
            assert data_1[key] == data_2[key]

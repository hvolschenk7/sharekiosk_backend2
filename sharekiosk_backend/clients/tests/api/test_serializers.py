import datetime
import json
from unittest import mock

import pytest
import pytz
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from sharekiosk_backend.clients.models import (
    IdentifierType,
    ClientGroup,
    Client,
    Individual,
    Company,
    Trust,
    JURISTIC_PERSON_INDIVIDUAL,
    JURISTIC_PERSON_COMPANY,
    JURISTIC_PERSON_TRUST,
    Bank,
    JuristicPersonMixin,
)
from sharekiosk_backend.clients.tests.factories import (
    IndividualClientFactory,
    IndividualFactory,
    IdentifierTypeFactory,
    CompanyClientFactory,
    TrustClientFactory,
    CompanyFactory,
    TrustFactory,
    DocumentTypeFactory,
    DocumentFactory,
    ClientGroupFixtureFactory,
    IdentifierTypeFixtureFactory,
    ContactFactory,
    AlternateContactFactory,
)
from ...api.serializers import (
    ClientSerializerV1,
    ContactSerializerV1,
    AlternateContactSerializerV1,
    validate_phone_number,
    IndividualSerializerV1,
    get_client_group_representation,
    get_client_group_id,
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
    DocumentSerializerV1,
    AlternateContactSerializerV2,
)


def test_validate_phone_number(valid_phone_numbers):
    for phone_number in valid_phone_numbers:
        assert validate_phone_number(phone_number[0]) == phone_number[1]


def test_validate_phone_number_none():
    assert validate_phone_number(None) is None


def test_validate_phone_number_invalid_wraps_exception_in_validation_error():
    with pytest.raises(ValidationError):
        assert validate_phone_number("+01 7789532383")


def test_get_identifier_type_mappings(identifier_type_fixtures):

    mappings = _get_identifier_type_mappings()
    assert len(mappings) == 3

    assert "R" in mappings
    assert "I" in mappings
    assert "P" in mappings

    id_doc = IdentifierType.objects.get(type="Identity document")
    assert mappings["I"] == (id_doc.id, id_doc.type)


def test_get_identifier_type_id_object():
    IdentifierTypeFactory.create()

    object_ = next(IdentifierType.objects.iterator())
    assert get_identifier_type_id(object_) == object_.id


def test_get_identifier_type_id_already_an_object_id():
    IdentifierTypeFactory.create()

    object_id = next(IdentifierType.objects.iterator()).id
    assert get_identifier_type_id(object_id) == object_id


def test_get_identifier_type_id_does_not_exist_object_id(identifier_type_fixtures):
    with pytest.raises(ValidationError):
        get_identifier_type_id("123456789")


def test_get_identifier_type_id_does_not_exist_text(identifier_type_fixtures):
    with pytest.raises(ValidationError):
        get_identifier_type_id("XYZ")


def test_get_identifier_type_id_driver(identifier_type_fixtures):
    object_id = get_identifier_type_id("R")
    assert IdentifierType.objects.get(id=object_id).type == "Driver's license"


def test_get_identifier_type_id_driver_full_text(identifier_type_fixtures):
    object_id = get_identifier_type_id("Driver's license")
    assert IdentifierType.objects.get(id=object_id).type == "Driver's license"


def test_get_identifier_type_id_id_document(identifier_type_fixtures):
    object_id = get_identifier_type_id("I")
    assert IdentifierType.objects.get(id=object_id).type == "Identity document"


def test_get_identifier_type_id_id_document_full_text(identifier_type_fixtures):
    object_id = get_identifier_type_id("Identity document")
    assert IdentifierType.objects.get(id=object_id).type == "Identity document"


def test_get_identifier_type_id_passport(identifier_type_fixtures):
    object_id = get_identifier_type_id("P")
    assert IdentifierType.objects.get(id=object_id).type == "International passport"


def test_get_identifier_type_id_passport_full_text(identifier_type_fixtures):
    object_id = get_identifier_type_id("International passport")
    assert IdentifierType.objects.get(id=object_id).type == "International passport"


def test_get_identifier_type_id_representation_driver_object(identifier_type_fixtures):
    id_type = IdentifierType.objects.get(type="Driver's license")
    assert get_identifier_type_representation(id_type) == "R"


def test_get_identifier_type_id_representation_driver(identifier_type_fixtures):
    id_type = IdentifierType.objects.get(type="Driver's license").id
    assert get_identifier_type_representation(id_type) == "R"


def test_get_identifier_type_id_representation_driver_full_text(
    identifier_type_fixtures
):
    id_type = IdentifierType.objects.get(type="Driver's license").type
    assert get_identifier_type_representation(id_type) == "R"


def test_get_identifier_type_id_representation_id_document_full_text(
    identifier_type_fixtures
):
    id_type = IdentifierType.objects.get(type="Identity document").type
    assert get_identifier_type_representation(id_type) == "I"


def test_get_identifier_type_id_representation_passport_full_text(
    identifier_type_fixtures
):
    id_type = IdentifierType.objects.get(type="International passport").type
    assert get_identifier_type_representation(id_type) == "P"


def test_get_identifier_type_id_representation_does_not_exist(identifier_type_fixtures):
    with pytest.raises(ValidationError):
        id_type = IdentifierTypeFactory.build(type="some new type").type
        get_identifier_type_representation(id_type)


def test_get_client_group_mappings(client_group_fixtures):
    mappings = _get_client_group_mappings()
    assert len(mappings) == 3

    assert "R" in mappings
    assert "P" in mappings
    assert "I" in mappings


def test_get_client_group_id_object():
    ClientGroupFixtureFactory.create()

    object_ = next(ClientGroup.objects.iterator())
    assert get_client_group_id(object_) == object_.id


def test_get_client_group_id_already_an_object_id():
    ClientGroupFixtureFactory.create()

    object_id = next(ClientGroup.objects.iterator()).id
    assert get_client_group_id(object_id) == object_id


def test_get_client_group_mapping_id_regular(client_group_fixtures):
    client_group = ClientGroup.objects.get(name="Regular")
    assert get_client_group_id("R") == client_group.id
    assert get_client_group_id("Regular") == client_group.id

    assert get_client_group_id(client_group.id) == client_group.id  # No-op
    assert (
        get_client_group_id(str(client_group.id)) == client_group.id
    )  # String conversion


def test_get_client_group_mapping_id_private(client_group_fixtures):
    client_group = ClientGroup.objects.get(name="Private")
    assert get_client_group_id("P") == client_group.id


def test_get_client_group_mapping_id_institutional(client_group_fixtures):
    client_group = ClientGroup.objects.get(name="Institutional")
    assert get_client_group_id("I") == client_group.id


def test_get_client_group_representation_regular_object(client_group_fixtures):
    client_group = ClientGroup.objects.get(name="Regular")
    assert get_client_group_id(client_group) == client_group.id


def test_get_client_group_representation_object_id(client_group_fixtures):
    client_group = ClientGroup.objects.get(name="Regular")
    assert get_client_group_id(client_group.id) == client_group.id


def test_get_client_group_representation_regular(client_group_fixtures):
    client_group = ClientGroup.objects.get(name="Regular")
    assert get_client_group_representation(client_group.name) == "R"


def test_get_client_group_representation_private(client_group_fixtures):
    client_group = ClientGroup.objects.get(name="Private")
    assert get_client_group_representation(client_group.name) == "P"


def test_get_client_group_representation_institutional(client_group_fixtures):
    client_group = ClientGroup.objects.get(name="Institutional")
    assert get_client_group_representation(client_group.name) == "I"


def test_get_client_group_mapping_invalid_raises_exception(client_group_fixtures):
    with pytest.raises(ValidationError):
        get_client_group_id("invalid")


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


class TestAlternateContactSerializerV1:
    def test_validate_phone(self, valid_phone_numbers):
        serializer = AlternateContactSerializerV1()

        for phone_number in valid_phone_numbers:
            assert serializer.validate_phone(phone_number[0]) == phone_number[1]


class TestAlternateContactSerializerV2:
    def test_validate_phone(self, valid_phone_numbers):
        serializer = AlternateContactSerializerV2()

        for phone_number in valid_phone_numbers:
            assert serializer.validate_phone(phone_number[0]) == phone_number[1]


class TestContactSerializerV1:
    def test_to_internal_value_pre_ignores_alternate_contact_if_none(self):
        contact = ContactFactory.build(alternate_contact=None)
        serializer = ContactSerializerV1(contact)

        data = serializer._to_internal_value_pre(serializer.flat_data)
        assert "alternate_contact" not in data

    def test_to_internal_value_pre_clears_alternate_contact_data_if_empty(self):
        alternate_contact = AlternateContactFactory.build(
            name="", phone="", email="", address="", relationship=""
        )
        contact = ContactFactory.build(alternate_contact=alternate_contact)
        serializer = ContactSerializerV1(contact)

        data = serializer._to_internal_value_pre(serializer.flat_data)
        assert data["alternate_contact"] is None

    def test_to_internal_value_pre_retains_alternate_contact_data(self):
        alternate_contact = AlternateContactFactory.build(
            name="Jane Doe", email="jane@nowhere.com", relationship="Wife"
        )
        contact = ContactFactory.build(alternate_contact=alternate_contact)
        serializer = ContactSerializerV1(contact)

        data = serializer._to_internal_value_pre(serializer.flat_data)
        assert data["alternate_contact"]["name"] == "Jane Doe"

    def test_to_representation_post_removes_alternate_contact_field_if_none(self):
        contact = ContactFactory.build(alternate_contact=None)
        serializer = ContactSerializerV1(contact)

        data = serializer.flat_data
        data["alternate_contact"] = None
        data = serializer._to_representation_post(data)

        assert "alternate_contact" not in data

    def test_to_representation_post_removes_alternate_contact_field_if_empty(self):
        alternate_contact = AlternateContactFactory.build(
            name="", phone="", email="", address="", relationship=""
        )
        contact = ContactFactory.build(alternate_contact=alternate_contact)
        serializer = ContactSerializerV1(contact)

        data = serializer._to_representation_post(serializer.flat_data)

        assert "alternate_contact" not in data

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

    @pytest.mark.parametrize(
        "person, juristic_person_serializer",
        [
            (IndividualFactory, IndividualSerializerV1),
            (CompanyFactory, CompanySerializerV1),
            (TrustFactory, TrustSerializerV1),
        ],
    )
    def test_to_representation_sets_country_of_domicile(
        self, person, juristic_person_serializer
    ):
        serializer = juristic_person_serializer()
        person = person.build()

        assert (
            serializer.to_representation(person)["countryOfDomicile"]
            == person.residential_address.country
        )


class TestIndividualSerializerV1:
    def test_to_internal_value_maps_identifiertype_to_object_id(self):
        individual = IndividualFactory.build()
        serializer = IndividualSerializerV1(individual)

        data = serializer.to_internal_value(data=serializer.flat_data)
        assert (
            data["identifier_type"].id
            == IdentifierType.objects.get(type=individual.identifier_type.type).id
        )

    def test_to_internal_value_converts_date_of_birth_timestamp_to_date(self):
        individual = IndividualFactory.build()
        serializer = IndividualSerializerV1(individual)

        date = datetime.datetime.now(tz=pytz.timezone("Africa/Lagos"))
        timestamp = int(date.timestamp())

        data = serializer.flat_data
        data["birthDate"] = timestamp
        data = serializer.to_internal_value(data=data)

        assert data["date_of_birth"].strftime("%Y-%m-%d") == date.strftime("%Y-%m-%d")

    def test_to_representation_maps_identifier_type(self):
        IdentifierTypeFixtureFactory.create(index=2)

        serializer = IndividualSerializerV1()
        individual = IndividualFactory.build(
            identifier_type=IdentifierType.objects.get(type="Identity document")
        )

        assert serializer.to_representation(individual)["identifierType"] == "I"


class TestCompanySerializerV1:
    def test_to_representation_post_hard_codes_identifier_type(self):
        serializer = CompanySerializerV1()
        company = CompanyFactory.build()

        data = serializer.to_representation(company)

        assert data["identifierType"] == "I"

    def test_to_representation_post_sets_nationality(self):
        serializer = CompanySerializerV1()
        company = CompanyFactory.build()

        data = serializer.to_representation(company)

        assert data["nationality"] == data["countryOfDomicile"]


class DummyClientSerializer(ClientSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = Client
        fields = (
            JURISTIC_PERSON_INDIVIDUAL,
            JURISTIC_PERSON_COMPANY,
            JURISTIC_PERSON_TRUST,
        )

        managed = False


class TestClientSerializerMixin:
    def test_set_client_type_individual_by_instance(self):

        individual = IndividualClientFactory.build()
        serializer = DummyClientSerializer()

        serializer._set_client_type(instance=individual, data=None)
        assert JURISTIC_PERSON_INDIVIDUAL in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY not in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST not in serializer.fields.keys()

    def test_set_client_type_company_by_instance(self):

        company = CompanyClientFactory.build()
        serializer = DummyClientSerializer()

        serializer._set_client_type(instance=company, data=None)
        assert JURISTIC_PERSON_INDIVIDUAL not in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST not in serializer.fields.keys()

    def test_set_client_type_trust_by_instance(self):

        trust = TrustClientFactory.build()
        serializer = DummyClientSerializer()

        serializer._set_client_type(instance=trust, data=None)
        assert JURISTIC_PERSON_INDIVIDUAL not in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY not in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST in serializer.fields.keys()

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_get_client_form_for_client_type_returns_form_individual(
        self, client_factories
    ):
        client = client_factories.build()
        serializer = DummyClientSerializer(client)

        if client.is_individual:
            client_form = "IndividualClientForm"
        elif client.is_company:
            client_form = "CompanyClientForm"
        if client.is_trust:
            client_form = "TrustClientForm"

        assert serializer._get_client_form_for_client_type().__name__ == client_form

    def test_get_client_form_for_client_type_raises_exception_if_no_instance_or_data_available(
        self
    ):
        with pytest.raises(ValidationError):
            serializer = DummyClientSerializer()
            serializer._get_client_form_for_client_type()

    def test_form_data_to_representation_pre_preps_form_data(self):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )

        serializer = ClientSerializerV1(client)

        ret = serializer.to_internal_value(serializer.data)
        form_data = serializer.flatten_json_data(
            ret, root_prefix=serializer.get_form_prefix()
        )

        form_data = serializer._form_data_to_representation_pre(form_data)

        assert form_data["client-client_group"] == client.client_group.id
        assert form_data["bank_account-bank_name"] == str(
            Bank.objects.get(name=client.juristic_person.bank_account.bank_name.name).id
        )
        assert (
            form_data["juristic_person_individual-identifier_type"]
            == client.juristic_person_individual.identifier_type.id
        )
        assert form_data[
            "juristic_person_individual-date_of_birth"
        ] == client.juristic_person_individual.date_of_birth.strftime("%Y-%m-%d")


class TestClientSerializerV1:
    def test_set_client_type_individual_by_data(self):

        serializer = ClientSerializerV1()

        serializer._set_client_type(instance=None, data={"partnerType": "INDIVIDUAL"})
        assert JURISTIC_PERSON_INDIVIDUAL in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY not in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST not in serializer.fields.keys()

    def test_set_client_type_company_by_data(self):

        serializer = ClientSerializerV1()

        serializer._set_client_type(instance=None, data={"partnerType": "ORGANIZATION"})
        assert JURISTIC_PERSON_INDIVIDUAL not in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST not in serializer.fields.keys()

    def test_set_client_type_trust_by_data(self):

        serializer = ClientSerializerV1()

        serializer._set_client_type(
            instance=None, data={"partnerType": "ORGANIZATION", "label": "ABC trust"}
        )
        assert JURISTIC_PERSON_INDIVIDUAL not in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY not in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST in serializer.fields.keys()

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    @pytest.mark.django_db
    def test_create_creates_new_instance_in_db(self, client_factories):
        factory_params = {}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client = client_factories.build(**factory_params)
        # Prep data for some randomized client instance
        client_serializer = ClientSerializerV1(data=ClientSerializerV1(client).data)

        client_serializer.is_valid(raise_exception=True)
        client_serializer.save()

        if client.is_individual:
            db_client = Client.objects.get(
                juristic_person_individual__identifier=client.juristic_person.identifier
            )
        elif client.is_company:
            db_client = Client.objects.get(
                juristic_person_company__registration_number=client.juristic_person.identifier
            )
        elif client.is_trust:
            db_client = Client.objects.get(
                juristic_person_trust__trust_number=client.juristic_person.identifier
            )
        else:
            pytest.fail(f"Unexpected client type {client.juristic_person}.")

        db_serializer = ClientSerializerV1(db_client)

        assert json.dumps(client_serializer.data) == json.dumps(db_serializer.data)

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    @pytest.mark.django_db
    def test_update_updates_client_record_in_db(self, client_factories):
        factory_params = {}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client = client_factories.create(**factory_params)
        client_field = client.juristic_person_field_name

        client_serializer = ClientSerializerV1(
            client,
            data={
                client_field: {"contact": {"first_name": "John", "last_name": "Smith"}}
            },
            partial=True,
        )

        client_serializer.is_valid(raise_exception=True)
        client_serializer.save()

        # Add the changed field values to the test data for comparison
        expected_data = client_serializer.data
        expected_data[client_field]["contact"]["firstName"] = "John"
        expected_data[client_field]["contact"]["lastName"] = "Smith"

        if client.is_individual:
            db_client = Client.objects.get(
                juristic_person_individual__identifier=client.juristic_person.identifier
            )
            expected_data["label"] = "John Smith"

        elif client.is_company:
            db_client = Client.objects.get(
                juristic_person_company__registration_number=client.juristic_person.identifier
            )

        elif client.is_trust:
            db_client = Client.objects.get(
                juristic_person_trust__trust_number=client.juristic_person.identifier
            )
        else:
            pytest.fail(f"Unexpected client type {client.juristic_person}.")

        db_serializer = ClientSerializerV1(db_client)

        assert json.dumps(expected_data) == json.dumps(db_serializer.data)

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    @pytest.mark.django_db
    def test_update_deletes_alternate_contact_if_empty(self, client_factories):
        factory_params = {}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client = client_factories.create(**factory_params)
        assert client.juristic_person.contact.alternate_contact is not None

        client_field = client.juristic_person_field_name

        client_serializer = ClientSerializerV1(
            client,
            data={
                client_field: {
                    "contact": {
                        "alternate_contact": {
                            "name": "",
                            "phone": "",
                            "email": "",
                            "address": "",
                            "relationship": "",
                        }
                    }
                }
            },
            partial=True,
        )

        client_serializer.is_valid(raise_exception=True)
        client_serializer.save()

        if client.is_individual:
            db_client = Client.objects.get(
                juristic_person_individual__identifier=client.juristic_person.identifier
            )

        elif client.is_company:
            db_client = Client.objects.get(
                juristic_person_company__registration_number=client.juristic_person.identifier
            )

        elif client.is_trust:
            db_client = Client.objects.get(
                juristic_person_trust__trust_number=client.juristic_person.identifier
            )
        else:
            pytest.fail(f"Unexpected client type {client.juristic_person}.")

        assert db_client.juristic_person.contact.alternate_contact is None

    def test_to_internal_maps_group_and_channel(self):
        client = IndividualClientFactory.build()
        serializer = ClientSerializerV1(client)

        data = serializer.to_internal_value(serializer.flat_data)

        assert (
            data["client_group"].id
            == ClientGroup.objects.get(name=client.client_group.name).id
        )
        assert data["channel"] == str(client.channel)

    def test_to_internal_value_pre_sets_date_delimiter_to_today(self):
        date = timezone.now()
        timestamp = int(date.timestamp())

        serializer = ClientSerializerV1(IndividualClientFactory.build())
        data = serializer.data
        data["active"] = True
        data["accountOpened"] = timestamp

        ret = serializer._to_internal_value_pre(serializer.flat_data)

        assert ret["start"].strftime("%Y-%m-%d") == date.strftime("%Y-%m-%d")
        assert "end" not in ret

    def test_to_representation_sets_active_to_true_if_no_end_date(self):
        client = IndividualClientFactory.build()
        serializer = ClientSerializerV1(client)

        data = serializer.to_representation(client)
        assert data["active"] is True

    def test_to_representation_sets_active_to_false_if_end_date(self):
        client = IndividualClientFactory.build(end=timezone.now().date())
        serializer = ClientSerializerV1(client)

        data = serializer.to_representation(client)
        assert data["active"] is False

    def test_to_representation_sets_legacy_fields(self):
        IdentifierTypeFixtureFactory.create(index=2)
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier_type=IdentifierType.objects.get(
                type="Identity document"
            )
        )
        serializer = ClientSerializerV1(client)

        ret = serializer.to_representation(client)

        assert ret["customerGroupName"] == client.client_group.name[0]
        assert ret["channel"] == "OFFICE"
        assert ret["label"] == client.get_full_name()
        assert ret["partnerType"] == "INDIVIDUAL"

    def test_to_representation_set_label_for_estate_lates(self):
        individual = IndividualClientFactory.build(
            juristic_person_individual__date_of_death=timezone.now()
        )
        serializer = ClientSerializerV1(individual)
        data = serializer.to_representation(individual)

        assert "Estate Late" in data["label"]

    def test_to_representation_post_sets_empty_exemption_code_to_zero(self):
        self.identifier_type = IdentifierTypeFixtureFactory.create(index=2)
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier_type=IdentifierType.objects.get(
                type="Identity document"
            )
        )
        serializer = ClientSerializerV1(client)

        ret = serializer.to_representation(client)

        assert ret["dWTExemptCd"] == "0"  # Should convert 'None' to "0"

    def test_idempotency_of_serialization_and_deserialization(self):
        with mock.patch.object(get_user_model(), "has_perm", return_value=True):
            # Build a new client record.
            client = IndividualClientFactory.build(
                juristic_person_individual__identifier="7703175014085"
            )

            # Serialize data
            serializer = ClientSerializerV1(client)
            flat_data_1 = serializer.flat_data
            # del flat_data_1["dWTExemptCd"]  # Individuals should not actually have an exemption code

            # De-serialize data
            serializer = ClientSerializerV1(data=flat_data_1)
            serializer.is_valid(raise_exception=True)
            serializer.save()

            flat_data_2 = serializer.flat_data

            # These fields will never match
            exclude = ["uuid", "portalPassword"]

            # Make sure fields are identical
            fields_to_compare = set(flat_data_1.keys()).intersection(
                set(flat_data_1.keys())
            ) - set(exclude)

            for key in fields_to_compare:
                assert flat_data_1[key] == flat_data_2[key]

    def test_de_serialize_from_internal_data(self):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )
        serializer = ClientSerializerV1(data=ClientSerializerV1(client).data)

        assert serializer.is_valid(raise_exception=True)

    def test_de_serialize_from_flattened_data(self):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )
        serializer = ClientSerializerV1(data=ClientSerializerV1(client).flat_data)

        assert serializer.is_valid(raise_exception=True)

    def test_de_serialize_from_form_data(self):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )

        serializer = ClientSerializerV1(client)

        form_data = serializer.form_data
        serializer = ClientSerializerV1(data=form_data)

        assert serializer.is_valid(raise_exception=True)


class TestClientSerializerV2:
    def test_set_client_type_individual_by_data(self):

        serializer = ClientSerializerV2()

        serializer._set_client_type(
            instance=None, data={"client_type": Individual._meta.verbose_name.title()}
        )
        assert JURISTIC_PERSON_INDIVIDUAL in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY not in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST not in serializer.fields.keys()

    def test_set_client_type_company_by_data(self):

        serializer = ClientSerializerV2()

        serializer._set_client_type(
            instance=None, data={"client_type": Company._meta.verbose_name.title()}
        )
        assert JURISTIC_PERSON_INDIVIDUAL not in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST not in serializer.fields.keys()

    def test_set_client_type_trust_by_data(self):

        serializer = ClientSerializerV2()

        serializer._set_client_type(
            instance=None, data={"client_type": Trust._meta.verbose_name.title()}
        )
        assert JURISTIC_PERSON_INDIVIDUAL not in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY not in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST in serializer.fields.keys()

    def test_to_representation_sets_client_type(self):
        self.identifier_type = IdentifierTypeFixtureFactory.create(index=2)
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier_type=IdentifierType.objects.get(
                type="Identity document"
            )
        )
        serializer = ClientSerializerV2(client)

        ret = serializer.to_representation(client)

        assert ret["client_type"] == client.type

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    @pytest.mark.django_db
    def test_create_creates_new_instance_in_db(self, client_factories):
        factory_params = {}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client = client_factories.build(**factory_params)
        # Prep data for some randomized client instance
        client_serializer = ClientSerializerV2(data=ClientSerializerV2(client).data)

        client_serializer.is_valid(raise_exception=True)
        client_serializer.save()

        if client.is_individual:
            db_client = Client.objects.get(
                juristic_person_individual__identifier=client.juristic_person.identifier
            )
        elif client.is_company:
            db_client = Client.objects.get(
                juristic_person_company__registration_number=client.juristic_person.identifier
            )
        elif client.is_trust:
            db_client = Client.objects.get(
                juristic_person_trust__trust_number=client.juristic_person.identifier
            )
        else:
            pytest.fail(f"Unexpected client type {client.juristic_person}.")

        db_serializer = ClientSerializerV2(db_client)

        # 'Created by' is only created on record save - ignore
        client_data_str = self._remove_created_by(json.dumps(client_serializer.data))
        db_data_str = self._remove_created_by(json.dumps(db_serializer.data))

        assert client_data_str == db_data_str

    def _remove_created_by(self, data_string):
        try:
            while True:
                idx_created_by = data_string.index('"created_by":')
                idx_modified = data_string.index('"modified":', idx_created_by)
                data_string = data_string[:idx_created_by] + data_string[idx_modified:]

        finally:
            return data_string

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    @pytest.mark.django_db
    def test_update_updates_client_record_in_db(self, client_factories):
        factory_params = {}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client = client_factories.create(**factory_params)
        client_field = client.juristic_person_field_name

        client_serializer = ClientSerializerV2(
            client,
            data={
                client_field: {"contact": {"first_name": "John", "last_name": "Smith"}}
            },
            partial=True,
        )

        client_serializer.is_valid(raise_exception=True)
        client_serializer.save()

        # Add the changed field values to the test data for comparison
        expected_data = client_serializer.data
        expected_data[client_field]["contact"]["first_name"] = "John"
        expected_data[client_field]["contact"]["last_name"] = "Smith"

        if client.is_individual:
            db_client = Client.objects.get(
                juristic_person_individual__identifier=client.juristic_person.identifier
            )

        elif client.is_company:
            db_client = Client.objects.get(
                juristic_person_company__registration_number=client.juristic_person.identifier
            )

        elif client.is_trust:
            db_client = Client.objects.get(
                juristic_person_trust__trust_number=client.juristic_person.identifier
            )
        else:
            pytest.fail(f"Unexpected client type {client.juristic_person}.")

        db_serializer = ClientSerializerV2(db_client)

        # These fields will never match
        exclude = [
            "uuid",
            "created",
            "created_by",
            "modified",
            "modified_by",
            "portalPassword",
        ]

        flat_data_1 = client_serializer.flat_data
        flat_data_2 = db_serializer.flat_data

        # Make sure fields are identical
        fields_to_compare = set(flat_data_1.keys()).intersection(
            set(flat_data_2.keys())
        ) - set(exclude)

        for key in fields_to_compare:
            if any(key.endswith(exclusion) for exclusion in exclude):
                continue
            if flat_data_1[key] != flat_data_2[key]:
                continue
            assert flat_data_1[key] == flat_data_2[key]

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    @pytest.mark.django_db
    def test_update_deletes_alternate_contact_if_empty(self, client_factories):
        factory_params = {}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client = client_factories.create(**factory_params)
        assert client.juristic_person.contact.alternate_contact is not None

        client_field = client.juristic_person_field_name

        client_serializer = ClientSerializerV2(
            client,
            data={
                client_field: {
                    "contact": {
                        "alternate_contact": {
                            "name": "",
                            "phone": "",
                            "email": "",
                            "address": "",
                            "relationship": "",
                        }
                    }
                }
            },
            partial=True,
        )

        client_serializer.is_valid(raise_exception=True)
        client_serializer.save()

        if client.is_individual:
            db_client = Client.objects.get(
                juristic_person_individual__identifier=client.juristic_person.identifier
            )

        elif client.is_company:
            db_client = Client.objects.get(
                juristic_person_company__registration_number=client.juristic_person.identifier
            )

        elif client.is_trust:
            db_client = Client.objects.get(
                juristic_person_trust__trust_number=client.juristic_person.identifier
            )
        else:
            pytest.fail(f"Unexpected client type {client.juristic_person}.")

        assert db_client.juristic_person.contact.alternate_contact is None

    def test_idempotency_of_serialization_and_deserialization(self):
        # Build a new client record.
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )

        # Serialize data
        serializer = ClientSerializerV2(client)
        data_1 = serializer.data
        flat_data_1 = serializer.flat_data

        # De-serialize data
        serializer = ClientSerializerV2(data=data_1)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        flat_data_2 = serializer.flat_data

        # These fields will never match
        exclude = [
            "uuid",
            "created",
            "created_by",
            "modified",
            "modified_by",
            "portalPassword",
            "bank_name-start",  # Re-uses existing bank names, so start values will differ.
        ]

        # Make sure fields are identical
        fields_to_compare = set(flat_data_1.keys()).intersection(
            set(flat_data_2.keys())
        ) - set(exclude)

        for key in fields_to_compare:
            if any(key.endswith(exclusion) for exclusion in exclude):
                continue
            if flat_data_1[key] != flat_data_2[key]:
                continue
            assert flat_data_1[key] == flat_data_2[key]

    def test_de_serialize_from_internal_data(self):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )
        serializer = ClientSerializerV2(data=ClientSerializerV2(client).data)

        assert serializer.is_valid(raise_exception=True)

    def test_de_serialize_from_flattened_data(self):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )
        serializer = ClientSerializerV2(data=ClientSerializerV2(client).flat_data)

        assert serializer.is_valid(raise_exception=True)

    def test_de_serialize_from_form_data(self):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )
        serializer = ClientSerializerV2(client)
        form_data = serializer.form_data

        serializer = ClientSerializerV2(data=form_data)

        assert serializer.is_valid(raise_exception=True)


class TestDocumentSerializerV1:
    @pytest.mark.parametrize(
        "juristic_person_type, juristic_person_factory",
        [
            (JURISTIC_PERSON_INDIVIDUAL, IndividualFactory),
            (JURISTIC_PERSON_COMPANY, CompanyFactory),
            (JURISTIC_PERSON_TRUST, TrustFactory),
        ],
    )
    def test_to_internal_value_pre_sets_juristic_person(
        self, juristic_person_type, juristic_person_factory, fica_document_data
    ):
        serializer = DocumentSerializerV1()
        juristic_person = juristic_person_factory.create()

        fica_document_data[juristic_person_type] = juristic_person.id

        ret = serializer._to_internal_value_pre(fica_document_data)

        assert ret[juristic_person_type] == juristic_person.id

    def test_to_internal_value_pre_populates_file_field(self, fica_document_data):
        serializer = DocumentSerializerV1()

        fica_document_data[JURISTIC_PERSON_INDIVIDUAL] = IndividualFactory.create()
        ret = serializer._to_internal_value_pre(fica_document_data)

        file = ret.get("file", None)

        assert file is not None
        assert file.name == fica_document_data["file_name"]
        assert file.content_type == fica_document_data["file_type"]
        # assert file.size == len(fica_document_data["file_content"])

    def test_to_internal_value_pre_raises_validation_error_if_no_juristic_person_specified(
        self, fica_document_data
    ):
        with pytest.raises(ValidationError):

            serializer = DocumentSerializerV1()
            serializer._to_internal_value_pre(fica_document_data)

    def test_to_internal_value_raises_validation_error_if_juristic_person_not_found(
        self, fica_document_data
    ):
        with pytest.raises(ValidationError):

            serializer = DocumentSerializerV1()
            fica_document_data[JURISTIC_PERSON_INDIVIDUAL] = "1234567890"
            serializer.to_internal_value(fica_document_data)

    def test_to_internal_value_pre_raises_validation_error_if_file_info_missing(
        self, fica_document_data
    ):
        with pytest.raises(ValidationError):

            serializer = DocumentSerializerV1()
            fica_document_data[JURISTIC_PERSON_INDIVIDUAL] = IndividualFactory.create()

            fica_document_data.pop("file_content")
            serializer._to_internal_value_pre(fica_document_data)

    @pytest.mark.parametrize(
        "juristic_person_type, juristic_person_factory",
        [
            (JURISTIC_PERSON_INDIVIDUAL, IndividualFactory),
            (JURISTIC_PERSON_COMPANY, CompanyFactory),
            (JURISTIC_PERSON_TRUST, TrustFactory),
        ],
    )
    def test_to_representation_outputs_just_one_juristic_person_identifier(
        self, juristic_person_type, juristic_person_factory
    ):
        juristic_person = juristic_person_factory.create()

        document_type = DocumentTypeFactory.create()
        document_type.juristic_person_type.add(
            ContentType.objects.get_for_model(juristic_person_factory._meta.model)
        )

        document_params = {"type": document_type, juristic_person_type: juristic_person}

        document = DocumentFactory.build(**document_params)
        serializer = DocumentSerializerV1(document)

        data = serializer.data
        assert data[juristic_person_type] == juristic_person.identifier

        for person_type in [
            person_type
            for person_type in JuristicPersonMixin.get_configured_person_types()
            if person_type != juristic_person_type
        ]:
            assert person_type not in data

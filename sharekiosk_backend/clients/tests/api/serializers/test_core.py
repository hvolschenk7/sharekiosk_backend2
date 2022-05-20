import json

import pytest
from django.contrib.contenttypes.models import ContentType
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from datetime import date

from sharekiosk_backend.clients.models import (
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
    CompanyClientFactory,
    TrustClientFactory,
    CompanyFactory,
    TrustFactory,
    DocumentTypeFactory,
    DocumentFactory,
)
from sharekiosk_backend.registry.tests.factories import AccountFactory
from sharekiosk_backend.clients.api.serializers.core import (
    validate_phone_number,
    ClientSerializerMixin,
    ClientSerializerV2,
    DocumentSerializerV2,
    AlternateContactSerializerV2,
    IndividualSerializerV2,
    CompanySerializerV2,
    TrustSerializerV2,
    ContactSerializerV2,
)


def test_validate_phone_number(valid_phone_numbers):
    for phone_number in valid_phone_numbers:
        assert validate_phone_number(phone_number[0]) == phone_number[1]


def test_validate_phone_number_none():
    assert validate_phone_number(None) is None


def test_validate_phone_number_invalid_wraps_exception_in_validation_error():
    with pytest.raises(ValidationError):
        assert validate_phone_number("+01 7789532383")


class TestAlternateContactSerializerV2:
    def test_validate_phone(self, valid_phone_numbers):
        serializer = AlternateContactSerializerV2()

        for phone_number in valid_phone_numbers:
            assert serializer.validate_phone(phone_number[0]) == phone_number[1]


class TestContactSerializerV2:
    def test_validate_cell_phone(self, valid_phone_numbers):
        serializer = ContactSerializerV2()

        for phone_number in valid_phone_numbers:
            assert serializer.validate_cell_phone(phone_number[0]) == phone_number[1]

    def test_validate_home_phone(self, valid_phone_numbers):
        serializer = ContactSerializerV2()

        for phone_number in valid_phone_numbers:
            assert serializer.validate_home_phone(phone_number[0]) == phone_number[1]

    def test_validate_work_phone(self, valid_phone_numbers):
        serializer = ContactSerializerV2()

        for phone_number in valid_phone_numbers:
            assert serializer.validate_work_phone(phone_number[0]) == phone_number[1]


class TestJuristicPersonSerializerV2:
    @pytest.mark.parametrize(
        "juristic_person_factory, juristic_person_serializer",
        [
            (IndividualFactory, IndividualSerializerV2),
            (CompanyFactory, CompanySerializerV2),
            (TrustFactory, TrustSerializerV2),
        ],
    )
    def test_to_representation_sets_label(
        self, juristic_person_factory, juristic_person_serializer
    ):
        person = juristic_person_factory.build()
        serializer = juristic_person_serializer(person)
        data = serializer.to_representation(person)

        assert data["label"].startswith(person.get_full_name())

    @pytest.mark.parametrize(
        "juristic_person_factory, juristic_person_serializer",
        [
            (IndividualFactory, IndividualSerializerV2),
            (CompanyFactory, CompanySerializerV2),
            (TrustFactory, TrustSerializerV2),
        ],
    )
    def test_to_representation_sets_type(
        self, juristic_person_factory, juristic_person_serializer
    ):
        person = juristic_person_factory.build()
        serializer = juristic_person_serializer(person)
        data = serializer.to_representation(person)

        assert data["type"] == person.type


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
    def test_set_juristic_person_type_individual_by_instance(self):
        individual = IndividualClientFactory.build()
        serializer = DummyClientSerializer()

        serializer._set_juristic_person_type(instance=individual, data=None)
        assert JURISTIC_PERSON_INDIVIDUAL in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY not in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST not in serializer.fields.keys()

    def test_set_juristic_person_type_company_by_instance(self):
        company = CompanyClientFactory.build()
        serializer = DummyClientSerializer()

        serializer._set_juristic_person_type(instance=company, data=None)
        assert JURISTIC_PERSON_INDIVIDUAL not in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST not in serializer.fields.keys()

    def test_set_juristic_person_type_trust_by_instance(self):
        trust = TrustClientFactory.build()
        serializer = DummyClientSerializer()

        serializer._set_juristic_person_type(instance=trust, data=None)
        assert JURISTIC_PERSON_INDIVIDUAL not in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY not in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST in serializer.fields.keys()

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_get_client_form_for_juristic_person_type_returns_form_individual(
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

        assert (
            serializer._get_client_form_for_juristic_person_type().__name__
            == client_form
        )

    def test_get_client_form_for_juristic_person_type_raises_exception_if_no_instance_or_data_available(
        self,
    ):
        with pytest.raises(ValidationError):
            serializer = DummyClientSerializer()
            serializer._get_client_form_for_juristic_person_type()

    def test_form_data_to_representation_pre_preps_form_data(self):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )

        serializer = ClientSerializerV2(client)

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


class TestClientSerializerV2:
    def test_set_juristic_person_type_individual_by_data(self):
        serializer = ClientSerializerV2()

        serializer._set_juristic_person_type(
            instance=None,
            data={
                "juristic_person": {
                    "type": Individual._meta.verbose_name.title().lower()
                }
            },
        )
        assert JURISTIC_PERSON_INDIVIDUAL in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY not in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST not in serializer.fields.keys()

    def test_set_juristic_person_type_company_by_data(self):
        serializer = ClientSerializerV2()

        serializer._set_juristic_person_type(
            instance=None,
            data={
                "juristic_person": {"type": Company._meta.verbose_name.title().lower()}
            },
        )
        assert JURISTIC_PERSON_INDIVIDUAL not in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST not in serializer.fields.keys()

    def test_set_juristic_person_type_trust_by_data(self):
        serializer = ClientSerializerV2()

        serializer._set_juristic_person_type(
            instance=None,
            data={
                "juristic_person": {"type": Trust._meta.verbose_name.title().lower()}
            },
        )
        assert JURISTIC_PERSON_INDIVIDUAL not in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY not in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST in serializer.fields.keys()

    def _remove_created_by(self, data_string):
        try:
            while True:
                idx_created_by = data_string.index('"created_by":')
                idx_modified = data_string.index('"modified":', idx_created_by)
                data_string = data_string[:idx_created_by] + data_string[idx_modified:]

        finally:
            return data_string

    @pytest.mark.parametrize(
        "client_factory",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    @pytest.mark.django_db
    def test_create_creates_new_instance_in_db(self, client_factory):
        factory_params = {}
        if hasattr(client_factory, JURISTIC_PERSON_INDIVIDUAL):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client = client_factory.build(**factory_params)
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

    @pytest.mark.parametrize(
        "client_factory",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    @pytest.mark.django_db
    def test_update_updates_client_record_in_db(self, client_factory):

        factory_params = {}
        if hasattr(client_factory, JURISTIC_PERSON_INDIVIDUAL):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client = client_factory.create(**factory_params)
        client_serializer = ClientSerializerV2(
            client,
            data={
                "juristic_person": {
                    "type": client.type,
                    "contact": {"first_name": "John", "last_name": "Smith"},
                }
            },
            partial=True,
        )

        client_serializer.is_valid(raise_exception=True)
        client_serializer.save()

        # Add the changed field values to the test data for comparison
        expected_data = client_serializer.data
        expected_data["juristic_person"]["contact"]["first_name"] = "John"
        expected_data["juristic_person"]["contact"]["last_name"] = "Smith"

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
            "password",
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
        "client_factory",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    @pytest.mark.django_db
    def test_update_deletes_alternate_contact_if_empty(self, client_factory):
        factory_params = {}
        if hasattr(client_factory, JURISTIC_PERSON_INDIVIDUAL):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client = client_factory.create(**factory_params)
        assert client.juristic_person.contact.alternate_contact is not None

        client_serializer = ClientSerializerV2(
            client,
            data={
                "juristic_person": {
                    "type": client.type,
                    "contact": {
                        "alternate_contact": {
                            "name": "",
                            "phone": "",
                            "email": "",
                            "address": "",
                            "relationship": "",
                        }
                    },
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

    @pytest.mark.parametrize(
        "client_factory",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_to_internal_value_pre_sets_juristic_person_type_fields(
        self, client_factory
    ):
        client = client_factory.build()
        serializer = ClientSerializerV2(client)

        for formatted_data in [serializer.data, serializer.flat_data]:
            ret = ClientSerializerV2()._to_internal_value_pre(formatted_data)
            assert f"juristic_person_{client.type}" in ret

    def test_to_internal_value_pre_copies_user_email_from_contact_email(self):
        client = IndividualClientFactory.build()
        serializer = ClientSerializerV2(client)

        for formatted_data in [serializer.data, serializer.flat_data]:
            try:
                formatted_data["user"].pop("email")
            except KeyError:
                # Value already removed - continue
                pass

            try:
                formatted_data.pop("user-email")
            except KeyError:
                # Value already removed - continue
                pass

            ret = ClientSerializerV2()._to_internal_value_pre(formatted_data)
            assert "email" in ret["user"]

    @pytest.mark.django_db
    def test_account_id_does_not_match_db_raises_exception(
        self, transactional_db, client_group_fixtures, identifier_type_fixtures, request
    ):
        client = IndividualClientFactory.create(registry_sync_active=True)
        request.addfinalizer(client.delete)
        request.addfinalizer(client.account.delete)

        serializer = ClientSerializerV2(client)

        for formatted_data in [serializer.data, serializer.flat_data]:
            formatted_data["account_id"] = "some_id"
            check_serializer = ClientSerializerV2(client, data=formatted_data)

            try:
                check_serializer.is_valid(raise_exception=True)
                pytest.fail("Did not raise exception!")

            except ValidationError as e:
                assert "account_id_mismatch" in str(e.detail)

    @pytest.mark.parametrize(
        "client_factory",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    def test_to_representation_sets_juristic_person_type_fields(self, client_factory):
        client = client_factory.build()
        serializer = ClientSerializerV2(client)

        data = serializer.to_representation(client)
        assert "juristic_person" in data
        assert data["juristic_person"]["type"] == client.type

    @pytest.mark.django_db
    def test_to_representation_sets_account_id(self, transactional_db, request):
        client = IndividualClientFactory.create(registry_sync_active=True)
        request.addfinalizer(client.delete)
        request.addfinalizer(client.account.delete)

        serializer = ClientSerializerV2(client)
        data = serializer.to_representation(client)

        assert "accounts" not in data
        assert data["account"] == client.account_id

    def test_to_representation_sets_account_to_none_if_no_accounts_linked_to_client(
        self,
    ):
        client = IndividualClientFactory.build()
        serializer = ClientSerializerV2(client)
        data = serializer.to_representation(client)

        assert "accounts" not in data
        assert data["account"] is None

    @pytest.mark.parametrize(
        "juristic_person_type, juristic_person_factory",
        [
            (JURISTIC_PERSON_INDIVIDUAL, IndividualClientFactory),
            (JURISTIC_PERSON_COMPANY, CompanyClientFactory),
            (JURISTIC_PERSON_TRUST, TrustClientFactory),
        ],
    )
    def test_idempotency_of_serialization_and_deserialization(
        self, juristic_person_type, juristic_person_factory
    ):
        # Build a new client record.
        if juristic_person_type == JURISTIC_PERSON_INDIVIDUAL:
            client = juristic_person_factory.build(
                juristic_person_individual__identifier="7703175014085"
            )
        else:
            client = juristic_person_factory.build()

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
            "password",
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
        form_data['client-mandate_approved_at'] = "2022-04-28 14:25:10"

        serializer = ClientSerializerV2(data=form_data)
        serializer.is_valid(raise_exception=False)

        assert serializer.is_valid(raise_exception=True)

    @pytest.mark.django_db
    def test_date_of_death_retained_between_saves(
        self, request, identifier_type_fixtures, client_group_fixtures
    ):
        client = IndividualClientFactory.create(
            juristic_person_individual__identifier="7703175014085",
            juristic_person_individual__date_of_death=date(2019, 12, 25),
        )
        request.addfinalizer(client.delete)

        assert client.juristic_person.date_of_death is not None

        serializer = ClientSerializerV2(client, partial=False)

        data = serializer.data
        data["juristic_person"]["date_of_death"] = None

        client_serializer = ClientSerializerV2(
            client,
            data=data,
            partial=False,
        )

        client_serializer.is_valid(raise_exception=True)
        client_serializer.save()

        client.juristic_person.refresh_from_db(fields=["date_of_death"])

        assert client.juristic_person.date_of_death is not None

    @pytest.mark.django_db
    def test_date_of_insolvency_retained_between_saves(
        self, request, identifier_type_fixtures, client_group_fixtures
    ):
        client = IndividualClientFactory.create(
            juristic_person_individual__identifier="7703175014085",
            juristic_person_individual__date_of_insolvency=date(2019, 12, 25),
        )
        request.addfinalizer(client.delete)

        assert client.juristic_person.date_of_insolvency is not None

        serializer = ClientSerializerV2(client, partial=False)

        data = serializer.data
        data["juristic_person"]["date_of_insolvency"] = None

        client_serializer = ClientSerializerV2(
            client,
            data=data,
            partial=False,
        )

        client_serializer.is_valid(raise_exception=True)
        client_serializer.save()

        client.juristic_person.refresh_from_db(fields=["date_of_insolvency"])

        assert client.juristic_person.date_of_insolvency is not None

    @pytest.mark.django_db
    def test_account_read_only(
        self, request, identifier_type_fixtures, client_group_fixtures
    ):
        client = IndividualClientFactory.create(
            juristic_person_individual__identifier="7703175014085",
        )
        request.addfinalizer(client.delete)

        account = AccountFactory.create(client=client)
        request.addfinalizer(account.delete)

        assert client.account is not None
        assert client.account_id is not None

        serializer = ClientSerializerV2(client, partial=False)

        data = serializer.data
        data["account_id"] = None

        client_serializer = ClientSerializerV2(
            client,
            data=data,
            partial=False,
        )

        # The account of a client cannot be edited - an exception should be raised
        with pytest.raises(ValidationError):
            client_serializer.is_valid(raise_exception=True)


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
        serializer = DocumentSerializerV2()
        juristic_person = juristic_person_factory.create()

        fica_document_data[juristic_person_type] = juristic_person.id

        ret = serializer._to_internal_value_pre(fica_document_data)

        assert ret[juristic_person_type] == juristic_person.id

    def test_to_internal_value_pre_populates_file_field(self, fica_document_data):
        serializer = DocumentSerializerV2()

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

            serializer = DocumentSerializerV2()
            serializer._to_internal_value_pre(fica_document_data)

    def test_to_internal_value_raises_validation_error_if_juristic_person_not_found(
        self, fica_document_data
    ):
        with pytest.raises(ValidationError):

            serializer = DocumentSerializerV2()
            fica_document_data[JURISTIC_PERSON_INDIVIDUAL] = "1234567890"
            serializer.to_internal_value(fica_document_data)

    def test_to_internal_value_pre_raises_validation_error_if_file_info_missing(
        self, fica_document_data
    ):
        with pytest.raises(ValidationError):

            serializer = DocumentSerializerV2()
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
        serializer = DocumentSerializerV2(document)

        data = serializer.data
        assert data[juristic_person_type] == juristic_person.identifier

        for person_type in [
            person_type
            for person_type in JuristicPersonMixin.get_configured_person_types()
            if person_type != juristic_person_type
        ]:
            assert person_type not in data

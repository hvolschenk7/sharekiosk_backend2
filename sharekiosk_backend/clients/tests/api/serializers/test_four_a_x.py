from collections import Mapping
from decimal import Decimal

import pytest
from rest_framework.exceptions import ValidationError

from sharekiosk_backend.clients.api.serializers.four_a_x import (
    _get_identifier_type_mappings,
    get_identifier_type_id,
    get_identifier_type_representation,
    _get_client_group_mappings,
    get_client_group_id,
    get_client_group_representation,
    ContactSerializer4AX,
    ResidentialAddressSerializer4AX,
    PostalAddressSerializer4AX,
    IndividualSerializer4AX,
    ClientSerializer4AX,
    CompanySerializer4AX,
    TrustSerializer4AX,
    BankAccountSerializer4AX,
    AddressSerializerMixin,
    CashInstructionSerializer4AX,
)
from sharekiosk_backend.clients.models import (
    IdentifierType,
    ClientGroup,
    JURISTIC_PERSON_INDIVIDUAL,
    JURISTIC_PERSON_COMPANY,
    JURISTIC_PERSON_TRUST,
)
from sharekiosk_backend.clients.tests.factories import (
    IdentifierTypeFactory,
    ClientGroupFixtureFactory,
    IndividualFactory,
    CompanyFactory,
    TrustFactory,
    ResidentialAddressFactory,
    PostalAddressFactory,
    IndividualClientFactory,
    CompanyClientFactory,
    TrustClientFactory,
    BankAccountFactory,
    CashInstructionFactory,
)


def test_get_identifier_type_mappings(identifier_type_fixtures):

    mappings = _get_identifier_type_mappings()
    assert len(mappings) == 3

    assert all(code in mappings for code in [1, 2, 4])

    id_doc = IdentifierType.objects.get(type="Identity document")
    assert mappings[1] == (id_doc.id, id_doc.type)


def test_get_identifier_type_mappings_missing_db_names_raises_exception(
    identifier_type_fixtures,
):
    with pytest.raises(ValidationError):
        _get_identifier_type_mappings(
            mappings=((1, "Identity document"), (2, "International passport"))
        )


def test_get_identifier_type_id_object():
    IdentifierTypeFactory.create()

    object_ = next(IdentifierType.objects.iterator())
    assert get_identifier_type_id(object_) == object_.id


def test_get_identifier_type_id_does_not_exist(identifier_type_fixtures):
    with pytest.raises(ValidationError):
        get_identifier_type_id("XYZ")


def test_get_identifier_type_id_driver(identifier_type_fixtures):
    object_id = get_identifier_type_id(4)
    assert IdentifierType.objects.get(id=object_id).type == "Driver's license"


def test_get_identifier_type_id_driver_full_text(identifier_type_fixtures):
    object_id = get_identifier_type_id("Driver's license")
    assert IdentifierType.objects.get(id=object_id).type == "Driver's license"


def test_get_identifier_type_id_id_document(identifier_type_fixtures):
    object_id = get_identifier_type_id(1)
    assert IdentifierType.objects.get(id=object_id).type == "Identity document"


def test_get_identifier_type_id_id_document_full_text(identifier_type_fixtures):
    object_id = get_identifier_type_id("Identity document")
    assert IdentifierType.objects.get(id=object_id).type == "Identity document"


def test_get_identifier_type_id_passport(identifier_type_fixtures):
    object_id = get_identifier_type_id(2)
    assert IdentifierType.objects.get(id=object_id).type == "International passport"


def test_get_identifier_type_id_passport_full_text(identifier_type_fixtures):
    object_id = get_identifier_type_id("International passport")
    assert IdentifierType.objects.get(id=object_id).type == "International passport"


def test_get_identifier_type_id_representation_driver_object(identifier_type_fixtures):
    id_type = IdentifierType.objects.get(type="Driver's license")
    assert get_identifier_type_representation(id_type) == 4


def test_get_identifier_type_id_representation_driver_full_text(
    identifier_type_fixtures,
):
    id_type = IdentifierType.objects.get(type="Driver's license").type
    assert get_identifier_type_representation(id_type) == 4


def test_get_identifier_type_id_representation_id_document_full_text(
    identifier_type_fixtures,
):
    id_type = IdentifierType.objects.get(type="Identity document").type
    assert get_identifier_type_representation(id_type) == 1


def test_get_identifier_type_id_representation_passport_full_text(
    identifier_type_fixtures,
):
    id_type = IdentifierType.objects.get(type="International passport").type
    assert get_identifier_type_representation(id_type) == 2


def test_get_identifier_type_id_representation_does_not_exist(identifier_type_fixtures):
    with pytest.raises(ValidationError):
        id_type = IdentifierTypeFactory.build(type="some new type").type
        get_identifier_type_representation(id_type)


def test_get_client_group_mappings(client_group_fixtures):
    mappings = _get_client_group_mappings()
    assert len(mappings) == 3

    assert all(code in mappings for code in [0, 1, 2])


def test_get_client_group_mappings_missing_db_names_raises_exception(
    client_group_fixtures,
):
    with pytest.raises(ValidationError):
        _get_client_group_mappings(mappings=((0, "Private"), (1, "Institutional")))


def test_get_client_group_id_object():
    ClientGroupFixtureFactory.create()

    object_ = next(ClientGroup.objects.iterator())
    assert get_client_group_id(object_) == object_.id


def test_get_client_group_mapping_id_regular(client_group_fixtures):
    client_group = ClientGroup.objects.get(name="Regular")
    assert get_client_group_id(2) == client_group.id
    assert get_client_group_id("Regular") == client_group.id


def test_get_client_group_mapping_id_private(client_group_fixtures):
    client_group = ClientGroup.objects.get(name="Private")
    assert get_client_group_id(0) == client_group.id
    assert get_client_group_id("Private") == client_group.id


def test_get_client_group_mapping_id_institutional(client_group_fixtures):
    client_group = ClientGroup.objects.get(name="Institutional")
    assert get_client_group_id(1) == client_group.id
    assert get_client_group_id("Institutional") == client_group.id


def test_get_client_group_representation_object(client_group_fixtures):
    client_group = ClientGroup.objects.get(name="Regular")
    assert get_client_group_representation(client_group) == 2


def test_get_client_group_representation_regular(client_group_fixtures):
    client_group = ClientGroup.objects.get(name="Regular")
    assert get_client_group_representation(client_group.name) == 2


def test_get_client_group_representation_private(client_group_fixtures):
    client_group = ClientGroup.objects.get(name="Private")
    assert get_client_group_representation(client_group.name) == 0


def test_get_client_group_representation_institutional(client_group_fixtures):
    client_group = ClientGroup.objects.get(name="Institutional")
    assert get_client_group_representation(client_group.name) == 1


def test_get_client_group_mapping_invalid_raises_exception(client_group_fixtures):
    with pytest.raises(ValidationError):
        get_client_group_id("invalid")


class TestBankAccountSerializer4AX:
    def test_to_internal_value_pre_workaround_nests_bank_name(self):
        bank_account = BankAccountFactory.build()
        serializer = BankAccountSerializer4AX(bank_account)

        for formatted_data in [serializer.data, serializer.flat_data]:
            assert isinstance(
                BankAccountSerializer4AX()._to_internal_value_pre(data=formatted_data)[
                    "bank_name"
                ],
                Mapping,
            )

    def test_to_representation_post_workaround_un_nests_bank_name(self):
        serializer = BankAccountSerializer4AX()
        bank_account = BankAccountFactory.build()

        assert isinstance(
            serializer._to_representation_post(
                data=BankAccountSerializer4AX(bank_account).data
            )["bank_name"],
            str,
        )


class TestContactSerializer4AX:
    def test_validate_cell_phone(self, valid_phone_numbers):
        serializer = ContactSerializer4AX()

        for phone_number in valid_phone_numbers:
            assert serializer.validate_cell_phone(phone_number[0]) == phone_number[1]


class TestJuristicPersonSerializer4AX:
    @pytest.mark.parametrize(
        "juristic_person_factory, juristic_person_serializer",
        [
            (IndividualFactory, IndividualSerializer4AX),
            (CompanyFactory, CompanySerializer4AX),
            (TrustFactory, TrustSerializer4AX),
        ],
    )
    def test_to_internal_value_pre_converts_fica_compliant_to_boolean(
        self,
        juristic_person_factory,
        juristic_person_serializer,
        identifier_type_fixtures,
    ):
        person = juristic_person_factory.build()
        serializer = juristic_person_serializer(person)

        for formatted_data in [serializer.data, serializer.flat_data]:
            ret = juristic_person_serializer()._to_internal_value_pre(
                data=formatted_data
            )

            assert ret["fica_compliant"] == (True if person.fica_compliant else False)

    @pytest.mark.parametrize(
        "juristic_person_factory, juristic_person_serializer",
        [
            (IndividualFactory, IndividualSerializer4AX),
            (CompanyFactory, CompanySerializer4AX),
            (TrustFactory, TrustSerializer4AX),
        ],
    )
    def test_to_representation_post_converts_fica_status_to_integer(
        self,
        juristic_person_factory,
        juristic_person_serializer,
        identifier_type_fixtures,
    ):
        person = juristic_person_factory.build()
        serializer = juristic_person_serializer()
        ret = serializer.to_representation(person)

        assert ret["fica_status"] == (1 if person.fica_compliant else 0)


class TestAddressSerializerMixin:
    def test_split_line_cleans_and_splits_address_lines(self):

        assert AddressSerializerMixin.split_address_line("line one  ,  line two  ") == (
            "line one",
            "line two",
        )

        assert AddressSerializerMixin.split_address_line(
            "line one, line two,    line three  "
        ) == ("line one, line two", "line three")

    def test_combine_lines_cleans_and_combines_address_lines(self):

        assert (
            AddressSerializerMixin.combine_address_lines("line one  ", "  , line two  ")
            == "line one, line two"
        )

        assert (
            AddressSerializerMixin.combine_address_lines(
                "line one, line two", "   line three,  "
            )
            == "line one, line two, line three"
        )

    def test_line_split_and_combine_is_idempotent(self):
        combined_line = "line one, line two"
        messy_combined_line = "line one  ,  line two"
        split_line = ("line one", "line two")
        messy_split_line = ("line one  ", "  line two")

        assert AddressSerializerMixin.split_address_line(combined_line) == split_line
        assert (
            AddressSerializerMixin.split_address_line(messy_combined_line) == split_line
        )
        assert (
            AddressSerializerMixin.combine_address_lines(*split_line) == combined_line
        )
        assert (
            AddressSerializerMixin.combine_address_lines(*messy_split_line)
            == combined_line
        )

        combined_line = "line one, line two, line three"
        messy_combined_line = "line one, line two,   line three  "
        split_line = ("line one, line two", "line three")
        messy_split_line = ("line one, line two", "   line three  ")

        assert AddressSerializerMixin.split_address_line(combined_line) == split_line
        assert (
            AddressSerializerMixin.split_address_line(messy_combined_line) == split_line
        )
        assert (
            AddressSerializerMixin.combine_address_lines(*split_line) == combined_line
        )
        assert (
            AddressSerializerMixin.combine_address_lines(*messy_split_line)
            == combined_line
        )

    @pytest.mark.parametrize(
        "address_factory, address_serializer",
        [
            (ResidentialAddressFactory, ResidentialAddressSerializer4AX),
            (PostalAddressFactory, PostalAddressSerializer4AX),
        ],
    )
    def test_to_internal_value_pre_splits_up_address_lines(
        self, address_factory, address_serializer
    ):
        address = address_factory.build(
            line_1="Address Line One,", line_2="Address Line Two ,"
        )
        serializer = address_serializer(address)

        for formatted_data in [serializer.data, serializer.flat_data]:
            address_data = address_serializer()._to_internal_value_pre(
                data=formatted_data
            )
            assert address_data["line_1"] == "Address Line One"
            assert address_data["line_2"] == "Address Line Two"

    @pytest.mark.parametrize(
        "address_factory, address_serializer",
        [
            (ResidentialAddressFactory, ResidentialAddressSerializer4AX),
            (PostalAddressFactory, PostalAddressSerializer4AX),
        ],
    )
    def test_to_representation_concatenates_address_lines(
        self, address_factory, address_serializer
    ):
        address = address_factory.build(
            line_1="Address Line One,", line_2="Address Line Two ,"
        )
        ret = address_serializer().to_representation(address)

        assert (
            ret[address_serializer.Meta.field_mappings["line_1"]]
            == "Address Line One, Address Line Two"
        )
        assert not any(line_name in ret for line_name in ("line_1", "line_2"))


class TestIndividualSerializer4AX:
    def test_to_internal_value_pre_removes_investor_type(
        self, identifier_type_fixtures
    ):
        individual = IndividualFactory.build(
            identifier_type=IdentifierType.objects.get(type="Identity document")
        )
        serializer = IndividualSerializer4AX(individual)

        for formatted_data in [serializer.data, serializer.flat_data]:
            assert "investor_type" not in IndividualSerializer4AX()._to_internal_value_pre(
                data=formatted_data
            )

    def test_to_internal_value_pre_maps_identifier_type(self, identifier_type_fixtures):
        individual = IndividualFactory.build(
            identifier_type=IdentifierType.objects.get(type="Identity document")
        )
        serializer = IndividualSerializer4AX(individual)

        for formatted_data in [serializer.data, serializer.flat_data]:
            assert (
                IndividualSerializer4AX()._to_internal_value_pre(data=formatted_data)[
                    "identifier_type"
                ]
                == individual.identifier_type_id
            )

    def test_to_internal_value_pre_converts_date_of_birth_to_date(
        self, identifier_type_fixtures
    ):
        individual = IndividualFactory.build(
            identifier_type=IdentifierType.objects.get(type="Identity document")
        )
        serializer = IndividualSerializer4AX(individual)

        for formatted_data in [serializer.data, serializer.flat_data]:
            assert (
                IndividualSerializer4AX()._to_internal_value_pre(data=formatted_data)[
                    "date_of_birth"
                ]
                == individual.date_of_birth
            )

    def test_to_representation_sets_investor_type(self, identifier_type_fixtures):
        serializer = IndividualSerializer4AX()
        individual = IndividualFactory.build(
            identifier_type=IdentifierType.objects.get(type="Identity document")
        )

        assert serializer.to_representation(individual)["investor_type"] == 0

    def test_to_representation_maps_identifier_type(self, identifier_type_fixtures):
        serializer = IndividualSerializer4AX()
        individual = IndividualFactory.build(
            identifier_type=IdentifierType.objects.get(type="Identity document")
        )

        assert serializer.to_representation(individual)["id_type"] == 1

    def test_to_representation_converts_date_of_birth_to_milliseconds(
        self, identifier_type_fixtures
    ):
        serializer = IndividualSerializer4AX()
        individual = IndividualFactory.build(
            identifier_type=IdentifierType.objects.get(type="Identity document")
        )

        assert serializer.to_representation(individual)["date_of_birth"] == 227404800000


class TestCashInstructionSerializer4AX:
    def test_to_internal_value_pre_multiple_items_raises_exception(self):
        serializer = CashInstructionSerializer4AX()

        data = {
            "items": [{}, {}],
        }

        try:
            serializer._to_internal_value_pre(data=data)
            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert "too_many_instructions" in str(e.detail)

    def test_to_internal_value_pre_unpacks_item(self):
        serializer = CashInstructionSerializer4AX()

        data = {
            "reject_text": "",
            "id": "59",
            "reference_id": "DZNBYCEvWrZR2YJnEqieZU",
            "amount": 120,
            "type": 0,
            "status": 0,
            "is_removed": False,
            "reject_reason": 0,
            "items": [
                {
                    "account_id": "dc9c06cb8bdb4502801334a84c2305a6",
                    "id": "60",
                    "transaction_instruction_id": "59",
                    "amount": 120,
                    "broker_reference_id": "DZNBYCEvWrZR2YJnEqieZU",
                }
            ],
        }

        ret = serializer._to_internal_value_pre(data)

        transaction_item = data["items"][0]
        assert ret["account"] == transaction_item["account_id"]
        assert ret["registry_id"] == transaction_item["id"]
        assert ret["reference"] == transaction_item["broker_reference_id"]

    def test_to_internal_value_pre_no_type_mapping_raises_exception(self):
        serializer = CashInstructionSerializer4AX()

        data = {
            "items": [{"type": "invalid_type"}],
        }

        try:
            serializer._to_internal_value_pre(data=data)
            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert "invalid_instruction_type" in str(e.detail)

    def test_to_internal_value_pre_no_status_mapping_raises_exception(self):
        serializer = CashInstructionSerializer4AX()

        data = {
            "items": [{"type": 1, "status": "invalid_status"}],
        }

        try:
            serializer._to_internal_value_pre(data=data)
            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert "invalid_status_code" in str(e.detail)

    # TODO: Need sample results for this test
    @pytest.mark.skip(
        "Get registry to reject instruction to obtain API response for testing"
    )
    def test_to_internal_value_pre_sets_rejection_reason(self):
        pass

    def test_to_representation_creates_item_list(self):
        serializer = CashInstructionSerializer4AX()
        instruction = CashInstructionFactory.build()

        ret = serializer.to_representation(instruction)

        assert len(ret["items"]) == 1

        item = ret["items"][0]

        assert item["account"] == instruction.account_id
        assert Decimal(item["amount"]) == instruction.amount

        # Rename reference and copy it down to items
        assert "broker_reference_id" not in ret
        assert item["broker_reference_id"] == instruction.reference


class TestCompanySerializer4AX:
    def test_to_representation_sets_statically_mapped_field(self):
        serializer = CompanySerializer4AX()
        company = CompanyFactory.build()

        ret = serializer.to_representation(company)

        assert ret["investor_type"] == 1
        assert ret["id_type"] == 3
        assert ret["corporation_type"] == 3


class TestTrustSerializer4AX:
    def test_to_representation_sets_statically_mapped_field(self):
        serializer = TrustSerializer4AX()
        trust = TrustFactory.build()

        ret = serializer.to_representation(trust)

        assert ret["investor_type"] == 1
        assert ret["id_type"] == 4
        assert ret["corporation_type"] == 5


class TestClientSerializer4AX:
    def test_flat_data_workaround_resolves_address_field_name_conflicts(
        self, identifier_type_fixtures, client_group_fixtures
    ):
        serializer = ClientSerializer4AX(IndividualClientFactory.build())

        assert all(
            prefix not in serializer.flat_data
            for prefix in ["residential_address-", "postal_address-"]
        )

    def test_set_juristic_person_type_individual_by_data(self):
        serializer = ClientSerializer4AX()

        serializer._set_juristic_person_type(
            instance=None, data={"juristic_person_individual": {"investor_type": 0}}
        )
        assert JURISTIC_PERSON_INDIVIDUAL in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY not in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST not in serializer.fields.keys()

    def test_set_juristic_person_type_company_by_data(self):
        serializer = ClientSerializer4AX()

        serializer._set_juristic_person_type(
            instance=None,
            data={
                "juristic_person_individual": {
                    "investor_type": 1,
                    "corporation_type": 0,
                }
            },
        )
        assert JURISTIC_PERSON_INDIVIDUAL not in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST not in serializer.fields.keys()

    def test_set_juristic_person_type_trust_by_data(self):
        serializer = ClientSerializer4AX()

        serializer._set_juristic_person_type(
            instance=None,
            data={
                "juristic_person_individual": {
                    "investor_type": 1,
                    "corporation_type": 5,
                }
            },
        )
        assert JURISTIC_PERSON_INDIVIDUAL not in serializer.fields.keys()
        assert JURISTIC_PERSON_COMPANY not in serializer.fields.keys()
        assert JURISTIC_PERSON_TRUST in serializer.fields.keys()

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    @pytest.mark.django_db
    def test_create_raises_exception(
        self, client_factories, client_group_fixtures, identifier_type_fixtures
    ):
        factory_params = {}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client = client_factories.build(**factory_params)
        # Prep data for some randomized client instance
        client_serializer = ClientSerializer4AX(data=ClientSerializer4AX(client).data)

        client_serializer.is_valid(raise_exception=True)

        with pytest.raises(NotImplementedError):
            client_serializer.save()

    @pytest.mark.parametrize(
        "client_factories",
        [IndividualClientFactory, CompanyClientFactory, TrustClientFactory],
    )
    @pytest.mark.django_db
    def test_update_raises_exception(self, client_factories):
        factory_params = {}
        if hasattr(client_factories, JURISTIC_PERSON_INDIVIDUAL):
            factory_params[
                f"{JURISTIC_PERSON_INDIVIDUAL}__identifier"
            ] = "7703175014085"

        client = client_factories.create(**factory_params)
        client_field = client.juristic_person_field_name

        client_serializer = ClientSerializer4AX(
            client,
            data={
                client_field: {"contact": {"first_name": "John", "last_name": "Smith"}}
            },
            partial=True,
        )

        client_serializer.is_valid(raise_exception=True)

        with pytest.raises(NotImplementedError):
            client_serializer.save()

    def test_to_internal_value_pre_workaround_resolves_address_field_name_conflicts(
        self, client_group_fixtures, identifier_type_fixtures
    ):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )
        serializer = ClientSerializer4AX(client)

        for formatted_data in [serializer.data, serializer.flat_data]:
            ret = ClientSerializer4AX()._to_internal_value_pre(data=formatted_data)

            assert (
                ret["juristic_person_individual"]["residential_address"]["line_1"]
                == client.juristic_person.residential_address.line_1
            )

            assert (
                ret["juristic_person_individual"]["postal_address"]["line_1"]
                == client.juristic_person.postal_address.line_1
            )

    def test_to_internal_value_pre_sets_client_group_code_id(
        self, client_group_fixtures, identifier_type_fixtures
    ):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )
        serializer = ClientSerializer4AX(client)

        for formatted_data in [serializer.data, serializer.flat_data]:
            ret = ClientSerializer4AX()._to_internal_value_pre(data=formatted_data)

            assert ret["client_group"] == client.client_group_id

    @pytest.mark.django_db
    def test_account_id_does_not_match_db_raises_exception(
        self, transactional_db, client_group_fixtures, identifier_type_fixtures, request
    ):
        client = IndividualClientFactory.create(
            juristic_person_individual__fica_compliant=True
        )
        request.addfinalizer(client.delete)
        request.addfinalizer(client.account.delete)

        serializer = ClientSerializer4AX(client)

        for formatted_data in [serializer.data, serializer.flat_data]:
            formatted_data["account_id"] = "some_id"
            check_serializer = ClientSerializer4AX(client, data=formatted_data)

            try:
                check_serializer.is_valid(raise_exception=True)
                pytest.fail("Did not raise exception!")

            except ValidationError as e:
                assert "account_id_mismatch" in str(e.detail)

    def test_to_representation_maps_client_group_code(
        self, client_group_fixtures, identifier_type_fixtures
    ):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )
        serializer = ClientSerializer4AX()
        assert serializer.to_representation(client)[
            "client_group_code"
        ] == get_client_group_representation(client.client_group)

    @pytest.mark.django_db
    def test_to_representation_sets_account_id(
        self, transactional_db, client_group_fixtures, identifier_type_fixtures, request
    ):
        client = IndividualClientFactory.create(
            juristic_person_individual__fica_compliant=True
        )
        request.addfinalizer(client.delete)
        request.addfinalizer(client.account.delete)

        serializer = ClientSerializer4AX(client)
        data = serializer.to_representation(client)

        assert "accounts" not in data
        assert data["account_id"] == client.account_id

    def test_to_representation_sets_account_to_none_if_no_accounts_linked_to_client(
        self, client_group_fixtures, identifier_type_fixtures
    ):
        client = IndividualClientFactory.build()
        serializer = ClientSerializer4AX(client)
        data = serializer.to_representation(client)

        assert "accounts" not in data
        assert data["account_id"] is None

    def test_de_serialize_from_internal_data(
        self, client_group_fixtures, identifier_type_fixtures
    ):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )
        serializer = ClientSerializer4AX(data=ClientSerializer4AX(client).data)

        assert serializer.is_valid(raise_exception=True)

    def test_de_serialize_from_flattened_data(
        self, client_group_fixtures, identifier_type_fixtures
    ):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )
        serializer = ClientSerializer4AX(data=ClientSerializer4AX(client).flat_data)

        assert serializer.is_valid(raise_exception=True)

    def test_de_serialize_from_form_data(
        self, client_group_fixtures, identifier_type_fixtures
    ):
        client = IndividualClientFactory.build(
            juristic_person_individual__identifier="7703175014085"
        )
        serializer = ClientSerializer4AX(client)
        form_data = serializer.form_data

        serializer = ClientSerializer4AX(data=form_data)

        assert serializer.is_valid(raise_exception=True)

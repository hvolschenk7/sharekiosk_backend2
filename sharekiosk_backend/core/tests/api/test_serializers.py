import pytest
from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework.exceptions import ErrorDetail

from sharekiosk_backend.clients.models import Bank
from sharekiosk_backend.clients.tests.factories import BankFactory
from sharekiosk_backend.core.models import ConnectionStatus
from sharekiosk_backend.core.tests.api.factories import (
    DummyModel,
    DummyNestingModel,
    DummyNestingModelFactory,
    DummyRelatedModel,
)
from sharekiosk_backend.core.tests.factories import ConnectionStatusFactory
from sharekiosk_backend.users.models import User
from sharekiosk_backend.users.tests.factories import UserFactory
from ...api.serializers import (
    FlatJSONSerializer,
    UpdateOrCreateSerializer,
    get_error_details,
    NoneToBlankSerializerMixin,
)


def test_get_error_details():
    errors = {
        "field_1": {
            "nested_field_1": [
                ErrorDetail("nested_error_1_1", code="nested_code_1_1"),
                ErrorDetail("nested_error_1_2", code="nested_code_1_2"),
            ]
        },
        "field_2": [
            ErrorDetail("error_2_1", code="code_2_1"),
            ErrorDetail("error_2_2", code="code_2_2"),
        ],
    }

    details = get_error_details(errors)

    assert len(details) == 4
    assert details[0]["code"] == "nested_code_1_1"
    assert details[1]["detail"] == "field_1: nested_field_1: nested_error_1_2"
    assert details[2]["detail"] == "field_2: error_2_1"


class DummySerializer(
    FlatJSONSerializer, NoneToBlankSerializerMixin, serializers.ModelSerializer
):
    class Meta:
        model = DummyModel
        fields = ("field_a", "field_2", "field_c")


class DummyBrokenInheritanceSerializer(
    NoneToBlankSerializerMixin, serializers.ModelSerializer
):
    class Meta:
        model = DummyModel
        fields = ("field_a", "field_2", "field_c")


class DummyRelatedSerializer(FlatJSONSerializer, serializers.ModelSerializer):
    field_4 = serializers.CharField(max_length=20)

    class Meta:
        model = DummyRelatedModel
        fields = ("field_4",)


class DummyFlatJSONSerializer(FlatJSONSerializer, serializers.ModelSerializer):

    nested = DummySerializer()
    related_models = DummyRelatedSerializer(many=True, allow_null=True, required=False)

    class Meta:
        model = DummyNestingModel
        fields = ("field_1", "field_2", "field_3", "nested", "related_models")

    def _form_data_to_representation_pre(self, form_data):
        return form_data


class DummyBrokenInheritanceFlatJSONSerializer(
    FlatJSONSerializer, serializers.ModelSerializer
):

    nested = DummyBrokenInheritanceSerializer()

    class Meta:
        model = DummyNestingModel
        fields = ("nested",)


class TestFlatJSONSerializer:
    def test_init_checks_all_fields_inherit_from_FlatJSONSerializer(self, data):
        with pytest.raises(TypeError):
            DummyBrokenInheritanceFlatJSONSerializer()

    def test_to_internal_value_pre_no_op_already_nested_json_data(self, data):
        serializer = DummyFlatJSONSerializer()
        internal_data = FlatJSONSerializer._to_internal_value_pre(serializer, data)

        assert internal_data == data

    def test_to_internal_value_pre_nests_flat_json_data(self, data, flattened_data):
        serializer = DummyFlatJSONSerializer()
        internal_data = FlatJSONSerializer._to_internal_value_pre(
            serializer, flattened_data
        )

        del data["related_models"]  # Don't know how to mock a ListSerializer :(

        assert internal_data == data

    def test_to_internal_value_pre_nests_prefixed_json_data(
        self, data, flattened_data_prefix
    ):
        serializer = DummyFlatJSONSerializer()
        internal_data = FlatJSONSerializer._to_internal_value_pre(
            serializer, flattened_data_prefix
        )

        del data["related_models"]  # Don't know how to mock a ListSerializer :(

        assert internal_data == data

    def test_to_internal_value_pre_nests_form_json_data(self, data, form_data):
        serializer = DummyFlatJSONSerializer()
        internal_data = FlatJSONSerializer._to_internal_value_pre(serializer, form_data)

        del data["related_models"]  # Don't know how to mock a ListSerializer :(

        assert internal_data == data

    def test_to_internal_value_works_with_flattened_data(self, data, flattened_data):
        serializer = DummyFlatJSONSerializer()
        internal_data = serializer.to_internal_value(flattened_data)

        del data["related_models"]  # Don't know how to mock a ListSerializer :(

        assert internal_data == data

    def test_to_internal_value_works_with_internal_data(self, data):
        serializer = DummyFlatJSONSerializer()
        internal_data = serializer.to_internal_value(data)

        assert internal_data == data

    def test_to_internal_value_works_with_form_data(self, data, form_data):
        serializer = DummyFlatJSONSerializer()
        internal_data = serializer.to_internal_value(form_data)

        del data["related_models"]  # Don't know how to mock a ListSerializer :(

        assert internal_data == data

    def test_flat_data_outputs_correct_json_structure(self, flattened_data):

        nesting_instance = DummyNestingModelFactory.build()

        # list_instance_0 = DummyRelatedModelFactory.build(
        #     parent=nesting_instance,
        #     attr="value_0"
        # )
        #
        # list_instance_1 = DummyRelatedModelFactory.build(
        #     parent=nesting_instance,
        #     attr="value_1"
        # )
        #
        # list_instance_2 = DummyRelatedModelFactory.build(
        #     parent=nesting_instance,
        #     attr="value_2"
        # )

        serializer = DummyFlatJSONSerializer(nesting_instance)
        data = serializer.flat_data

        # Don't know how to mock a ListSerializer :(
        del flattened_data["related_models_0-field_4"]
        del flattened_data["related_models_1-field_4"]
        del flattened_data["related_models_2-field_4"]

        assert data == flattened_data

    def test_form_data_adds_root_prefix(self, form_data):
        nesting_instance = DummyNestingModelFactory.build()

        serializer = DummyFlatJSONSerializer(nesting_instance)
        data = serializer.form_data

        # Don't know how to mock a ListSerializer :(
        del form_data["related_models_0-field_4"]
        del form_data["related_models_1-field_4"]
        del form_data["related_models_2-field_4"]

        assert data == form_data

    def test_flatten_json_data_outputs_correct_json_structure(
        self, data, flattened_data
    ):
        serializer = DummyFlatJSONSerializer()
        data = serializer.flatten_json_data(data)

        assert data == flattened_data

    def test_flatten_json_data_prefix(self, data, flattened_data_prefix):
        serializer = DummyFlatJSONSerializer()
        data = serializer.flatten_json_data(data, root_prefix="root")

        assert data == flattened_data_prefix

    def test_de_serialize_from_internal_data(self, data):
        serializer = DummyFlatJSONSerializer(data=data)

        assert serializer.is_valid()
        assert serializer.to_internal_value(serializer.data) == data

    def test_de_serialize_from_flattened_data(self, data, flattened_data):
        serializer = DummyFlatJSONSerializer(data=flattened_data)

        assert serializer.is_valid()

        data["related_models"] = None  # Don't know how to mock a ListSerializer :(
        assert serializer.to_internal_value(serializer.data) == data

    def test_de_serialize_from_form_data(self, data, form_data):
        serializer = DummyFlatJSONSerializer(data=form_data)

        assert serializer.is_valid()

        data["related_models"] = None  # Don't know how to mock a ListSerializer :(
        assert serializer.to_internal_value(serializer.data) == data


class UpdateOrCreateSerializerMock(UpdateOrCreateSerializer):
    """
    Test class for serializing various models.
    """

    class Meta:
        fields = "__all__"


class TestUpdateOrCreateSerializer:
    def test_get_primary(self):
        test_serializer = UpdateOrCreateSerializerMock()
        test_serializer.Meta.model = (
            get_user_model()
        )  # Can use any random model to test

        assert test_serializer._get_primary().name == "id"

    def test_get_effective_key(self):
        conn_status = ConnectionStatusFactory.build()
        test_serializer = UpdateOrCreateSerializerMock(data=vars(conn_status))
        test_serializer.Meta.model = (
            ConnectionStatus
        )  # Can use any model with 'unique_together' constraint to test

        test_serializer.is_valid(raise_exception=True)

        expected_keys = ["host", "port"]
        assert all(key in test_serializer._get_effective_key() for key in expected_keys)

    @pytest.mark.skip(
        "Dont currently have an appropriate model in the project to test with"
    )
    def test_get_effective_key_no_unique_together(self):
        bank = BankFactory.build(name="New test bank")
        test_serializer = UpdateOrCreateSerializerMock(data=vars(bank))
        test_serializer.Meta.model = (
            Bank
        )  # noqa E501: Can use any model without 'unique_together' and primary key that is not Autofield to test
        test_serializer.is_valid()

        assert "name" in test_serializer._get_effective_key()

    def test_get_effective_key_primary_key_not_in_data(self):
        with pytest.raises(ValueError):
            user = UserFactory.build()
            test_serializer = UpdateOrCreateSerializerMock(data=vars(user))
            test_serializer.Meta.model = (
                User
            )  # noqa E501: Can use any model without 'unique_together' constraint and AutoField to test
            test_serializer.is_valid(raise_exception=True)

            test_serializer._get_effective_key()

    def test_get_instance(self):
        user = UserFactory.create()
        test_serializer = UpdateOrCreateSerializerMock(data=vars(user))
        test_serializer.Meta.model = (
            get_user_model()
        )  # Can use any random model to test

        assert test_serializer._get_instance({"id": user.id}).id == user.id

    def test_get_instance_does_not_exist(self):
        user = UserFactory.build()
        test_serializer = UpdateOrCreateSerializerMock(data=vars(user))
        test_serializer.Meta.model = User  # Can use any random model to test

        assert test_serializer._get_instance({"id": "12345"}) is None

    @pytest.mark.skip(
        "Dont currently have an appropriate model in the project to test with"
    )
    def test_save_create_new(self):
        bank = BankFactory.build(name="New test bank")
        test_serializer = UpdateOrCreateSerializerMock(data=vars(bank))
        test_serializer.Meta.model = Bank
        test_serializer.is_valid(raise_exception=True)

        saved_instance = test_serializer.save()
        assert saved_instance.name == bank.name

        saved_bank = Bank.objects.get(name=bank.name)
        assert saved_bank == saved_instance

        saved_bank.delete()

    @pytest.mark.skip(
        "Dont currently have an appropriate model in the project to test with"
    )
    def test_save_update_existing(self):
        bank = BankFactory.create(name="New test bank")
        bank.name = "new_name"

        test_serializer = UpdateOrCreateSerializerMock(data=vars(bank))
        test_serializer.Meta.model = Bank
        test_serializer.is_valid(raise_exception=True)

        saved_instance = test_serializer.save()
        assert saved_instance.name == "new_name"

        saved_bank = Bank.objects.get(name="new_name")
        assert saved_bank == saved_instance

        saved_bank.delete()


class TestNoneToBlankSerializerMixin:
    def test_to_representation_blanks_fields_that_are_none(self):
        serializer = DummySerializer()
        data = serializer.to_representation(
            DummyModel(field_a=None, field_2="test_123", field_c="")
        )

        assert len(data) == 3
        assert data["field_a"] == ""
        assert data["field_2"] == "test_123"
        assert data["field_c"] == ""

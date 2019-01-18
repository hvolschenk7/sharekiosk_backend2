import collections

import pytest
from rest_framework import serializers
from rest_framework.exceptions import ErrorDetail

from django.db import models

from atrade_backend.clients.models import Bank
from atrade_backend.clients.tests.factories import BankFactory
from atrade_backend.core.models import ConnectionStatus
from atrade_backend.core.tests.api.factories import UFMChild, UFMParent, UFMParentFactory
from atrade_backend.core.tests.factories import ConnectionStatusFactory
from atrade_backend.users.models import User
from atrade_backend.users.tests.factories import UserFactory
from ...api.serializers import (
    NestingSerializer,
    UpdateOrCreateSerializer,
    get_error_details,
    UniqueFieldsMixin)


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


class NestedSerializerMock(serializers.Serializer):
    nested_attr_1 = serializers.CharField()
    nested_attr_2 = serializers.CharField()

    class Meta:
        fields = ("nested_attr_1", "nested_attr_2")


class NestingSerializerMock(NestingSerializer):
    nesting_attr_1 = serializers.CharField()
    nesting_attr_2 = serializers.CharField()
    nested = NestedSerializerMock()

    class Meta:
        fields = (
            "nesting_attr_1",
            "nesting_attr_2",
            "nested",
            "nested_attr_1",
            "nested_attr_1",
        )


class TestNestingSerializer:
    @pytest.fixture
    def flattened_data(self):
        return {
            "nesting_attr_1": "nesting_value_1",
            "nesting_attr_2": "nesting_value_2",
            "nested_attr_1": "nested_value_1",
            "nested_attr_2": "nested_value_2",
        }

    @pytest.fixture
    def nested_data(self):
        return {
            "nesting_attr_1": "nesting_value_1",
            "nesting_attr_2": "nesting_value_2",
            "nested": {
                "nested_attr_1": "nested_value_1",
                "nested_attr_2": "nested_value_2",
            },
        }

    def test_nest_json_data(self, flattened_data):
        serializer = NestingSerializerMock()
        data = NestingSerializer.nest_json_data(serializer, flattened_data)

        assert "nested" in data.keys()
        assert isinstance(data["nested"], dict)
        assert len(data["nested"]) == 2
        assert data["nested"]["nested_attr_1"] == "nested_value_1"

    def test_nest_already_nested_json_data(self, flattened_data):
        serializer = NestingSerializerMock()
        nested_data = NestingSerializer.nest_json_data(serializer, flattened_data)
        data = NestingSerializer.nest_json_data(serializer, nested_data)

        assert "nested" in data.keys()
        assert isinstance(data["nested"], dict)
        assert len(data["nested"]) == 2
        assert data["nested"]["nested_attr_1"] == "nested_value_1"

    def test_nest_json_data_prunes_data(self, flattened_data):
        serializer = NestingSerializerMock()
        data = NestingSerializer.nest_json_data(
            serializer, flattened_data
        )
        assert len(flattened_data) < len(data)

    def test_flatten_json_data(self, nested_data):
        serializer = NestingSerializerMock()
        data = serializer.flatten_json_data(nested_data)

        assert "nested" not in data.keys()
        assert len(data) == 4
        assert data["nested_attr_1"] == "nested_value_1"

    def test_flatten_json_data_prefix(self, nested_data):
        serializer = NestingSerializerMock()
        data = serializer.flatten_json_data(nested_data, root_prefix="root")

        assert data["root-nesting_attr_1"] == "nesting_value_1"
        assert data["nested-nested_attr_1"] == "nested_value_1"

    def test_to_internal_value(self, flattened_data, nested_data):
        serializer = NestingSerializerMock(data=flattened_data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        assert data == nested_data

    def test_flat_data(self, flattened_data):
        NestedModel = collections.namedtuple(
            "NestedModel", "nested_attr_1 nested_attr_2"
        )
        NestingModel = collections.namedtuple(
            "NestingModel", "nesting_attr_1 nesting_attr_2 nested"
        )

        nested_instance = NestedModel(
            nested_attr_1="nested_value_1", nested_attr_2="nested_value_2"
        )

        nesting_instance = NestingModel(
            nesting_attr_1="nesting_value_1",
            nesting_attr_2="nesting_value_2",
            nested=nested_instance,
        )
        serializer = NestingSerializerMock(nesting_instance)
        data = serializer.flat_data

        assert data == flattened_data


class UpdateOrCreateSerializerMock(UpdateOrCreateSerializer):
    """
    Test class for serializing various models.
    """

    class Meta:
        fields = "__all__"


class TestUpdateOrCreateSerializer:
    def test_get_primary(self):
        test_serializer = UpdateOrCreateSerializerMock()
        test_serializer.Meta.model = User  # Can use any random model to test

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

    def test_get_effective_key_no_unique_together(self):
        bank = BankFactory.build(name="New test bank")
        test_serializer = UpdateOrCreateSerializerMock(data=vars(bank))
        test_serializer.Meta.model = (
            Bank
        )  # Can use any model without 'unique_together' and primary key that is not Autofield to test
        test_serializer.is_valid()

        assert "name" in test_serializer._get_effective_key()

    def test_get_effective_key_primary_key_not_in_data(self):
        with pytest.raises(ValueError):
            user = UserFactory.build()
            test_serializer = UpdateOrCreateSerializerMock(data=vars(user))
            test_serializer.Meta.model = (
                User
            )  # Can use any model without 'unique_together' constraint and AutoField to test
            test_serializer.is_valid(raise_exception=True)

            test_serializer._get_effective_key()

    def test_get_instance(self):
        user = UserFactory.create()
        test_serializer = UpdateOrCreateSerializerMock(data=vars(user))
        test_serializer.Meta.model = User  # Can use any random model to test

        assert test_serializer._get_instance({"id": user.id}).id == user.id

    def test_get_instance_does_not_exist(self):
        user = UserFactory.build()
        test_serializer = UpdateOrCreateSerializerMock(data=vars(user))
        test_serializer.Meta.model = User  # Can use any random model to test

        assert test_serializer._get_instance({"id": "12345"}) is None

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

import collections

import pytest
from rest_framework import serializers

from atrade_backend.common.api.serializers import NestingSerializerMixin


class NestedSerializer(serializers.Serializer):
    nested_attr_1 = serializers.CharField()
    nested_attr_2 = serializers.CharField()

    class Meta:
        fields = ("nested_attr_1", "nested_attr_2")


class NestingSerializer(NestingSerializerMixin):
    nesting_attr_1 = serializers.CharField()
    nesting_attr_2 = serializers.CharField()
    nested = NestedSerializer()

    class Meta:
        fields = (
            "nesting_attr_1",
            "nesting_attr_2",
            "nested",
            "nested_attr_1",
            "nested_attr_1",
        )


class TestNestingSerializerMixin:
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
        serializer = NestingSerializer()
        data = NestingSerializerMixin.nest_json_data(serializer, flattened_data)

        assert "nested" in data.keys()
        assert isinstance(data["nested"], dict)
        assert len(data["nested"]) == 2
        assert data["nested"]["nested_attr_1"] == "nested_value_1"

    def test_nest_already_nested_json_data(self, flattened_data):
        serializer = NestingSerializer()
        nested_data = NestingSerializerMixin.nest_json_data(serializer, flattened_data)
        data = NestingSerializerMixin.nest_json_data(serializer, nested_data)

        assert "nested" in data.keys()
        assert isinstance(data["nested"], dict)
        assert len(data["nested"]) == 2
        assert data["nested"]["nested_attr_1"] == "nested_value_1"

    def test_nest_json_data_prune(self, flattened_data):
        serializer = NestingSerializer()
        data = NestingSerializerMixin.nest_json_data(
            serializer, flattened_data, prune_data=True
        )
        assert len(flattened_data) < len(data)

    def test_flatten_json_data(self, nested_data):
        serializer = NestingSerializer()
        data = serializer.flatten_json_data(nested_data)

        assert "nested" not in data.keys()
        assert len(data) == 4
        assert data["nested_attr_1"] == "nested_value_1"

    def test_flatten_json_data_prefix(self, nested_data):
        serializer = NestingSerializer()
        data = serializer.flatten_json_data(nested_data, root_prefix="root")

        assert data["root-nesting_attr_1"] == "nesting_value_1"
        assert data["nested-nested_attr_1"] == "nested_value_1"

    def test_to_internal_value(self, flattened_data, nested_data):
        serializer = NestingSerializer(data=flattened_data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        assert data == nested_data

    def test_to_representation(self, flattened_data):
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
        serializer = NestingSerializer(nesting_instance)
        data = serializer.data

        assert data == flattened_data

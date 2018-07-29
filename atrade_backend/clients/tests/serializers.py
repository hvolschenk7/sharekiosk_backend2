from rest_framework import serializers

from atrade_backend.zanibal.api.serializers import NestingSerializerMixin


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

from rest_framework import serializers
from rest_framework.serializers import Serializer

from ...core.models import ConnectionStatus


class NestingSerializerMixin(serializers.Serializer):
    def to_internal_value(self, data):
        data = self.nest_json_data(self, data)
        return super().to_internal_value(data)

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        return self.flatten_json_data(ret)

    @classmethod
    def flatten_json_data(cls, data, root_prefix=None):
        """
        Convert nested JSON data into a flat dictionary

        :param data: the JSON data to flatten
        :param root_prefix: specifying a root prefix will cause all field names to be
                       prefixed with the parent fields' name. If no prefix is provided
                       then the field names will not be modified.
        :return: A flat representation of the JSON structure.
        """
        instance_data = {}

        def flatten(data_field, name="", prefix=None):
            if isinstance(data_field, dict):
                for key, value in data_field.items():
                    if prefix is not None:
                        # Add prefixes to all nested data elements
                        if name is not None and len(name) > 0:
                            # Nesting level has increased; set new prefix
                            prefix = name
                    flatten(value, name=key, prefix=prefix)
            elif isinstance(data_field, list):
                i = 0
                for item in data_field:
                    flatten(item, name=name + str(i) + "_")
                    i += 1
            else:
                if prefix is not None and len(prefix) > 0:
                    instance_data[f"{prefix}-{name}"] = str(data_field)
                else:
                    instance_data[name] = str(data_field)

        flatten(data, prefix=root_prefix)
        return instance_data

    @classmethod
    def nest_json_data(cls, serializer, data, prune_data=False):

        if any((isinstance(value, dict) for value in data.values())):
            # Nothing to do if data is already nested (i.e. contains other dictionaries)
            return data

        def get_data_copy(key):
            return data[key]

        def get_data_pop(key):
            return data.pop(key)

        get_data = get_data_pop if prune_data else get_data_copy

        def nest(serializer, data):
            fields = serializer.fields
            field_data = {}
            for name, field in fields.items():
                # Check if there is any data available for the nested Serializer
                if isinstance(field, Serializer):
                    field_data[name] = nest(field, data)
                elif name in data:
                    field_data[name] = get_data(name)
            return field_data

        return nest(serializer, data)


class ConnectionStatusSerializerV1(serializers.ModelSerializer):
    class Meta:
        model = ConnectionStatus
        fields = ("host", "port", "status", "exception", "traceback", "modified")

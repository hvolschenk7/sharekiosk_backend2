from collections import OrderedDict

from rest_framework import serializers
from rest_framework.serializers import Serializer

from ...core.models import ConnectionStatus


def get_error_details(errors):
    return [{"code": error.code, "detail": error} for fields in errors.values() for error in fields]


class NoNoneFieldsModelSerializer(serializers.ModelSerializer):
    """
    Prevents any fields that have 'None' values from being serialized. Should probably only be used for the legacy
    Zanibal serializers where 'blank' and 'None' are more or less equivalent and can be ignored.
    """

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        ret = OrderedDict(list(filter(lambda x: x[1] is not None, ret.items())))

        return ret


class NestingSerializer(serializers.Serializer):
    """
    This serializer can be used to covert between flat and nested JSON structures. Probably only useful for mimicking
    the legacy Zanibal system's predominantly flat JSON API structures.
    """

    def to_internal_value(self, data):
        """
        Nest JSON data if this serializer contains fields that are themselves Serializers.
        """
        data = self.nest_json_data(self, data)
        return super().to_internal_value(data)

    def to_representation(self, instance):
        """
        Flatten the JSON representation produced by this serializer.
        :param instance: The instance that that the representation should be produced for.
        :return: A flat (un-nested) JSON for the serialized instance.
        """
        ret = super().to_representation(instance)
        flat = self.flatten_json_data(ret)
        return flat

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
                    instance_data[f"{prefix}-{name}"] = data_field
                else:
                    instance_data[name] = data_field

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


class UpdateOrCreateSerializer(serializers.ModelSerializer):
    """
    A ModelSerializer that tries to update matching existing instances in the database if they exist, or
    create new instances otherwise.
    """

    def get_validators(self):
        """
        Overrides serializers.ModelSerializer.get_validators to disable 'unique_together' validation.

        No need to enforce the uniqueness constraint as the serializer handles updating existing models
        as part of the 'save' implementation.
        """
        # If the validators have been declared explicitly then use that.
        validators = getattr(getattr(self, "Meta", None), "validators", None)
        if validators is not None:
            return validators[:]

        # Otherwise use the default set of validators.
        return self.get_unique_for_date_validators()

    def _get_effective_key(self):
        """
        Tries to come up with an effective primary key using the model's 'unique_together' constraint.

        Falls back to using the primary key.
        :return: A dictionary of keys that can be used to select the unique model instance from the database.
        """
        if self.Meta.model._meta.unique_together:
            keys = {}
            for constraint in self.Meta.model._meta.unique_together:
                keys.update({key: self.validated_data.get(key) for key in constraint})
            return keys
        else:
            primary_key = self._get_primary().name
            value = self.validated_data.get(primary_key)
            if value is None:
                raise ValueError(
                    f"Serialized data does not contain a value for key '{primary_key}'."
                )
            return {primary_key: value}

    def _get_primary(self):
        """
        Returns the primary key field for the model.
        :return: The model field for which primary_key == True
        """
        for field in self.Meta.model._meta.fields:
            if field.primary_key:
                return field

    def _get_instance(self, effective_key=None):
        """
        Returns the model object instance matching the serializer's validated data from the database.
        :param effective_key: The key to use for selecting the model object instance from the database.
        :return: The model object, or 'None' if no object matching effective_key could be found.
        """
        if effective_key is None:
            effective_key = self._get_effective_key()
        try:
            return self.Meta.model.objects.get(**effective_key)
        except self.Meta.model.DoesNotExist:
            return None

    def save(self):
        """
        Overrides serializers.ModelSerializer.save to first check if a matching instance can be found in the database
        to update.
        :return: The saved instance.
        """
        if self.instance is None:
            self.instance = self._get_instance()
        return super().save()


class ConnectionStatusSerializerV1(serializers.ModelSerializer):
    class Meta:
        model = ConnectionStatus
        fields = ("host", "port", "status", "exception", "traceback", "modified")

from collections import Mapping

from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.fields import empty
from rest_framework.serializers import Serializer
from rest_framework.validators import UniqueValidator

from ...core.models import ConnectionStatus


def get_error_details(errors, prefix=None):
    all_errors = []

    if prefix is None:
        prefix = ""
    else:
        prefix += ": "

    for field_name, field_errors in errors.items():
        if isinstance(field_errors, dict):
            all_errors += get_error_details(field_errors, prefix=field_name)
            continue

        for error in field_errors:
            all_errors.append(
                {"code": error.code, "detail": f"{prefix}{field_name}: {error}"}
            )

    return all_errors


class MappedFieldsSerializerMixin:
    """
    Maps field names using the dictionary defined in Meta.field_mappings.
    """

    class Meta:
        field_mappings = {}

    @property
    def field_mappings(self):
        try:
            return self._field_mappings
        except AttributeError:
            self._field_mappings = self.Meta.field_mappings
            return self._field_mappings

    @property
    def field_mappings_reverse(self):
        try:
            return self._field_mappings_reverse
        except AttributeError:
            self._field_mappings_reverse = {v: k for k, v, in self.field_mappings}
            return self._field_mappings_reverse

    def _to_internal_field_mappings(self, data):
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure

        for k, v in self.Meta.field_mappings.items():
            try:
                ret[k] = ret[v]
                del ret[v]
            except KeyError:
                pass

        return ret

    def _to_representation_field_mappings(self, data):
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure

        for k, v in self.Meta.field_mappings.items():
            try:
                ret[v] = ret[k]
                del ret[k]
            except KeyError:
                pass

        return ret

    def _get_mapped_key(self, key):
        if key in self.field_mappings:
            return key

        return self.field_mappings_reverse[key]

    def safe_get(self, data, key):
        safe_key = self._get_mapped_key(key)

        try:
            return data[safe_key]
        except KeyError:
            return data[self.field_mappings[safe_key]]

    def safe_set(self, data, key, value):
        safe_key = self._get_mapped_key(key)
        data[safe_key] = value

        try:
            del data[self.field_mappings[safe_key]]
        except KeyError:
            # Nothing to delete
            pass

    def to_internal_value(self, data):
        ret = self._to_internal_field_mappings(data)

        return super().to_internal_value(ret)

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        return self._to_representation_field_mappings(ret)


class UniqueFieldsMixin(serializers.ModelSerializer):
    """
    Moves `UniqueValidator`'s from the validation stage to the save stage.
    It solves the problem with nested validation for unique fields on update.

    If you want more details, you can read related issues and articles:
    https://github.com/beda-software/drf-writable-nested/issues/1
    http://www.django-rest-framework.org/api-guide/validators/#updating-nested-serializers

    Example of usage:
    ```
        class Child(models.Model):
        field = models.CharField(unique=True)


    class Parent(models.Model):
        child = models.ForeignKey('Child')


    class ChildSerializer(UniqueFieldsMixin, serializers.ModelSerializer):
        class Meta:
            model = Child


    class ParentSerializer(NestedUpdateMixin, serializers.ModelSerializer):
        child = ChildSerializer()

        class Meta:
            model = Parent
    ```

    Note: `UniqueFieldsMixin` must be applied only on the serializer
    which has unique fields.

    Note: When you are using both mixins
    (`UniqueFieldsMixin` and `NestedCreateMixin` or `NestedUpdateMixin`)
    you should put `UniqueFieldsMixin` ahead.
    """

    _unique_fields = []

    def get_fields(self):
        self._unique_fields = []

        fields = super(UniqueFieldsMixin, self).get_fields()
        for field_name, field in fields.items():
            is_unique = any(
                [
                    isinstance(validator, UniqueValidator)
                    for validator in field.validators
                ]
            )
            if is_unique:
                self._unique_fields.append(field_name)
                field.validators = [
                    validator
                    for validator in field.validators
                    if not isinstance(validator, UniqueValidator)
                ]

        return fields

    def _validate_unique_fields(self, validated_data):
        for field_name in self._unique_fields:
            unique_validator = UniqueValidator(self.Meta.model.objects.all())
            unique_validator.set_context(self.fields[field_name])

            try:
                unique_validator(validated_data[field_name])
            except ValidationError as exc:
                raise ValidationError({field_name: exc.detail})

    def create(self, validated_data):
        self._validate_unique_fields(validated_data)
        return super(UniqueFieldsMixin, self).create(validated_data)

    def update(self, instance, validated_data):
        self._validate_unique_fields(validated_data)
        return super(UniqueFieldsMixin, self).update(instance, validated_data)


class NestingSerializer(serializers.Serializer):
    """
    This serializer can be used to convert between flat and nested JSON structures. Probably only useful for mimicking
    the legacy Zanibal system's predominantly flat JSON API structures.
    """

    def __init__(self, instance=None, data=empty, **kwargs):
        super().__init__(instance=instance, data=data, **kwargs)
        self.map_field_instances(self)

    def to_internal_value(self, data):
        """
        Nest JSON data if this serializer contains fields that are themselves Serializers.
        """
        # if not isinstance(data, Mapping):
        data = self.nest_json_data(self, data)

        return super().to_internal_value(data)

    # def to_representation(self, instance):
    #     """
    #     Flatten the JSON representation produced by this serializer.
    #     :param instance: The instance that that the representation should be produced for.
    #     :return: A flat (un-nested) JSON for the serialized instance.
    #     """
    #     ret = super().to_representation(instance)
    #     flat = self.flatten_json_data(ret)
    #     return flat

    @property
    def flat_data(self):
        ret = super().data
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
    def nest_json_data(cls, serializer, data):

        if any((isinstance(value, Mapping) for value in data.values())):
            # Nothing to do if data is already nested (i.e. contains other dictionaries)
            return data

        field_data = {}
        for name, field in serializer.fields.items():
            # Check if there is any data available for the nested Serializer
            if isinstance(field, Serializer):
                nested_data = field.to_internal_value(data)
                if nested_data:
                    field_data[name] = nested_data
            elif name in data:
                field_data[name] = data.pop(name)

        return field_data

    @classmethod
    def map_field_instances(cls, serializer):

        if serializer.instance is None:
            # No model instance available - nothing to do
            return

        for name, field in serializer.fields.items():
            # Check if there is any data available for the nested Serializer
            if isinstance(field, Serializer):
                # Propagate instances as we move down the tree
                field.instance = getattr(serializer.instance, field.field_name)
                cls.map_field_instances(field)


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

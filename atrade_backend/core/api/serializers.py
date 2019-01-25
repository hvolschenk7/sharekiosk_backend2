import abc
from collections import Mapping

from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.fields import empty
from rest_framework.serializers import Serializer
from rest_framework.validators import UniqueValidator

from atrade_backend.core import utils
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


class DataProcessingSerializerMixin(serializers.Serializer):
    """
    Helper for doing data pre- and post- processing when serializing or de-serializing objects.

    Serializers can be confusing to work with when having to deal with multiple data formats across multiple API
    versions. This mixing and the following guidelines should help to choose an approach.

    CAUTION: avoid adding data processing logic in the standard Django 'to_internal_value' and 'to_representation'
    methods. This will result in these two methods being called all the way up the class inheritance hierarchy, which
    means that Django Rest Framework (DRF) will try to de-serialize data or serialize instances before all of your data
    processing has been completed. You should ideally just be relying on overriding the 'pre' methods below, which
    will allow all pre-processing to be completed before serialization or de-serialization actually starts.

    DE-SERIALIZATION: (i.e. constructing an instance from data):

    - If incoming data needs to be changed to match the fields in the object model; do the processing as early
    as possible in _to_internal_value_pre.

    - You should only be using DataProcessingSerializerMixin for data MANIPULATION (i.e. doing field name mappings,
    deriving missing fields, etc.). For data VALIDATION, you should still be using the standard 'validate' or
    'validate_<field_name>' methods to check if the data is actually valid.

    SERIALIZATION (i.e. getting data from an instance):

    - If you need access to the instance object itself, then the standard 'to_representation' method is the latest
    point at which the instance can be obtained before data is generated.

    GENERAL:

    - The first call in each method that you override should be a call to it's super() implementation. This ensures
    that DataProcessingSerializerMixin higher up in the processing hierarchy will be done first.

    - The implementations below always makes copies of the data dictionaries so that the original remains unchanged.

    """

    def _to_internal_value_pre(self, data):
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure

        return ret

    def to_internal_value(self, data):
        ret = self._to_internal_value_pre(data)
        ret = super().to_internal_value(ret)

        return self._to_internal_value_post(ret)

    def _to_internal_value_post(self, data):
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure

        return ret

    def _to_representation_pre(self, instance):
        return instance

    def to_representation(self, instance):
        instance = self._to_representation_pre(instance)
        ret = super().to_representation(instance)

        return self._to_representation_post(ret)

    def _to_representation_post(self, data):
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure

        return ret


class MappedFieldsSerializerMixin(DataProcessingSerializerMixin):
    """
    Maps field names using the dictionary defined in Meta.field_mappings. Useful for supporting legacy applications,
    when the fields contained in that version of the API might differ from the actual model field names stored in
    the database.
    """

    class Meta:
        field_mappings = (
            {}
        )  # A dictionary of <model_field_name>: <json_field_name> mappings.

    def _to_internal_value_pre(self, data):
        """
        Rename JSON API fields to match field names as defined for the instance model.

        :param data: data structure that will be used during de-serialization.
        :return: The data structure with field name mappings from Meta.field_mappings applied.
        """
        ret = super()._to_internal_value_pre(data)

        for k, v in self.Meta.field_mappings.items():
            try:
                ret[k] = ret[v]
                del ret[v]
            except KeyError:
                pass

        return ret

    def _to_representation_post(self, data):
        """
        Generate JSON data with renamed instance model fields.

        :param data: data structure that will be used during serialization.
        :return: The data structure with field name mappings from Meta.field_mappings applied.
        """
        ret = super()._to_representation_post(data)

        for k, v in self.Meta.field_mappings.items():
            try:
                ret[v] = ret[k]
                del ret[k]
            except KeyError:
                pass

        return ret


# TODO: Remove this implementation if we ever switch to using drf-writeable-nested.
class UniqueFieldsMixin(serializers.ModelSerializer):
    """
    Moves `UniqueValidator`'s from the validation stage to the save stage.
    It solves the problem with nested validation for unique fields on update.

    Based on drf-writeable-nested.

    https://github.com/beda-software/drf-writable-nested/issues/1
    http://www.django-rest-framework.org/api-guide/validators/#updating-nested-serializers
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


class FlatJSONSerializer(DataProcessingSerializerMixin, serializers.Serializer):
    """
    This serializer can be used to convert between flat and nested JSON structures. Useful for generating a JSON
    structure that can be used to populate HTML forms.
    """

    def __init__(self, instance=None, data=empty, **kwargs):
        super().__init__(instance=instance, data=data, **kwargs)
        self._assign_field_instances(self)

    @property
    def flat_data(self):
        """
        Flat representation of form.data - useful for legacy API's that are based on a flat JSON structure.

        :return: Flattened version of form.data
        """
        ret = super().data
        return self.flatten_json_data(ret)

    @property
    def form_data(self):
        """
        Generates JSON structure that can be used as input to Django forms.

        Override 'prep_form_data_output' for any model-specific tweaks that may be required.

        :return: Flat JSON with internal field names.
        """
        ret = self.to_internal_value(self.data)
        ret = self.flatten_json_data(ret, root_prefix=self.get_form_prefix())

        return self.prep_form_data_output(ret)

    @classmethod
    def flatten_json_data(cls, data: dict, root_prefix: str = None):
        """
        Convert nested JSON data into a flat dictionary. This can be useful for converting JSON to legacy REST API's
        that contain all objects in a flat structure.

        It can also be used to de-serialize nested Django model instances into a JSON structure that can easily
        be used to populate NestedModelForm forms.

        If 'root_prefix' is specified, each key in the root dictionary will be prefixed with that string,\
        and each nested key will be prefixed with the name of its parent.

        For example, given:

        {
            "field_1": "nesting_value_1",
            "field_2": "nesting_value_2",
            "field_3": "nesting_value_3",
            "nested": {
                "field_a": "nested_value_a",
                "field_2": "nested_value_2",
                "field_c": "nested_value_c",
            },
            "related_models": [
                {"field_4": "value_0"},
                {"field_4": "value_1"},
                {"field_4": "value_2"},
            ],
        }

        Flattening the above structure without a 'root_prefix' specified will result in the structure below.
        If the serializer inherits from serializer.ModelSerializer, then the model name will automatically be used
        as the root prefix.

        Note that key collisions are resolved by adding prefixes as necessary:

        {
            "field_1": "nesting_value_1",
            "field_2": "nesting_value_2",
            "field_3": "nesting_value_3",
            "field_a": "nested_value_a",
            "nested-field_2": "nested_value_2",  # <-- Prefix added automatically to avoid collision on 'field_2'
            "field_c": "nested_value_c",
            "related_models_0-field_4": "value_0",
            "related_models_1-field_4": "value_1",
            "related_models_2-field_4": "value_2",
        }

        Flattening the structure with a 'root_prefix' of 'root' will result in a flattened structure with the
        prefix added to each root node, and each nested key will be prefixed with the name of its parent.

        {
            "root-field_1": "nesting_value_1",
            "root-field_2": "nesting_value_2",
            "root-field_3": "nesting_value_3",
            "nested-field_a": "nested_value_a",
            "nested-field_2": "nested_value_2",
            "nested-field_c": "nested_value_c",
            "related_models_0-field_4": "value_0",
            "related_models_1-field_4": "value_1",
            "related_models_2-field_4": "value_2",
        }

        :param data: the JSON data to flatten
        :param root_prefix: specifying a root prefix will cause all field names to be
                            prefixed with the parent fields' name. If no prefix is provided
                            then the field names will not be modified.
        :return: A flat representation of the JSON structure.
        """
        flattened_data = {}
        duplicate_keys = utils.get_duplicate_keys(data)

        def flatten(data_field, name="", prefix=None):
            if isinstance(data_field, Mapping):
                # Data field contains a nested dictionary structure

                for field_name, field_value in data_field.items():

                    duplicate_prefix_override = (
                        prefix is None and field_name in duplicate_keys
                    )
                    if prefix is not None or duplicate_prefix_override is True:
                        # Add prefixes to all nested data elements
                        if name is not None and len(name) > 0:
                            # Nesting level has increased; set new prefix
                            prefix = name

                    flatten(field_value, name=field_name, prefix=prefix)

                    if duplicate_prefix_override is True:
                        prefix = None

            elif isinstance(data_field, list):
                # Data field contains a list - prefix each entry with a number

                i = 0
                for item in data_field:
                    flatten(item, name=f"{name}_{str(i)}", prefix=prefix)
                    i += 1

            else:
                # Regular field value
                if prefix is not None and len(prefix) > 0:
                    flattened_data[f"{prefix}-{name}"] = data_field
                else:
                    flattened_data[name] = data_field

        flatten(data, prefix=root_prefix)

        return flattened_data

    def get_form_prefix(self):
        try:
            # Try to use model class name for root prefix
            prefix = self.Meta.model._meta.model_name
        except AttributeError:
            # Not a model serializer - use blank root prefix
            prefix = ""

        return prefix

    def prep_form_data_output(self, form_data):
        """
        Do any last-minute conversion that might be necessary to get the serialized JSON data ready to be
        filled in on its HTML form.

        :param form_data: validated JSON data for this instance.
        :return: converted data, ready to be used to populate the form.
        """
        try:
            return super().prep_form_data_output(form_data)
        except AttributeError:
            return form_data

    def prep_form_data_input(self, form_data):
        """
        Pre-process form data so that it can be used as input for de-serializing.

        :param form_data: From data for this instance - probably generated via serializer.form_data.
        :return: converted data, ready to be used to de-serialize into a new instance.
        """
        try:
            return super().prep_form_data_input(form_data)
        except AttributeError:
            return form_data

    @classmethod
    def _assign_field_instances(cls, serializer):
        """
        Starting at the root serializer, assign model instances to nested serializer fields. The end result
        is that each nested serializer will have it's instance attribute set so that it can be referenced during
        serializer.update() calls.

        :param serializer: The root serializer.
        """

        if serializer.instance is None:
            # No model instance available - nothing to do
            return

        for name, field in serializer.fields.items():
            # Check if there is any data available for the nested Serializer
            if isinstance(field, Serializer):
                # Propagate instances as we move down the tree
                field.instance = getattr(serializer.instance, field.field_name)
                cls._assign_field_instances(field)

    def _find_data_for_nested_field(self, field, data):
        """
        Try to find values for field in data.

        :param field: A serializer field
        :param data: A dictionary of key / value pairs to be de-serialized.

        :return: A dictionary of field data that is relevant for this field. Field data will be included if:
            1. It represents a nested value (i.e. is prefixed by this field name); or
            2. It represents a value for this field, and no prefixed values have been added for the same field name yet.
        """
        nested_data = {}

        for k, v in {
            **data
        }.items():  # Make a copy so that we can delete items from original data in loop.
            prefix = f"{field.field_name}-"
            if k.startswith(prefix):
                nested_data[k.replace(prefix, "")] = v
                del data[k]

            elif k in field.fields and k not in nested_data:
                nested_data[k] = v
                del data[k]

        if len(nested_data) == 0:
            raise KeyError(f"{field.field_name} not found in {data}")

        return nested_data

    def _find_data_for_field(self, field, data):
        for k, v in {
            **data
        }.items():
            try:
                prefix, name = k.split("-")
            except ValueError:
                # Not a prefixed key - use as-is.
                prefix = ""
                name = k

            if name == field.field_name and prefix not in field.parent.fields:
                del data[k]

                return v

        raise KeyError(f"{field.field_name} not found in {data}")

    def _remove_form_prefixes(self, data):
        ret = {**data}
        for k, v in data.items():
            if k.startswith(f"{self.get_form_prefix()}-"):
                ret[k.replace(f"{self.get_form_prefix()}-", "")] = v
                del ret[k]

        return ret

    def _is_form_data(self, data):
        for k, v in data.items():
            if isinstance(v, Mapping):
                # Form data should not be nested.
                return False

            if k.startswith(f"{self.get_form_prefix()}-"):
                return True

        return False

    def _to_internal_value_pre(self, data):
        """
        Nest JSON data if this serializer contains fields that are themselves Serializers.
        """
        ret = data
        if self._is_form_data(ret):
            ret = self.prep_form_data_input(ret)
            ret = self._remove_form_prefixes(ret)

        ret = super()._to_internal_value_pre(ret)

        nested_data = None
        try:
            nested_data = self._find_data_for_nested_field(self, ret)
        except KeyError:
            # Might still contain data for child nodes, continue...
            pass

        if nested_data is None or len(nested_data) == 0:
            nested_data = ret

        field_data = {}
        for name, field in self.fields.items():

            # Check if there is any data available for the nested Serializer
            if isinstance(field, Serializer):
                if isinstance(field, FlatJSONSerializer):
                    # Recursive call for FlatJSONSerializers
                    try:
                        field_data[name] = field._to_internal_value_pre(nested_data[name])
                    except KeyError:
                        if len(ret) > 0:
                            field_data[name] = field._to_internal_value_pre(ret)

                else:
                    terminal_data = None
                    if isinstance(field, DataProcessingSerializerMixin):
                        # Field is not a FlatJSONSerializer. Remove prefixes and do normal 'to_internal_value' processing.
                        try:
                            terminal_data = field._to_internal_value_pre(nested_data[name])
                        except KeyError:
                            if len(ret) > 0:
                                terminal_data = field._to_internal_value_pre(ret)
                    else:
                        try:
                            terminal_data = nested_data[name]
                        except KeyError:
                            if len(ret) > 0:
                                terminal_data = ret

                    if terminal_data is not None:
                        try:
                            terminal_data = self._find_data_for_nested_field(field, terminal_data)
                            field_data[name] = field.to_internal_value(terminal_data)
                        except KeyError:
                            # No data found, ignore
                            pass
            else:
                try:
                    field_value = self._find_data_for_field(field, nested_data)
                    field_data[name] = field_value
                except KeyError:
                    # No value found, ignore
                    pass

        return field_data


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


class NoneToBlankSerializerMixin(DataProcessingSerializerMixin):
    """
    Converts all 'None' fields to a blank string for backwards compatibility with legacy Zanibal APIs.
    """

    def _to_representation_post(self, data):
        ret = super()._to_representation_post(data)

        for k, v in ret.items():
            if v is None:
                ret[k] = ""

        return ret

from collections import Mapping

from django.db import connection
from rest_framework import serializers
from rest_framework.exceptions import (
    ValidationError,
    ValidationError as DRFValidationError,
)
from rest_framework.fields import empty
from rest_framework.serializers import Serializer
from rest_framework.validators import UniqueValidator

from sharekiosk_backend.core import utils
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
    versions. This mixin, and the following guidelines, should help to select the best approach.

    CAUTION: avoid adding data processing logic in the standard Django 'to_internal_value' and 'to_representation'
    methods. This will result in these two methods being called all the way up the class inheritance hierarchy, which
    means that Django Rest Framework (DRF) will try to de-serialize data or serialize instances before all of your data
    processing has been completed. You should ideally just be relying on overriding the 'pre' methods below, which
    will allow all pre-processing to be completed before serialization or de-serialization actually starts.

    DE-SERIALIZATION: (i.e. constructing an instance from data):

    - If incoming data needs to be changed to match the fields in the object model; do the processing as early
    as possible in _to_internal_value_pre.

    - You should only be using DataProcessingSerializerMixin for data MANIPULATION (i.e. doing field name mappings,
    deriving missing fields, etc.). For data VALIDATION, you should still be using the standard 'validate_<field_name>'
    methods to check if the data is actually valid.

    SERIALIZATION (i.e. generating data from an instance):

    - If you need access to the instance object itself, then the standard 'to_representation' method is the last
    point in the execution chain at which the instance can still be obtained before the data is generated.

    GENERAL:

    - The first call in each method that you override should be a call to it's super() implementation. This ensures
    that DataProcessingSerializerMixins higher up in the processing hierarchy will be run first.

    - The implementations below always makes copies of the data dictionaries so that the original remains unchanged.

    """

    def _to_internal_value_pre(self, data):
        """
        Earliest data processing when de-serializing data.
        """
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure

        return ret

    def to_internal_value(self, data):
        """
        Wrapper for standard 'to_internal_value' method - just adds the pre- and post- method hooks.
        """
        ret = self._to_internal_value_pre(data)
        ret = super().to_internal_value(ret)

        return self._to_internal_value_post(ret)

    def _to_internal_value_post(self, data):
        """
        Final data processing before DRF data validation starts.
        """
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure

        return ret

    def _to_representation_pre(self, instance):
        """
        Pre-process the instance before de-serialization starts.

        NOTE: this method has been added for completeness sake. Generally speaking, it might not be a good idea
        to change the instance, thereby causing side effects, as part of the serialization process.
        """
        return instance

    def to_representation(self, instance):
        """
        Wrapper for standard 'to_representation' method - just adds the pre- and post- method hooks.
        """
        instance = self._to_representation_pre(instance)
        ret = super().to_representation(instance)

        return self._to_representation_post(ret)

    def _to_representation_post(self, data):
        """
        Final data processing hook after all of the standard 'to_representation' methods have been executed.
        """
        ret = {
            **data
        }  # Make a copy so that we do not change the original data structure

        return ret


class MappedFieldsSerializerMixin(DataProcessingSerializerMixin):
    """
    Maps field names using the dictionary defined in Meta.field_mappings.

    Useful for supporting legacy applications where the fields contained in a specific version of the API might
    differ from the actual model field names stored in the database.
    """

    class Meta:
        field_mappings = (
            {}
        )  # A dictionary of <model_field_name>: <json_field_name> mappings.

    def _to_internal_value_pre(self, data):
        """
        Rename JSON API fields to match field names as defined for the instance model in the database.

        :param data: data structure that will be used during de-serialization.
        :return: The data structure with field name mappings from Meta.field_mappings applied.
        """
        ret = super()._to_internal_value_pre(data)

        for k, v in self.Meta.field_mappings.items():
            try:
                ret[k] = ret[v]
                del ret[v]
            except KeyError:
                # Field not found in data dictionary - ignore
                pass

        return ret

    def _to_representation_post(self, data):
        """
        Generate JSON data, simultaneously re-naming the dictionary keys as per the field mappings provided.

        :param data: data structure that will be used during serialization.
        :return: The data structure with field name mappings from Meta.field_mappings applied.
        """
        ret = super()._to_representation_post(data)

        for k, v in self.Meta.field_mappings.items():
            try:
                ret[v] = ret[k]
                del ret[k]
            except KeyError:
                # Field not found in data dictionary - ignore
                pass

        return ret


# TODO: Remove this implementation if we ever switch to using drf-writeable-nested.
class UniqueFieldsMixin(serializers.ModelSerializer):
    """
    Moves `UniqueValidator`'s from the validation stage to the save stage.
    Solves the problem with nested validation for unique fields on update.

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
    structure that can be used more easily to populate HTML forms.

    NOTE: Any fields that are serializers themselves MUST also inherit from FlatJSONSerializer. This is necessary
    to ensure that all nested fields will be processed, right down to fields on the terminal nodes.
    """

    def __init__(self, instance=None, data=empty, **kwargs):
        super().__init__(instance=instance, data=data, **kwargs)

        for field in self.fields.values():
            if isinstance(field, Serializer) and not isinstance(
                field, FlatJSONSerializer
            ):
                raise TypeError(
                    "All nested serializer fields of FlatJSONSerializers must also inherit from FlatJSONSerializer."
                )

        self._assign_field_instances(
            self
        )  # Propagate instances down the foreign key field hierarchies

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

        Override '_form_data_to_representation_pre' for any model-specific tweaks that may be required.

        :return: Flat JSON with internal field names.
        """
        ret = self.to_internal_value(self.data)
        ret = self.flatten_json_data(ret, root_prefix=self.get_form_prefix())

        return self._form_data_to_representation_pre(ret)

    @classmethod
    def flatten_json_data(cls, data: dict, root_prefix: str = None):
        """
        Convert nested JSON data into a flat dictionary. This can be useful for converting JSON for legacy REST API's
        that contain all objects in a flat structure.

        It can also be used to de-serialize nested Django model instances into a JSON structure that can easily
        be used to populate NestedModelForm forms.

        If 'root_prefix' is specified, each key in the root dictionary will be prefixed with that string,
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

    def _form_data_to_representation_pre(self, form_data):
        """
        Do any last-minute conversion that might be necessary to get the serialized JSON data ready to be
        filled in on its HTML form.

        :param form_data: validated JSON data for this instance.
        :return: converted data, ready to be used to populate the form.
        """
        try:
            return super()._form_data_to_representation_pre(form_data)
        except AttributeError:
            # No pre-processor defined - use as-is.
            return form_data

    def _form_data_to_internal_value_pre(self, form_data):
        """
        Pre-process form data so that it can be used as input for de-serializing.

        :param form_data: From data for this instance - probably generated via serializer.form_data.
        :return: converted data, ready to be used to de-serialize into a new instance.
        """
        try:
            return super()._form_data_to_internal_value_pre(form_data)
        except AttributeError:
            # No pre-processor defined - use as-is.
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

        for k, v in {**data}.items():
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
        """
        Determine if the provided data structure was generated by calling self.form_data.

        :param data: JSON data for an instance object.
        :return: True if data does not contain nested dictionaries, and at least one field starts with
        a form_prefix.
        """
        for k, v in data.items():
            if isinstance(v, Mapping):
                # Early exit - form data will not be nested.
                return False

            if k.startswith(f"{self.get_form_prefix()}-"):
                return True

        return False

    def _to_internal_value_pre(self, data):
        """
        Nest JSON data if this serializer contains fields that are themselves Serializers.

        NOTE: There's a lot of magic happening here. Unfortunately this implementation became way too complex
        as more edge cases became apparent :(
        """
        if data is empty or data is None or not isinstance(data, Mapping):
            # Empty terminal node - nothing to do.
            return data

        ret = {**data}

        if self._is_form_data(ret):
            # Do some initial prep on form_data
            ret = self._form_data_to_internal_value_pre(ret)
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
                # Recursive call of pre-processors for all serializers
                try:

                    field_value = field._to_internal_value_pre(nested_data[name])
                except KeyError:
                    if len(ret) > 0:
                        # Field not found in subset - also check master data
                        field_value = field._to_internal_value_pre(ret)
                    else:
                        # No more data to work with - continue
                        continue
            else:
                try:
                    field_value = self._find_data_for_field(field, nested_data)
                except KeyError:
                    # No value found, ignore
                    continue

            if field_value is not empty:
                field_data[name] = field_value

        if len(field_data) == 0:
            # Use Django Rest Framework's 'empty' value to represent an empty terminal node.
            field_data = empty

        return field_data


class ConnectionStatusSerializerV2(serializers.ModelSerializer):
    class Meta:
        model = ConnectionStatus
        fields = ("host", "port", "status", "exception", "traceback", "modified")


class NoneToBlankSerializerMixin(DataProcessingSerializerMixin):
    """
    Converts all 'None' fields to a blank string.
    """

    def _to_representation_post(self, data):
        ret = super()._to_representation_post(data)

        for k, v in ret.items():
            # Don't set nested fields to ''. This ensures that we don't end up with
            # empty parent nodes where they should actually be omitted entirely.
            if v is None and not isinstance(
                self.fields.fields.get(k, None), Serializer
            ):
                ret[k] = ""

        return ret


class DeleteNoneSerializerMixin(DataProcessingSerializerMixin):
    """
    Deletes all 'None' fields when converting to representation format - useful if 'None' values should be treated
    as optional input parameters to REST API calls.
    """

    def _to_representation_post(self, data):
        ret = super()._to_representation_post(data)

        for k, v in {**ret}.items():
            # Don't set nested fields to ''. This ensures that we don't end up with
            # empty parent nodes where they should actually be omitted entirely.
            if v is None and not isinstance(
                self.fields.fields.get(k, None), Serializer
            ):
                del ret[k]

        return ret


class BrokerValidationSerializerMixin(DataProcessingSerializerMixin):
    """
    We rely on django-tenants to set the database schema dynamically depending on which Broker we are working with.
    Since this implies that we do not need to store the Broker explicitly as a foreign key on any of the
    broker-related models, we need to add some additional processing during serialization and de-serialization
    in order to:

        1. Validate that a Broker with the relevant registry ID exists in the database for incoming messages.

        2. Ensure that external systems do not attempt to change the Broker that is assigned to existing model
          instances. This should be done via a formal 'book over' process instead.

        3. Inject the Broker registry ID in all outgoing messages.
    """

    # A 'broker' field should not be defined for any models that this mixin is used for. This variable allows us to
    # re-use some of the field mapping functionality defined in `MappedFieldsSerializerMixin`.
    broker_field_name = "broker"

    def _get_mapped_broker_field(self):
        try:
            return self.Meta.field_mappings[self.broker_field_name]
        except (AttributeError, KeyError):
            # No mapping defined - use broker field name as-is
            return self.broker_field_name

    def _to_internal_value_pre(self, data):
        ret = {**data}
        mapped_broker_field_name = self._get_mapped_broker_field()

        try:
            if ret[mapped_broker_field_name] != connection.tenant.registry_id:
                raise DRFValidationError(
                    detail={
                        mapped_broker_field_name: f"Broker with registry ID '{ret[mapped_broker_field_name]}' does "
                        f"not exist!"
                    },
                    code="broker_does_not_exist",
                )
        except KeyError:
            # 'broker' not provided - ignore
            pass

        else:
            ret[self.broker_field_name] = connection.tenant.id

        return super()._to_internal_value_pre(ret)

    def validate(self, attrs):
        attrs = super().validate(attrs)

        mapped_broker_field_name = self._get_mapped_broker_field()
        try:
            if (
                self.instance
                and connection.tenant.registry_id
                != self.initial_data[mapped_broker_field_name]
            ):
                # Don't allow changing the Broker via serialization
                raise DRFValidationError(
                    detail={
                        mapped_broker_field_name: f"Broker registry ID '{self.initial_data[mapped_broker_field_name]}' "
                        f"in message does not match ID '{connection.tenant.registry_id}' of the active database "
                        f"schema."
                    },
                    code="broker_mismatch",
                )
        except KeyError:
            # 'broker' not provided - ignore
            pass

        return attrs

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        # Inject the broker in the representation
        ret[self._get_mapped_broker_field()] = connection.tenant.registry_id

        return ret


class ClientValidationSerializerMixin(DataProcessingSerializerMixin):
    """
    Validation mixin to ensure that the Client that is linked to various model instances cannot be changed. For
    incoming messages this also checks that the incoming Client matches the value that is currently stored in the
    database.
    """

    client_field_name = "client"

    def _get_mapped_client_field(self):
        try:
            return self.Meta.field_mappings[self.client_field_name]
        except (AttributeError, KeyError):
            # No mapping defined - use client field name as-is
            return self.client_field_name

    def validate(self, attrs):
        attrs = super().validate(attrs)

        mapped_field_name = self._get_mapped_client_field()

        if self.instance:
            client_id = getattr(self.instance, self.client_field_name).id

            try:
                if client_id != self.initial_data[mapped_field_name]:
                    # Don't allow changing the Client via serialization
                    raise DRFValidationError(
                        detail={
                            mapped_field_name: f"Client with ID '{self.initial_data[mapped_field_name]}' "
                            f"in message does not match ID '{client_id}' of the Client that is currently linked "
                            f"to this record in the database."
                        },
                        code="client_mismatch",
                    )
            except KeyError:
                # 'broker' not provided - ignore
                pass

        return attrs

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        try:
            # Inject the client in the representation
            ret[self._get_mapped_client_field()] = getattr(
                self.instance, self.client_field_name
            ).id
        except AttributeError:
            # No Client linked to this record yet - ignore
            pass

        return ret

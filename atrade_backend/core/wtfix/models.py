from wtfix.message.message import generic_message_factory
from wtfix.protocol.common import Tag


class FIXMessageMixin:

    @classmethod
    def get_field_defaults_from_fieldset(cls, fieldset):
        """
        Retrieves the field / value pairs for this model from the provided message.

        :param fieldset: A FIX FieldSet
        :return: A dictionary of fields for this model with values set from message.
        """
        data = {}
        for f in cls._meta.concrete_fields:
            value = None
            fix_tag = getattr(f, "tag", None)
            if fix_tag is None:
                # Not a FIX field - ignore
                continue

            if fix_tag in fieldset:
                value = fieldset[fix_tag].as_str
                if value == "None":
                    value = None

            data[f.attname] = value

        return data

    def generate_fix_message(self, msg_type, *extra):
        fields = [(Tag.MsgType, msg_type)]
        fields += extra

        for f in self._meta.concrete_fields:
            fix_tag = getattr(f, "tag", None)
            if fix_tag is None:
                # Not a FIX field - ignore
                continue

            value = getattr(self, f.name)
            if value is not None:
                fields.append((fix_tag, str(value)))

        return generic_message_factory(*fields)

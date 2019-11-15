from wtfix.message.message import generic_message_factory
from wtfix.protocol.contextlib import connection


class FIXMessageMixin:
    @classmethod
    def get_field_defaults_from_fieldmap(cls, fieldmap):
        """
        Retrieves the field / value pairs for this model from the provided message.

        :param fieldmap: A FIX FieldMap
        :return: A dictionary of fields for this model with values set from message.
        """
        data = {}
        for f in cls._meta.concrete_fields:
            value = None
            fix_tag = getattr(f, "tag", None)
            if fix_tag is None:
                # Not a FIX field - ignore
                continue

            if fix_tag in fieldmap:
                value = str(fieldmap[fix_tag])
                if value == "None":
                    value = None

            data[f.attname] = value

        return data

    def generate_fix_message(self, msg_type):
        fields = [
            (connection.protocol.Tag.MsgType, msg_type)
        ]  # Always include the message type

        for f in self._meta.concrete_fields:
            fix_tag = getattr(f, "tag", None)
            if fix_tag is None:
                # Not a FIX field - ignore
                continue

            value = getattr(self, f.name)
            if value is not None:
                fields.append((fix_tag, str(value)))

        return generic_message_factory(*fields)

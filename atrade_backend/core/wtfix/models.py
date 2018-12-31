class FIXMessageMixin:
    @classmethod
    def get_field_values_from_message(cls, message):
        """
        Retrieves the field / value pairs for this model from the provided message.

        :param message: A FIX message
        :return: A dictionary of fields for this model with values set from message.
        """
        data = {}
        for f in cls._meta.concrete_fields:
            value = None
            fix_tag = getattr(f, "tag", None)
            if fix_tag is None:
                # Not a FIX field - ignore
                continue

            if fix_tag in message:
                value = message[f.tag].as_str

            value = f.clean(value, None)

            if value is not None:
                data[f.attname] = value

        return data

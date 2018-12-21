class FIXMessageMixin:

    @classmethod
    def from_message(cls, message):
        """
        Constructs a new FIX model instance from the FIX message provided.

        :param message: A FIX message
        :return: A FIX model with all of the fields initialized from matching tag numbers in message.
        """
        data = {}
        for f in cls._meta.concrete_fields:
            try:
                if f.tag in message:
                    data[f.attname] = (f.get_prep_value(message[f.tag].as_str))
                    continue
            except AttributeError:
                # Not a FIX field - ignore
                pass

        return cls(**data)

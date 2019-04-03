from datetime import datetime
from distutils.util import strtobool

from django.core.exceptions import ValidationError
from django.db import models

# This module contains a collection of Django Fields that just have a 'tag' attribute mixed in - useful for
# parsing FIX messages into Django models.


class FIXField(models.Field):

    tag = None

    def __init__(self, *args, **kwargs):
        self.tag = kwargs.pop("tag", None)

        super().__init__(*args, **kwargs)

    def __str__(self):
        if not hasattr(self, "model") or self.tag is None:
            return super().__str__()

        return f"{super().__str__()} ({self.tag})"

    def __repr__(self):
        if self.tag is None:
            return super().__repr__()

        return f"{super().__repr__()[:-1]} ({self.tag})>"


class FIXUUIDField(FIXField, models.UUIDField):
    pass


class FIXCharField(FIXField, models.CharField):
    pass


class FIXDateField(FIXField, models.DateField):
    def to_python(self, value):
        try:
            return super().to_python(value)
        except ValidationError:
            # 4AX stores dates in YYYYMMDD format
            return super().to_python(datetime.strptime(value, "%Y%m%d"))


class FIXTimeField(FIXField, models.TimeField):
    pass


class FIXDateTimeField(FIXField, models.DateTimeField):
    def to_python(self, value):
        try:
            return super().to_python(value)
        except ValidationError:
            # 4AX stores datetime in YYYYMMDD-HH:MM:SS.uuu format
            time_components = value.rsplit(".")  # Get micro seconds
            micro = time_components[-1].ljust(6, "0")  # Right fill with up to 6 zeros

            return super().to_python(
                datetime.strptime(f"{time_components[0]}.{micro} +0000", "%Y%m%d-%H:%M:%S.%f %z")
            )


class FIXIntegerField(FIXField, models.IntegerField):
    pass


class FIXBigIntegerField(FIXField, models.BigIntegerField):
    pass


class FIXDecimalField(FIXField, models.DecimalField):
    pass


class FIXBooleanField(FIXField, models.BooleanField):
    def to_python(self, value):
        try:
            return super().to_python(value)
        except ValidationError:
            # Convert string values to boolean equivalents
            return super().to_python(strtobool(str(value)) == 1)


class FIXForeignKey(FIXField, models.ForeignKey):
    def __init__(
        self,
        to,
        on_delete,
        related_name=None,
        related_query_name=None,
        limit_choices_to=None,
        parent_link=False,
        to_field=None,
        db_constraint=True,
        **kwargs,
    ):
        super().__init__(
            to,
            on_delete,
            related_name=related_name,
            related_query_name=related_query_name,
            limit_choices_to=limit_choices_to,
            parent_link=parent_link,
            to_field=to_field,
            db_constraint=db_constraint,
        )


class FIXOneToOneField(FIXField, models.OneToOneField):
    pass

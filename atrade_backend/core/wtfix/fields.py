from datetime import datetime
from distutils.util import strtobool

from django.core.exceptions import ValidationError
from django.db import models


class FIXFieldMixin:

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


class FIXCharField(FIXFieldMixin, models.CharField):
    pass


class FIXDateField(FIXFieldMixin, models.DateField):
    def get_prep_value(self, value):
        try:
            return super().get_prep_value(value)
        except ValidationError:
            # 4AX stores dates in YYYYMMDD format - reformat to YYYY-MM-DD
            return super().get_prep_value(
                datetime.strptime(value, "%Y%m%d").strftime("%Y-%m-%d")
            )


class FIXTimeField(FIXFieldMixin, models.TimeField):
    pass


class FIXDateTimeField(FIXFieldMixin, models.DateTimeField):
    pass


class FIXIntegerField(FIXFieldMixin, models.IntegerField):
    pass


class FIXBigIntegerField(FIXFieldMixin, models.BigIntegerField):
    pass


class FIXBooleanField(FIXFieldMixin, models.BooleanField):
    def get_prep_value(self, value):
        try:
            return super().get_prep_value(value)
        except ValidationError:
            # Convert string values to boolean equivalents
            return super().get_prep_value(strtobool(str(value)) == 1)


class FIXForeignKey(FIXFieldMixin, models.ForeignKey):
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

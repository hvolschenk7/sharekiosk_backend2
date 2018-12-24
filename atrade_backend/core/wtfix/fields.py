from datetime import datetime

from django.core.exceptions import ValidationError
from django.db import models


class FIXFieldMixin:

    tag = None

    def __str__(self):
        if not hasattr(self, "model") or self.tag is None:
            return super().__str__()

        return f"{super().__str__()} ({self.tag})"

    def __repr__(self):
        if self.tag is None:
            return super().__repr__()

        return f"{super().__repr__()[:-1]} ({self.tag})>"


class FIXCharField(FIXFieldMixin, models.CharField):
    def __init__(self, *args, **kwargs):
        self.tag = kwargs.pop("tag", None)

        super().__init__(*args, **kwargs)


def __init__(self, *args, **kwargs):
    self.tag = kwargs.pop("tag", None)

    super().__init__(*args, **kwargs)


class FIXDateField(FIXFieldMixin, models.DateField):
    def __init__(self, *args, **kwargs):
        self.tag = kwargs.pop("tag", None)

        super().__init__(*args, **kwargs)

    def get_prep_value(self, value):
        try:
            return super().get_prep_value(value)
        except ValidationError:
            # 4AX stores dates in YYYYMMDD format - reformat to YYYY-MM-DD
            return super().get_prep_value(
                datetime.strptime(value, "%Y%m%d").strftime("%Y-%m-%d")
            )


class FIXIntegerField(FIXFieldMixin, models.IntegerField):
    def __init__(self, *args, **kwargs):
        self.tag = kwargs.pop("tag", None)

        super().__init__(*args, **kwargs)


class FIXBigIntegerField(FIXFieldMixin, models.BigIntegerField):
    def __init__(self, *args, **kwargs):
        self.tag = kwargs.pop("tag", None)

        super().__init__(*args, **kwargs)


class FIXBooleanField(FIXFieldMixin, models.BooleanField):
    def __init__(self, *args, **kwargs):
        self.tag = kwargs.pop("tag", None)

        super().__init__(*args, **kwargs)

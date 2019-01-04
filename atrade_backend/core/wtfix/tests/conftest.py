from django.db import models

from atrade_backend.core.wtfix import fields
from atrade_backend.core.wtfix.models import FIXMessageMixin


class DummyFixModel(FIXMessageMixin, models.Model):
    char_field = models.CharField(
        max_length=50,
    )

    fix_char_field = fields.FIXCharField(
        tag=1,
        max_length=50,
    )

    fix_bool_field = fields.FIXBooleanField(
        tag=2,
        null=True,
        blank=True,
        default=False
    )

    fix_int_field = fields.FIXIntegerField(
        tag=3,
        null=True,
        blank=True,
        default=False
    )

    class Meta:
        managed = False  # Don't try to run migrations for this model during testing.

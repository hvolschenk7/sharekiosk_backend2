import datetime
import uuid as uuid_lib

from django.core.exceptions import ImproperlyConfigured
from django.db import models
from django.utils.translation import ugettext_lazy as _
from model_utils.models import TimeStampedModel

from ..common.fields import (
    AutoCreatedByField,
    AutoLastModifiedByField,
    AuditedModelFieldTracker,
)


class UUIDModel(models.Model):
    uuid = models.UUIDField(db_index=True, default=uuid_lib.uuid4, editable=False)

    class Meta:
        abstract = True


class DateFramedModel(models.Model):
    """
    An abstract base class model that provides ``start``
    and ``end`` fields to record a timeframe.

    """

    start = models.DateField(
        _("start"),
        default=datetime.date.today,
        null=True,
        blank=True,
        help_text=_("Read-only. Date on which this record was created."),
    )

    end = models.DateField(
        _("end"),
        null=True,
        blank=True,
        help_text=_(
            "Date up until which this record was valid for. Blank if currently still active."
        ),
    )

    class Meta:
        abstract = True


class AuditedModel(TimeStampedModel):
    """
    Based on model_utils.TimeStampedModel

    Adds a reference to the User that created the model instance, or modified it last.

    IMPORTANT: instances of AuditedModel MUST have a django-model-utils FieldTracker. This is used to determine
               if the model has been saved before.
    """

    created_by = AutoCreatedByField()
    modified_by = AutoLastModifiedByField()

    class Meta:
        abstract = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        try:
            # Workaround to ensure that a django-model-utils FieldTracker is added to every AuditModel
            # see: https://github.com/jazzband/django-model-utils/issues/155
            getattr(self, AuditedModelFieldTracker.FIELD_NAME)
        except AttributeError:
            raise ImproperlyConfigured(
                f"AuditedModel '{self.__class__.__name__}' must have "
                f"a '{AuditedModelFieldTracker.FIELD_NAME}' FieldTracker attribute."
            )

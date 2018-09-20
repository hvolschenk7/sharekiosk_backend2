import datetime
import uuid as uuid_lib

from django.db import models
from django.utils.translation import ugettext_lazy as _
from model_utils.models import TimeStampedModel

from ..common.fields import AutoCreatedByField, AutoLastModifiedByField


class UUIDModel(models.Model):
    uuid = models.UUIDField(db_index=True, default=uuid_lib.uuid4, editable=False)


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


class UserTimeStampedModel(TimeStampedModel):
    """
    Based on model_utils.TimeStampedModel

    Adds a link to the User that created the model instance, or modified it last.
    """

    created_by = AutoCreatedByField()
    modified_by = AutoLastModifiedByField()

    class Meta:
        abstract = True

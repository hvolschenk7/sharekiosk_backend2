import datetime
import uuid as uuid_lib

from django.db import models
from django.utils.translation import ugettext_lazy as _


class UUIDModel(models.Model):
    uuid = models.UUIDField(db_index=True, default=uuid_lib.uuid4, editable=False)


class DateFramedModel(models.Model):
    """
    An abstract base class model that provides ``start``
    and ``end`` fields to record a timeframe.

    """

    start = models.DateField(
        _("start"), default=datetime.date.today, null=True, blank=True
    )
    end = models.DateField(_("end"), null=True, blank=True)

    class Meta:
        abstract = True

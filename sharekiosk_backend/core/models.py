import logging
import traceback
import uuid as uuid_lib
import socket

from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.conf import settings as django_settings
from django.db import models, transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from model_utils import Choices
from model_utils.models import TimeStampedModel
from simple_history.models import HistoricalRecords

from ..core import utils
from ..core.fields import (
    AutoCreatedByField,
    AutoLastModifiedByField,
    AuditedModelFieldTracker,
)

logger = logging.getLogger(__name__)


class UUIDModel(models.Model):
    uuid = models.UUIDField(db_index=True, default=uuid_lib.uuid4, editable=False)

    class Meta:
        abstract = True


def today():
    return timezone.now().date()


class DateFramedModel(models.Model):
    """
    An abstract base class model that provides ``start``
    and ``end`` fields to record a timeframe.

    """

    start = models.DateField(
        _("start"),
        default=today,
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

    def validate_no_overlap(self):
        if self.start is None:
            if self.end is None:
                for collision in type(self).objects.filter():
                    if collision != self:
                        raise ValueError(
                            f"There are already other {self._meta.verbose_name_plural} defined. "
                            f"You HAVE to specify non-overlapping dates for the new {self._meta.verbose_name}."
                        )

            else:
                for collision in type(self).objects.filter(
                    Q(start=None) | Q(start__lte=self.end)
                ):
                    if collision != self:
                        raise ValidationError(
                            f"Another {self._meta.verbose_name} already exists for {self.end}."
                        )
        else:
            for collision in type(self).objects.filter(
                Q(end=None) | Q(end__gte=self.start)
            ):
                if collision != self:
                    raise ValidationError(
                        f"Another {self._meta.verbose_name} already exists for {self.start}."
                    )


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
        # Upgrading to Django model utils (5.0.0) breaks this code section
        try:
            # Workaround to ensure that a django-model-utils FieldTracker is added to every CHILD CLASS
            # that implements AuditModel. See: https://github.com/jazzband/django-model-utils/issues/155
            getattr(self, AuditedModelFieldTracker.FIELD_NAME)
        except AttributeError:
            raise ImproperlyConfigured(
                f"AuditedModel '{type(self).__name__}' must have "
                f"a '{AuditedModelFieldTracker.FIELD_NAME}' FieldTracker attribute."
            )


class HistoricalModel(models.Model):
    """
    An abstract base class model that provides the historical data for a model based on the
    django simple_history library.

    """

    history = HistoricalRecords(inherit=True)

    class Meta:
        abstract = True


class ConnectionStatus(TimeStampedModel):
    STATUS_CHOICES = Choices(
        ("online", _("Online")), ("offline", _("Offline")), ("timeout", _("Timeout"))
    )

    host = models.CharField(
        _("host"),
        max_length=15,
        editable=False,
        help_text=_("Required. Host name or IP address of the server."),
    )

    port = models.IntegerField(
        _("port number"),
        editable=False,
        help_text=_("Required. Port number of the server."),
    )

    alias = models.CharField(
        _("alias"),
        max_length=15,
        null=True,
        blank=True,
        help_text=_("Human-friendly name for this connection."),
    )

    status = models.CharField(
        _("status"),
        max_length=15,
        choices=STATUS_CHOICES,
        default=STATUS_CHOICES.offline,
        editable=False,
        help_text=_("Required. Connection status. Defaults to 'offline'."),
    )

    exception = models.CharField(
        _("exception"),
        max_length=1000,
        editable=False,
        null=True,
        blank=True,
        help_text=_("The exception that was raised when the connection was checked."),
    )

    traceback = models.TextField(
        _("traceback"),
        null=True,
        blank=True,
        editable=False,
        help_text=_("The exception traceback."),
    )

    class Meta:
        verbose_name = _("connection status")
        verbose_name_plural = _("connection statuses")
        db_table = "connection_status"

        constraints = [
            models.UniqueConstraint(fields=["host", "port"], name="unique connection")
        ]

    @classmethod
    def _get_status(cls, host, port):
        logger.info(f"Attempting connection to {host}:{port}...")
        can_connect, exception = utils.can_connect(host, port)
        if can_connect is True:
            logger.info("Connection established!")
            return ConnectionStatus.STATUS_CHOICES.online, exception
        else:
            if type(exception) is socket.timeout:
                logger.warning("Connection timed out!")
                return ConnectionStatus.STATUS_CHOICES.timeout, exception
            elif type(exception) is ConnectionRefusedError:
                logger.warning("Connection refused!")
                return ConnectionStatus.STATUS_CHOICES.offline, exception
            else:
                raise exception

    @classmethod
    def update_or_create(cls, host, port, status=None):
        try:
            logger.info(
                f"Looking for '{host}:{port}' connection history in database..."
            )

            with transaction.atomic():
                connection = ConnectionStatus.objects.select_for_update().get(
                    host=host, port=port
                )
                logger.info(
                    f"Connection status was last changed on {connection.modified}."
                )

                exception = None
                if status is None:
                    status, exception = cls._get_status(host, port)
                if status != connection.status:
                    logger.info(
                        f"Status has changed from '{connection.status}' to '{status}'."
                    )
                    connection.status = status
                    connection.exception = (
                        str(exception) if exception is not None else None
                    )
                    connection.traceback = (
                        str(exception.__traceback__) if exception is not None else None
                    )
                    logger.info(
                        f"Saving new connection status to database: {connection}."
                    )
                    connection.save()
                else:
                    logger.info("Connection status has not changed.")

        except ConnectionStatus.DoesNotExist:
            logger.info("Connection history not found!")
            status, exception = cls._get_status(host, port)
            tb = exception.__traceback__ if exception is not None else None
            connection = ConnectionStatus(
                host=host,
                port=port,
                status=status,
                exception=str(exception),
                traceback=str(
                    traceback.format_exception(type(exception), exception, tb)
                ),
            )
            logger.info(f"Saving initial connection history: {connection}.")
            connection.save()

        return connection

    def __str__(self):
        string_representation = ""
        if self.alias is not None and len(self.alias) > 0:
            string_representation += self.alias
        else:
            string_representation += f"{self.host}:{self.port}"

        return (
            f"{string_representation} - {self.get_status_display()} ({self.exception})"
        )


# Only sane way to customize a field of the superclass.
ConnectionStatus._meta.get_field("modified").verbose_name = _("Status changed")


class ServicesStatus(TimeStampedModel):
    STATUS_CHOICES = Choices(
        ("running", _("RUNNING")), ("stopped", _("STOPPED")), ("fatal", _("FATAL")),
        ("unknown", _("UNKNOWN")), ("starting", _("STARTING")), ("backoff", _("BACKOFF")),
        ("stopping", _("STOPPING")), ("exited", _("EXITED")), ("uninit", _("UNINIT"))
    )

    server_service_name = models.CharField(
        _("server_service_name"),
        max_length=255,
        help_text=_("Required. The name of the service as in the server.")
    )
    status = models.CharField(
        _("status"),
        max_length=15,
        choices=STATUS_CHOICES,
        default=STATUS_CHOICES.unknown,
        help_text=_("Required. Service status."),
    )
    name = models.CharField(
        _("name"),
        max_length=15,
        help_text=_("Human-friendly name for this service."),
    )

    change_tracker = AuditedModelFieldTracker()

    class Meta:
        verbose_name = _("service status")
        verbose_name_plural = _("service statuses")
        db_table = "service_status"

    def __str__(self):
        return self.name


class ServiceStatusLog(TimeStampedModel):
    service = models.ForeignKey(
        ServicesStatus,
        null=True,
        on_delete=models.DO_NOTHING,
        help_text=_("Required. The specific service that this log entry belongs to."),
    )
    previous_status = models.CharField(
        max_length=15,
        null=True,
        blank=True,
        help_text=_("The status of this service before the execution / invocation of the service.")
    )
    modified_by = models.ForeignKey(
        django_settings.AUTH_USER_MODEL,
        null=True,
        related_name="modified_by",
        on_delete=models.DO_NOTHING,
        help_text=_("Required. The specific user that invoked any action on the service."),
    )
    new_status = models.CharField(
        max_length=15,
        null=True,
        blank=True,
        help_text=_("The status of this service after the execution / invocation of the service.")
    )
    message = models.TextField(
        _("message"),
        null=True,
        blank=True,
        help_text=_("The message for this attempt to change the status of the service.")
    )
    exception = models.TextField(
        _("exception"),
        null=True,
        blank=True,
        help_text=_("The exception that was raised when the service was checked."),
    )

    class Meta:
        verbose_name = _("service status log")
        verbose_name_plural = _("service statuses log")
        db_table = "service_status_log"

    def __str__(self):
        return str(self.service.name) + ": " + str(self.new_status)

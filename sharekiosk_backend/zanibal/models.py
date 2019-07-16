import csv
import io
import json
import logging

from allauth.account.adapter import get_adapter
from allauth.account.models import EmailAddress
from django.conf import settings
from django.core.exceptions import ValidationError
from rest_framework.exceptions import ValidationError as SerializerValidationError
from django.core.validators import FileExtensionValidator
from django.db import models, IntegrityError
from django.forms import modelform_factory
from django.utils import timezone
from django.utils.translation import ugettext_lazy as _
from model_utils.models import TimeStampedModel
from tenacity import RetryError

from sharekiosk_backend.core.utils import tenacious_get
from config.settings.base import REDIS_LOGGER
from ..clients.models import Client
from ..core.logging.utils import EVENT_TYPE, RESULT

redis_logger = logging.getLogger(REDIS_LOGGER)


class ZanibalClientReport(TimeStampedModel):

    file = models.FileField(
        upload_to="zanibal_client_reports/",
        validators=[FileExtensionValidator(["csv"])],
    )
    notes = models.CharField(blank=True, max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    last_processed = models.DateTimeField(null=True, blank=True)

    @classmethod
    def upload_client_ids_from_report(cls, report):

        report_file = report.file.open(mode="r")
        rows = io.StringIO(report_file.read())

        # Generate a dict per row, with the first CSV row being the keys.
        for client_row in csv.DictReader(
            rows,
            fieldnames=[
                "zanibal_id",
                "zanibal_client_number",
                "label",
                "blank_",
                "broker_account_id",
                "clearing_house_id",
                "id_number",
            ],
            delimiter=";",
        ):
            cls.validated_client_id_upsert(client_row, report)

    @classmethod
    def validated_client_id_upsert(cls, data, report):
        """
        Insert / update the ZanibalClientID record, using a dynamic form to validate the data first.

        :param data: The data for the new / updated record
        :param report: The report file that this ID was read from
        :return:
        """

        UPDATED = "updated"
        SKIPPED = "skipped"
        INSERTED = "inserted"
        ERROR = "error"

        # Bind the client_id data to the ZanibalClientIDForm.
        # Exclude 'from_report' FileField Django does not allow initial values for this type of field
        form = None
        form_class = modelform_factory(ZanibalClientID, exclude={"from_report"})
        try:
            client_id = ZanibalClientID.objects.get(zanibal_id=data["zanibal_id"])
            form = form_class(data=data, instance=client_id)
            action = UPDATED

        except ValueError as e:

            if not str.isdigit(data["zanibal_id"]):
                # Skip header / footer line
                redis_logger.warning(
                    f"Skipped '{' '.join(data.values())}'",
                    extra={EVENT_TYPE: "line_item", RESULT: SKIPPED},
                )
            else:
                # Something unexpected happened, re-raise
                redis_logger.error(
                    f"Error processing '{data}'",
                    extra={EVENT_TYPE: "line_item", RESULT: ERROR},
                )
                raise e

        except ZanibalClientID.DoesNotExist:
            # Client does not exist in database yet - add it.
            form = form_class(data=data)
            action = INSERTED

        # Check to see if the client_id data is valid.
        if form is not None:
            if form.is_valid():

                # Manually set 'from_report' as it is not possible to pass initial values to the form.
                form.instance.from_report = report

                form.save()
                redis_logger.info(
                    f"{action.capitalize()} {data['zanibal_id']} - {data['label']}",
                    extra={EVENT_TYPE: "line_item", RESULT: action},
                )
            else:
                redis_logger.error(
                    f"Error loading {data['zanibal_id']} - {data['label']}: {json.dumps(form.errors, indent=1)}",
                    extra={EVENT_TYPE: "line_item", RESULT: ERROR},
                )

    def __str__(self):
        return f"{self.file.name} ({self.notes})"


class ZanibalClientID(TimeStampedModel):

    from_report = models.ForeignKey(
        ZanibalClientReport, null=True, on_delete=models.SET_NULL
    )

    zanibal_id = models.IntegerField(unique=True)
    label = models.CharField(max_length=255)
    broker_account_id = models.IntegerField(
        _("broker account ID"), unique=True, blank=True, null=True
    )
    clearing_house_id = models.IntegerField(
        _("clearing house ID"), unique=True, blank=True, null=True
    )

    last_synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("Zanibal client ID")
        verbose_name_plural = _("Zanibal client IDs")

    @classmethod
    def _log_serialization_errors(cls, errors, client_data):
        for serializer_name, errors in errors.items():
            for error in errors.items():
                redis_logger.warning(
                    f"{json.dumps(error, indent=1)}",
                    extra={EVENT_TYPE: "field", RESULT: "field error"},
                )
        redis_logger.error(
            f"Error serializing {client_data['id']} ({client_data['label']})",
            extra={EVENT_TYPE: "client_id", RESULT: "serialization error"},
        )

    @classmethod
    def _log_form_errors(cls, errors, data):
        for form_name, error in errors.items():
            for field_name, field_error in error[1].items():
                field_data = data.get(f"{error[0]}-{field_name}", "None")
                redis_logger.warning(
                    f"{form_name} {field_name}: {field_data} - {json.dumps(field_error, indent=1)}",
                    extra={EVENT_TYPE: "field", RESULT: "field error"},
                )
        redis_logger.error(
            f"Error syncing {data['client-zanibal_id']} "
            f"({data.get('juristic_person_company-name', data.get('contact-first_name') + ' ' + (data.get('contact-last_name')))})",  # noqa
            extra={EVENT_TYPE: "client_id", RESULT: "sync error"},
        )

    @classmethod
    def sync_client_form_zanibal_backend(cls, id_, api_client):
        from sharekiosk_backend.zanibal.api import serializers

        UPDATED = "updated"
        INSERTED = "inserted"

        redis_logger.info(f"Now syncing '{id_}'...")

        try:
            client_data = tenacious_get(
                api_client,
                f"{settings.ZANIBAL_BACKEND_URL}{settings.ZANIBAL_API_ENDPOINT}/security/customer/id/{id_}",
            )
        except RetryError:
            redis_logger.error(f"Error fetching '{id_}', maximum retries exceeded.")
            return

        # Add missing fields that do are not provided by Zanibal API
        client_id = ZanibalClientID.objects.get(zanibal_id=client_data["id"])
        client_data["account_id"] = client_id.broker_account_id
        client_data["client_id"] = client_id.clearing_house_id

        errors = {}
        # Deserialize client
        try:
            client = Client.objects.get(zanibal_id=client_data["id"])
            client_serializer = serializers.ClientMigrationSerializerV1(
                client, data=client_data
            )

            action = UPDATED

        except Client.DoesNotExist:
            client_serializer = serializers.ClientMigrationSerializerV1(
                data=client_data
            )

            action = INSERTED

        if not client_serializer.is_valid():
            errors[type(client_serializer).__name__] = client_serializer.errors

        if errors:
            cls._log_serialization_errors(errors, client_data)
            return

        try:
            client = client_serializer.save()
            cls._post_process_client(client, client_data)

            client_id.last_synced_at = timezone.now()
            client_id.save()

            redis_logger.info(
                f"{action.capitalize()} {client.get_full_name()}",
                extra={EVENT_TYPE: "client_id", RESULT: action},
            )
        except ValidationError as e:
            redis_logger.error(
                f"Error loading {client_data['id']}: {json.dumps(e.messages, indent=1)}",
                extra={EVENT_TYPE: "line_item", RESULT: "error"},
            )
        except SerializerValidationError as e:
            redis_logger.error(
                f"Error loading {client_data['id']}: {json.dumps(e.get_full_details(), indent=1)}",
                extra={EVENT_TYPE: "line_item", RESULT: "error"},
            )

        return

    @classmethod
    def _post_process_client(cls, client, client_data):

        get_adapter().set_password(client.user, client_data["portalPassword"])

        # Simulate the user having registered and confirmed their email address.
        try:
            email = EmailAddress.objects.add_email(
                None, user=client.user, email=client.user.email, confirm=False
            )
            email.primary = True
            email.verified = True
            email.save()
        except IntegrityError as e:
            if (
                settings.ZANIBAL_DATA_SCRAMBLE is True
                and client.user.email == "portal@atrade.co.za"
            ):
                # Scrambling test data - ignore duplicate error
                pass
            else:
                raise e

    def __str__(self):
        return f"{self.zanibal_id} ({self.label})"

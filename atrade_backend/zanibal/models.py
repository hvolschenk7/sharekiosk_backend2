import csv
import io
import json

from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models
from django.forms import modelform_factory
from django.utils.translation import ugettext_lazy as _
from model_utils.models import TimeStampedModel

from ..common.forms import NestedModelForm
from ..clients.forms import IndividualClientForm, OrganizationClientForm
from ..clients.api.serializers import NestingSerializerMixin
from ..clients.models import Client, Bank
from ..common.utils import EventLog


class ZanibalClientReport(TimeStampedModel):

    file = models.FileField(
        upload_to="zanibal_client_reports/",
        validators=[FileExtensionValidator(["csv"])],
    )
    notes = models.CharField(blank=True, max_length=255)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    last_processed = models.DateTimeField(null=True, blank=True)

    @classmethod
    def upload_client_ids_from_report(cls, report, event_log=None):

        report_file = report.file.open(mode="r")
        rows = io.StringIO(report_file.read())

        # Generate a dict per row, with the first CSV row being the keys.
        for client_row in csv.DictReader(
            rows,
            fieldnames=[
                "zanibal_id",
                "zanibal_client_number",
                "broker_account_id",
                "clearing_house_id",
                "label",
            ],
            delimiter=";",
        ):
            cls.validated_client_id_upsert(client_row, report, event_log=event_log)

    @classmethod
    def validated_client_id_upsert(cls, data, report, event_log: EventLog = None):
        """
        Insert / update the ZanibalClientID record, using a dynamic form to validate the data first.

        :param data: The data for the new / updated record
        :param report: The report file that this ID was read from
        :param event_log: A log of all of the upsert events
        :return:
        """

        UPDATED = "updated"
        SKIPPED = "skipped"
        INSERTED = "inserted"
        ERROR = "error"

        if event_log is None:
            event_log = EventLog()

        # Bind the client_id data to the ZanibalClientIDForm.
        # Exclude 'from_report' FileField Django does not allow initial values for this type of field
        form_class = modelform_factory(ZanibalClientID, exclude={"from_report"})
        try:
            client_id = ZanibalClientID.objects.get(zanibal_id=data["zanibal_id"])
            form = form_class(data=data, instance=client_id)
            action = UPDATED

        except ValueError as e:

            if not str.isdigit(data["zanibal_id"]):
                # Skip header / footer line
                event_log.log(
                    EventLog.WARNING,
                    f"Skipped '{' '.join(data.values())}'",
                    type="line_item",
                    result=SKIPPED,
                )
                return event_log
            else:
                # Something unexpected happened, re-raise
                event_log.log(
                    EventLog.ERROR,
                    f"Error processing '{data}'",
                    type="line_item",
                    result=ERROR,
                )
                raise e

        except ZanibalClientID.DoesNotExist:
            # Client does not exist in database yet - add it.
            form = form_class(data=data)
            action = INSERTED

        # Check to see if the client_id data is valid.
        if form.is_valid():

            # Manually set 'from_report' as it is not possible to pass initial values to the form.
            form.instance.from_report = report

            form.save()
            event_log.log(
                EventLog.INFO,
                f"{action.capitalize()} {data['zanibal_id']} - {data['label']}",
                type="line_item",
                result=action,
            )
        else:
            event_log.log(
                EventLog.ERROR,
                f"Error loading {data['zanibal_id']} - {data['label']}: {json.dumps(form.errors, indent=1)}",
                type="line_item",
                result=ERROR,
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
        verbose_name = _("Zanibal Client ID")
        verbose_name_plural = _("Zanibal Client IDs")

    @classmethod
    def _log_serialization_errors(cls, errors, event_log, client_data):
        event_log.log(
            EventLog.ERROR,
            f"Error serializing {client_data['id']} ({client_data['label']})",
            type="client",
            result="serialization error",
        )
        for serializer_name, errors in errors.items():
            event_log.log(
                EventLog.ERROR,
                f"{serializer_name}:",
                type="serializer",
                result="serializer error",
            )
            for error in errors.items():
                event_log.log(
                    EventLog.WARNING,
                    f"{json.dumps(error, indent=1)}",
                    type="field",
                    result="field error",
                )

    @classmethod
    def _log_form_errors(cls, errors, event_log, data):
        event_log.log(
            EventLog.ERROR,
            f"Error syncing {data['client-zanibal_id']} "
            f"({data.get('juristic_person_organization-company_name', data.get('contact-first_name') + ' ' + (data.get('contact-last_name')))})",
            type="client",
            result="sync error",
        )
        for form_name, error in errors.items():
            event_log.log(
                EventLog.INFO, f"{form_name}:", type="form", result="form error"
            )
            for field_name, field_error in error[1].items():
                field_data = data.get(f"{error[0]}-{field_name}", "None")
                event_log.log(
                    EventLog.WARNING,
                    f"{field_name} {field_data} - {json.dumps(field_error, indent=1)}",
                    type="field",
                    result="field error",
                )

    @classmethod
    def sync_client_form_zanibal_backend(cls, id, api_client, event_log=None):
        from atrade_backend.clients.api import serializers

        client_data = api_client.get(
            f"{settings.ZANIBAL_API_ENDPOINT}/security/customer/id/{id}", format="json"
        )

        errors = {}
        # Deserialize client
        serializer = serializers.ClientSerializerVersion1(data=client_data)

        if serializer.is_valid():
            validated_data = serializer.validated_data
        else:
            errors[serializer.__class__.__name__] = serializer.errors
            validated_data = {}

        if "nexofKin" in client_data:
            # Deserialize next of kin
            serializer = serializers.NextOfKinSerializerV1(data=client_data)
            if serializer.is_valid():
                validated_data["next_of_kin"] = {**serializer.validated_data}
            else:
                errors[serializer.__class__.__name__] = serializer.errors
                validated_data = {}

            if errors:
                cls._log_serialization_errors(errors, event_log, client_data)
                return

        flat_data = NestingSerializerMixin.flatten_json_data(
            validated_data, root_prefix="client"
        )

        cls.validated_client_upsert(flat_data, event_log=event_log)
        return

    @classmethod
    def _bank_upsert(cls, data, event_log=None):
        # Create the bank name if it does not already exist
        bank_name = data["bank_name-name"]
        try:
            Bank.objects.get(name=bank_name)
        except Bank.DoesNotExist:
            bank = Bank(name=bank_name)
            bank.save()
            event_log.log(
                EventLog.SUCCESS,
                f"Created new bank '{bank_name}'"
            )

        data.pop("bank_name-name")
        data["bank_account-bank_name"] = bank_name


    @classmethod
    def validated_client_upsert(cls, data, event_log=None):
        """
        Insert / update the Zanibal client record, using a dynamic form to validate the data first.

        :param data: The data for the new / updated record
        :param report: The report file that this ID was read from
        :param event_log: A log of all of the upsert events
        :return:
        """

        UPDATED = "updated"
        INSERTED = "inserted"

        if event_log is None:
            event_log = EventLog()

        # Bind the client data to the Client form.
        form_kwargs = {"data": data}
        client = None
        try:
            client = Client.objects.get(zanibal_id=data["client-zanibal_id"])
            form_kwargs["instance"] = client
            action = UPDATED

        except Client.DoesNotExist:
            # Client does not exist in database yet - add it.
            form_kwargs["instance"] = None
            action = INSERTED

        if data.get("juristic_person_individual-identifier", None) is not None:
            form_class = IndividualClientForm
        else:
            form_class = OrganizationClientForm

        cls._bank_upsert(data)

        # TODO: Create custom serializer for YearlessDateField?
        # Default blank values for company tax year end
        data["juristic_person_organization-company_tax_year_end_0"] = ""
        data["juristic_person_organization-company_tax_year_end_1"] = ""

        form = form_class(data=data, instance=client)
        forms = form.get_nested_forms(**form_kwargs)

        if "next_of_kin-name" not in data:
            forms.pop("next_of_kin")

        errors = {}
        for form in forms.values():
            # Run through all of the form validations
            if not form.is_valid():
                errors[form.Meta.model.__name__] = (form.prefix, form.errors)

        if errors:
            cls._log_form_errors(errors, event_log, data)
        else:
            client = NestedModelForm.save_forms(forms)
            user = client.user
            user.set_password(forms["user"].data["user-password"])
            user.save()

            event_log.log(
                EventLog.INFO,
                f"{action.capitalize()} {client.get_full_name()}",
                type="client",
                result=action,
            )

    def __str__(self):
        return f"{self.zanibal_id} ({self.label})"

import csv
import io

from django import forms

from atrade_backend.clients.models import ZanibalClient, ZanibalAgentReport
from atrade_backend.clients.utils import (
    SyncStatisticsCollector,
    ProcessLog,
    DefaultSyncStatistics,
)


class ZanibalAgentReportForm(forms.ModelForm):
    class Meta:
        model = ZanibalAgentReport
        fields = ("file", "notes")


class ZanibalClientForm(forms.ModelForm):
    class Meta:
        model = ZanibalClient
        fields = ("id", "zanibal_id", "label")

    @staticmethod
    def sync_clients(report, stats=None, process_log=None):

        report_file = report.file.open(mode="r")
        rows = io.StringIO(report_file.read())

        # Generate a dict per row, with the first CSV row being the keys.
        for client_row in csv.DictReader(
            rows, fieldnames=["zanibal_id", "id", "label"], delimiter=";"
        ):

            ZanibalClientForm.sync_client(
                client_row, report, stats=stats, process_log=process_log
            )

    @staticmethod
    def sync_client(client_data, report, stats=None, process_log=None):

        if stats is None:
            stats = SyncStatisticsCollector()

        if process_log is None:
            process_log = ProcessLog()

        stats.increment(DefaultSyncStatistics.PROCESSED)
        # Bind the client data to the ZanibalClientForm.
        try:
            client = ZanibalClient.objects.get(pk=client_data["id"])
            form = ZanibalClientForm(client_data, instance=client)
            action = DefaultSyncStatistics.UPDATED
        except ValueError as e:

            if not str.isdigit(client_data["id"]):
                # Skip header / footer line
                process_log.append_message(
                    ProcessLog.WARNING, f"Skipped '{' '.join(client_data.values())}'"
                )
                stats.increment(DefaultSyncStatistics.SKIPPED)
                return stats, process_log
            else:
                # Something unexpected happened, re-raise
                stats.increment(DefaultSyncStatistics.ERRORS)
                raise e

        except ZanibalClient.DoesNotExist:
            # Client does not exist in database yet - add it.
            form = ZanibalClientForm(client_data)
            action = DefaultSyncStatistics.ADDED

        # Check to see if the client data is valid.
        if form.is_valid():

            # Client data is valid so save the record.
            # Update read-only fields
            form.instance.from_report = report
            form.save()
            stats.increment(action)

            process_log.append_message(
                ProcessLog.INFO,
                f"{action.capitalize()} {client_data['id']} - {client_data['label']}",
            )
        else:
            stats.increment(DefaultSyncStatistics.ERRORS)

            process_log.append_message(
                ProcessLog.ERROR,
                f"Error loading {client_data['id']} - {client_data['label']}: {form.errors.as_json()}",
            )

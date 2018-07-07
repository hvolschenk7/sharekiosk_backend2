import csv
import io

from django import forms

from atrade_backend.clients.models import ZanibalClient, ZanibalAgentReport


class ZanibalAgentReportForm(forms.ModelForm):
    class Meta:
        model = ZanibalAgentReport
        fields = ('file', 'notes' )


class ZanibalClientForm(forms.ModelForm):
    class Meta:
        model = ZanibalClient
        fields = ('id', 'zanibal_id', 'label')

    @staticmethod
    def sync_clients(agent_report_ids):

        for report in ZanibalAgentReport.objects.filter(pk__in=[int(pk) for pk in agent_report_ids]):
            report_file = report.file.open(mode="r")
            rows = report_file.read()
            rows = io.StringIO(rows)

            ADD = 'add'
            UPDATE = 'update'
            SKIP = 'skip'
            PROCESS = 'process'
            ERROR = 'error'

            stats = {
                ADD: 0,
                UPDATE: 0,
                SKIP: 0,
                PROCESS: 0,
                ERROR: 0
            }

            process_log = []
            # Generate a dict per row, with the first CSV row being the keys.
            for row in csv.DictReader(rows, fieldnames=['zanibal_id', 'id', 'label' ], delimiter=';'):
                stats[PROCESS] += 1
                # Bind the row data to the ZanibalClientForm.
                try:
                    client = ZanibalClient.objects.get(pk=row['id'])
                    form = ZanibalClientForm(row, instance = client)
                    operation_key = UPDATE
                except ValueError as e:
                    if not str.isdigit(row['id']):
                        # Skip header / footer line
                        process_log.append(f"Skipped row {row}")
                        stats[SKIP] += 1
                        continue
                    else:
                        # Something unexpected happened, re-raise
                        stats[ERROR] += 1
                        raise e
                except ZanibalClient.DoesNotExist:
                    # Client does not exist in database yet - add it.
                    form = ZanibalClientForm(row)
                    operation_key = ADD

                # Check to see if the row data is valid.
                if form.is_valid():
                    # Row data is valid so save the record.
                    form.save()

                    # Update read-only fields
                    client = ZanibalClient.objects.get(pk=row['id'])
                    client.from_report = report
                    client.save()

                    stats[operation_key] += 1
                    process_log.append(f"Added row {row}")
                else:
                    stats[ERROR] += 1
                    process_log.append(row)
                    process_log.append(form.errors.as_data())

            return stats, process_log

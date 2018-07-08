import csv
import io

from django import forms

from atrade_backend.clients.models import ZanibalClient, ZanibalAgentReport


class ZanibalAgentReportForm(forms.ModelForm):

    class Meta:
        model = ZanibalAgentReport
        fields = ('file', 'notes')


class ZanibalClientForm(forms.ModelForm):

    class Meta:
        model = ZanibalClient
        fields = ('id', 'zanibal_id', 'label')

    @staticmethod
    def sync_clients(report):

        report_file = report.file.open(mode="r")
        rows = io.StringIO(report_file.read())

        stats = {'added': 0, 'updated': 0, 'skipped': 0, 'processed': 0, 'errors': 0}
        process_log = []

        # Generate a dict per row, with the first CSV row being the keys.
        for row in csv.DictReader(rows, fieldnames=['zanibal_id', 'id', 'label'], delimiter=';'):

            stats['processed'] += 1
            # Bind the row data to the ZanibalClientForm.
            try:
                client = ZanibalClient.objects.get(pk=row['id'])
                form = ZanibalClientForm(row, instance=client)
                action = 'updated'
            except ValueError as e:

                if not str.isdigit(row['id']):
                    # Skip header / footer line
                    process_log.append(('warning', f"Skipped '{' '.join(row.values())}'"))
                    stats['skipped'] += 1
                    continue
                else:
                    # Something unexpected happened, re-raise
                    stats['errors'] += 1
                    raise e

            except ZanibalClient.DoesNotExist:
                # Client does not exist in database yet - add it.
                form = ZanibalClientForm(row)
                action = 'added'

            # Check to see if the row data is valid.
            if form.is_valid():

                # Row data is valid so save the record.
                # Update read-only fields
                form.instance.from_report = report
                form.save()
                stats[action] += 1

                process_log.append(('info', f"{action.capitalize()} {row['id']} - {row['label']}"))
            else:
                stats['errors'] += 1

                process_log.append(('danger', f"Error loading {row['id']} - {row['label']}: {form.errors.as_json()}"))

        return stats, process_log

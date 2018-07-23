from django.contrib import admin
from django.contrib.contenttypes.models import ContentType
from django.http import HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import reverse, path

from .utils import EventLog
from . import models

admin.site.register(models.Bank)
admin.site.register(models.Client)
admin.site.register(models.Contact)
admin.site.register(models.Organization)
admin.site.register(models.Individual)
admin.site.register(models.NextOfKin)


class ZanibalAgentReportAdmin(admin.ModelAdmin):

    fieldsets = [
        (None, {"fields": ["file", "notes"]}),
        # ('Date information', {'fields': ['uploaded_at'], 'classes': ['collapse']}),
    ]

    list_display = ("pk", "file", "notes", "uploaded_at", "last_processed")
    list_filter = ["uploaded_at", "last_processed"]
    actions = ["upload_client_ids_from_selected_reports"]

    def get_urls(self):

        urls = super().get_urls()
        report_urls = [
            path(
                "upload/<int:ct>/",
                self.admin_site.admin_view(self.upload_results_view),
                name="upload",
            )
        ]

        return report_urls + urls

    def upload_results_view(self, request, ct):
        ids = request.GET.get("ids").split(",")

        event_log = EventLog()

        for report in models.ZanibalAgentReport.objects.filter(
            pk__in=[int(pk) for pk in ids]
        ):

            models.ZanibalAgentReport.upload_client_records_from_agent_report(
                report, event_log=event_log
            )
            event_log.log(
                EventLog.INFO,
                f"Processed report '{report}'",
                type="report",
                result="processed",
            )

        context = dict(
            # Include common variables for rendering the admin template.
            self.admin_site.each_context(request),
            num_processed=event_log.enumerate_by(["type"]),
            results=list(event_log.enumerate_by(["result"]).items()),
            event_log=event_log,
            title="Upload results",
        )
        return TemplateResponse(request, "zanibal_client_id_upload_results.html", context)

    def upload_client_ids_from_selected_reports(self, request, queryset):

        selected = request.POST.getlist(admin.ACTION_CHECKBOX_NAME)
        ct = ContentType.objects.get_for_model(queryset.model)

        return HttpResponseRedirect(
            reverse("admin:upload", args=(ct.pk,)) + f"?ids={','.join(selected)}"
        )

    upload_client_ids_from_selected_reports.short_description = (
        "Upload client IDs from selected reports"
    )


admin.site.register(models.ZanibalAgentReport, ZanibalAgentReportAdmin)


class ZanibalClientAdmin(admin.ModelAdmin):

    fieldsets = [
        (
            None,
            {"fields": ["from_report", "id", "zanibal_id", "label", "last_synced_at"]},
        )
    ]

    list_display = ("zanibal_id", "label", "from_report", "created", "last_synced_at")
    list_filter = ["from_report", "last_synced_at"]
    search_fields = ["zanibal_id", "label"]
    readonly_fields = ["from_report", "id", "last_synced_at"]

    actions = ["sync_selected_clients_from_zanibal"]

    def sync_selected_clients(self, request, queryset):

        selected = request.POST.getlist(admin.ACTION_CHECKBOX_NAME)
        ct = ContentType.objects.get_for_model(queryset.model)

        return HttpResponseRedirect(
            "/clients/zanibal_sync/?ct=%s&ids=%s" % (ct.pk, ",".join(selected))
        )


admin.site.register(models.ZanibalClientID, ZanibalClientAdmin)

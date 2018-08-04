import coreapi
from django.conf import settings
from django.contrib import admin
from django.contrib.contenttypes.models import ContentType
from django.http import HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import reverse, path

import atrade_backend.zanibal.models
from ..clients.utils import EventLog
from ..clients import models
from .api import transports

admin.site.register(models.Address)
admin.site.register(models.Bank)
admin.site.register(models.BankAccount)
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
        agent_report_urls = [
            path(
                "upload/<int:ct>/",
                self.admin_site.admin_view(self.upload_results_view),
                name="upload",
            )
        ]

        return agent_report_urls + urls

    def upload_results_view(self, request, ct):
        ids = request.GET.get("ids").split(",")

        event_log = EventLog()

        for report in atrade_backend.zanibal.models.ZanibalAgentReport.objects.filter(
            pk__in=[int(pk) for pk in ids]
        ):

            atrade_backend.zanibal.models.ZanibalAgentReport.upload_client_ids_from_agent_report(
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
        return TemplateResponse(
            request, "zanibal/zanibal_client_id_upload_results.html", context
        )

    def upload_client_ids_from_selected_reports(self, request, queryset):

        selected = request.POST.getlist(admin.ACTION_CHECKBOX_NAME)
        ct = ContentType.objects.get_for_model(queryset.model)

        return HttpResponseRedirect(
            reverse("admin:upload", args=(ct.pk,)) + f"?ids={','.join(selected)}"
        )

    upload_client_ids_from_selected_reports.short_description = (
        "Upload client IDs from selected reports"
    )


admin.site.register(
    atrade_backend.zanibal.models.ZanibalAgentReport, ZanibalAgentReportAdmin
)


class ZanibalClientIDAdmin(admin.ModelAdmin):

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

    actions = ["sync_selected_clients"]

    def get_urls(self):

        urls = super().get_urls()
        client_id_urls = [
            path(
                "sync/<int:ct>/",
                self.admin_site.admin_view(self.sync_results_view),
                name="sync",
            )
        ]

        return client_id_urls + urls

    def sync_results_view(self, request, ct):
        ids = request.GET.get("ids").split(",")

        event_log = EventLog()

        auth = coreapi.auth.BasicAuthentication(
            username=settings.ZANIBAL_API_USERNAME,
            password=settings.ZANIBAL_API_PASSWORD,
        )
        api_client = coreapi.Client(
            transports=[transports.ZanibalHTTPTransport(auth=auth)]
        )

        for client_id in atrade_backend.zanibal.models.ZanibalClientID.objects.filter(
            pk__in=[int(pk) for pk in ids]
        ):

            atrade_backend.zanibal.models.ZanibalClientID.sync_client_form_zanibal_backend(
                client_id.zanibal_id, api_client, event_log=event_log
            )

            event_log.log(
                EventLog.INFO,
                f"Processed Zanibal client ID '{client_id}'",
                type="id",
                result="processed",
            )

        context = dict(
            # Include common variables for rendering the admin template.
            self.admin_site.each_context(request),
            num_processed=event_log.enumerate_by(["type"]),
            results=list(event_log.enumerate_by(["result"]).items()),
            event_log=event_log,
            title="Sync results",
        )
        return TemplateResponse(
            request, "zanibal/zanibal_client_sync_results.html", context
        )

    def sync_selected_clients(self, request, queryset):

        selected = request.POST.getlist(admin.ACTION_CHECKBOX_NAME)
        ct = ContentType.objects.get_for_model(queryset.model)

        return HttpResponseRedirect(
            reverse("admin:sync", args=(ct.pk,)) + f"?ids={','.join(selected)}"
        )

    sync_selected_clients.short_description = (
        "Sync selected clients from Zanibal back-end"
    )


admin.site.register(atrade_backend.zanibal.models.ZanibalClientID, ZanibalClientIDAdmin)

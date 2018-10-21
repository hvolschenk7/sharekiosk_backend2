import logging
from django.conf import settings
from django.contrib import admin
from django.db import transaction
from django.http import HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import reverse, path
from django.utils import timezone
from django.utils.encoding import force_text
from redis import Redis

from ..zanibal.tasks import sync_clients_from_zanibal_backend
from config.settings.base import REDIS_LOGGER
from . import models as zanibal_models
from ..core.logging.redis import RedisHandler
from ..core.logging.utils import LogRecordUtils, EVENT_TYPE, RESULT


redis_logger = logging.getLogger(REDIS_LOGGER)


class ZanibalClientReportAdmin(admin.ModelAdmin):

    fieldsets = [(None, {"fields": ["file", "notes"]})]

    list_display = ("id", "file", "notes", "uploaded_at", "last_processed")
    list_filter = ["uploaded_at", "last_processed"]
    actions = ["upload_client_ids_from_selected_reports"]

    def get_urls(self):

        urls = super().get_urls()
        client_report_urls = [
            path(
                "upload?ids=<str:ids>",
                self.admin_site.admin_view(self.upload_results_view),
                name="upload",
            )
        ]

        return client_report_urls + urls

    def upload_results_view(self, request, ids):
        ids = ids.split(",")

        for report in zanibal_models.ZanibalClientReport.objects.filter(
            id__in=[int(id_) for id_ in ids]
        ):

            zanibal_models.ZanibalClientReport.upload_client_ids_from_report(report)
            report.last_processed = timezone.now()
            report.save()

            redis_logger.info(
                f"Processed report '{report}'",
                extra={EVENT_TYPE: "report", RESULT: "processed"},
            )

        redis_client = Redis.from_url(settings.REDIS_URL)
        redis_handler = RedisHandler(redis=redis_client)
        log_records = redis_handler.flush()

        context = dict(
            # Include common variables for rendering the admin template.
            self.admin_site.each_context(request),
            num_processed=LogRecordUtils.enumerate_by(log_records, [EVENT_TYPE]),
            results=list(LogRecordUtils.enumerate_by(log_records, [RESULT]).items()),
            event_log=log_records,
            title="Upload results",
        )
        return TemplateResponse(
            request, "zanibal/zanibal_client_id_upload_results.html", context
        )

    def upload_client_ids_from_selected_reports(self, request, queryset):

        ids = (force_text(report.id) for report in queryset)

        return HttpResponseRedirect(
            reverse("admin:upload", kwargs={"ids": ",".join(ids)})
        )

    upload_client_ids_from_selected_reports.short_description = (
        "Upload client IDs from selected reports"
    )


admin.site.register(zanibal_models.ZanibalClientReport, ZanibalClientReportAdmin)


class ZanibalClientIDAdmin(admin.ModelAdmin):

    fieldsets = [
        (
            None,
            {
                "fields": [
                    "from_report",
                    "id",
                    "zanibal_id",
                    "broker_account_id",
                    "clearing_house_id",
                    "label",
                    "last_synced_at",
                ]
            },
        )
    ]

    list_display = (
        "zanibal_id",
        "broker_account_id",
        "clearing_house_id",
        "label",
        "from_report",
        "created",
        "last_synced_at",
    )
    list_filter = ["from_report", "last_synced_at"]
    search_fields = ["zanibal_id", "broker_account_id", "clearing_house_id", "label"]
    readonly_fields = ["from_report", "id", "last_synced_at"]

    actions = ["sync_selected_clients", "sync_selected_clients_background"]

    def get_urls(self):

        urls = super().get_urls()
        client_id_urls = [
            path(
                "sync?ids=<str:ids>&background=<int:background>",
                self.admin_site.admin_view(self.sync_results_view),
                name="sync",
            )
        ]

        return client_id_urls + urls

    @transaction.non_atomic_requests
    def sync_results_view(self, request, **kwargs):
        ids = kwargs["ids"].split(",")

        if kwargs["background"] == 1:
            message_id = sync_clients_from_zanibal_backend.send(ids).message_id

            context = dict(
                self.admin_site.each_context(request),
                title="Background sync",
                num=len(ids),
                message_id=message_id,
            )
        else:
            log_records = sync_clients_from_zanibal_backend(ids)

            context = dict(
                # Include common variables for rendering the admin template.
                self.admin_site.each_context(request),
                num_processed=LogRecordUtils.enumerate_by(log_records, [EVENT_TYPE]),
                results=list(
                    LogRecordUtils.enumerate_by(log_records, [RESULT]).items()
                ),
                event_log=log_records,
                title="Sync results",
            )

        return TemplateResponse(
            request, "zanibal/zanibal_client_sync_results.html", context
        )

    def _sync_selected_clients(self, queryset, background=0):
        ids = (force_text(client_id.id) for client_id in queryset)

        return HttpResponseRedirect(
            reverse(
                "admin:sync", kwargs={"ids": ",".join(ids), "background": background}
            )
        )

    def sync_selected_clients(self, request, queryset):
        return self._sync_selected_clients(queryset)

    sync_selected_clients.short_description = (
        "Sync selected clients from Zanibal back-end"
    )

    def sync_selected_clients_background(self, request, queryset):
        return self._sync_selected_clients(queryset, background=1)

    sync_selected_clients_background.short_description = (
        "Sync selected clients from Zanibal back-end (background)"
    )


admin.site.register(zanibal_models.ZanibalClientID, ZanibalClientIDAdmin)

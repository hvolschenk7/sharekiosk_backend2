import logging
from logging import StreamHandler
from random import randint
from time import sleep

import coreapi
from django.conf import settings
from django.contrib import admin
from django.http import HttpResponseRedirect
from django.template.response import TemplateResponse
from django.urls import reverse, path
from django.utils import timezone
from redis import Redis

from config.settings.base import REDIS_LOGGER
from . import models as zanibal_models
from ..common.logging.redis import RedisHandler
from ..common.logging.utils import LogRecordUtils, EVENT_TYPE, RESULT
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
            id__in=[int(id) for id in ids]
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

        selected = request.POST.getlist(admin.ACTION_CHECKBOX_NAME)

        return HttpResponseRedirect(
            reverse("admin:upload", kwargs={"ids": ",".join(selected)})
        )

    upload_client_ids_from_selected_reports.short_description = (
        "Upload client IDs from selected reports"
    )


admin.site.register(zanibal_models.ZanibalClientReport, ZanibalClientReportAdmin)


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
                "sync?<str:ids>",
                self.admin_site.admin_view(self.sync_results_view),
                name="sync",
            )
        ]

        return client_id_urls + urls

    def sync_results_view(self, request, ids):
        ids = ids.split(",")

        auth = coreapi.auth.BasicAuthentication(
            username=settings.ZANIBAL_API_USERNAME,
            password=settings.ZANIBAL_API_PASSWORD,
        )

        api_client = coreapi.Client(
            transports=[transports.ZanibalHTTPTransport(auth=auth)]
        )

        for client_id in zanibal_models.ZanibalClientID.objects.filter(
            pk__in=[int(pk) for pk in ids]
        ):

            # Wait a random length of time between 100ms and 500ms to avoid overloading the Zanibal server
            sleep(randint(100, 500) / 1000)

            zanibal_models.ZanibalClientID.sync_client_form_zanibal_backend(
                client_id.zanibal_id, api_client
            )

            redis_logger.info(
                f"Processed Zanibal client ID '{client_id}'",
                extra={EVENT_TYPE: "id", RESULT: "processed"},
            )

        redis_client = Redis.from_url(settings.REDIS_URL)
        handler = RedisHandler(redis=redis_client)
        handler.set_target(StreamHandler())
        log_records = handler.flush()

        context = dict(
            # Include common variables for rendering the admin template.
            self.admin_site.each_context(request),
            num_processed=LogRecordUtils.enumerate_by(log_records, [EVENT_TYPE]),
            results=list(LogRecordUtils.enumerate_by(log_records, [RESULT]).items()),
            event_log=log_records,
            title="Sync results",
        )

        return TemplateResponse(
            request, "zanibal/zanibal_client_sync_results.html", context
        )

    def sync_selected_clients(self, request, queryset):

        selected = request.POST.getlist(admin.ACTION_CHECKBOX_NAME)

        return HttpResponseRedirect(
            reverse("admin:sync", kwargs={"ids": ",".join(selected)})
        )

    sync_selected_clients.short_description = (
        "Sync selected clients from Zanibal back-end"
    )


admin.site.register(zanibal_models.ZanibalClientID, ZanibalClientIDAdmin)

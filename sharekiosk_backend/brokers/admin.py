from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from . import models


@admin.register(models.Broker)
class BrokerAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("name", "registry_id", "exchange_id", "created", "modified")
    search_fields = ("name", "registry_id", "exchange_id")
    list_filter = ("created", "modified")
    history_list_per_page = 100


@admin.register(models.Domain)
class DomainAdmin(admin.ModelAdmin):
    list_display = ("domain", "tenant", "is_primary")
    search_fields = ("domain", "tenant")


@admin.register(models.RepresentativeID)
class RepresentativeIDAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("registry_id", "broker", "created", "modified")
    search_fields = ("registry_id", "broker__name")
    list_filter = ("registry_id", "broker",)
    history_list_per_page = 100 

from django.contrib import admin

from . import models


@admin.register(models.Broker)
class BrokerAdmin(admin.ModelAdmin):
    list_display = ("name", "registry_id", "exchange_id", "created", "modified")
    search_fields = ("name", "registry_id", "exchange_id")
    list_filter = ("created", "modified")


@admin.register(models.Domain)
class DomainAdmin(admin.ModelAdmin):
    list_display = ("domain", "tenant", "is_primary")
    search_fields = ("domain", "tenant")


@admin.register(models.RepresentativeID)
class RepresentativeIDAdmin(admin.ModelAdmin):
    list_display = ("registry_id", "broker", "created", "modified")
    search_fields = ("registry_id", "broker__name")
    list_filter = ("broker", "created", "modified")

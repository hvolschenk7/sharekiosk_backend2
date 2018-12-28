from django.contrib import admin
from . import models


class SecurityAdmin(admin.ModelAdmin):

    list_display = (
        "symbol",
        "name",
        "id",
        "created",
        "modified",
    )
    search_fields = ["symbol", "name", "id"]


admin.site.register(models.Security, SecurityAdmin)


class MarketDataAdmin(admin.ModelAdmin):

    list_display = (
        "security",
        "date",
        "ohlc_timestamp",
        "created",
        "modified",
    )
    search_fields = ["security", "name", "id"]
    list_filter = ["security", "ohlc_timestamp", "modified"]


admin.site.register(models.MarketData, MarketDataAdmin)

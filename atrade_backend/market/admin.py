from django.contrib import admin
from . import models


class SecurityAdmin(admin.ModelAdmin):

    list_display = ("symbol", "name", "id", "created", "modified")
    search_fields = ["symbol", "name", "id"]


admin.site.register(models.Security, SecurityAdmin)


class SecurityTradingStatusAdmin(admin.ModelAdmin):

    list_display = ("security", "status", "created", "modified")
    search_fields = ["security__symbol", "security__name", "security__id"]
    list_filter = ["status"]


admin.site.register(models.SecurityTradingStatus, SecurityTradingStatusAdmin)


class MarketDataAdmin(admin.ModelAdmin):

    list_display = (
        "security",
        "date",
        "opening_price",
        "closing_price",
        "total_volume",
        "created",
        "modified",
    )
    search_fields = ["security__symbol", "security__name", "security__id"]
    list_filter = ["security", "date", "modified"]


admin.site.register(models.MarketData, MarketDataAdmin)


class MarketDataEntryAdmin(admin.ModelAdmin):

    list_display = (
        "security",
        "entry_type",
        "price",
        "size",
        "position_no",
        "date",
        "created",
        "modified",
    )
    search_fields = ["security__symbol", "security__name", "security__id"]
    list_filter = ["security", "entry_type", "date", "modified"]


admin.site.register(models.MarketDataEntry, MarketDataEntryAdmin)

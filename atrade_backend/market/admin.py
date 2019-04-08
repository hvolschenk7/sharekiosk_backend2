from django.contrib import admin

import atrade_backend.market.models_
from atrade_backend.market import models


@admin.register(models.Security)
class SecurityAdmin(admin.ModelAdmin):

    list_display = ("symbol", "name", "id", "created", "modified")
    search_fields = ["symbol", "name", "id"]


@admin.register(models.SecurityTradingStatus)
class SecurityTradingStatusAdmin(admin.ModelAdmin):

    list_display = ("security", "status", "created", "modified")
    search_fields = ["security__symbol", "security__name", "security__id"]
    list_filter = ["status"]


@admin.register(models.MarketData)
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


@admin.register(models.MarketDataEntry)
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


@admin.register(atrade_backend.market.models_.ExecutionReport)
class ExecutionReportAdmin(admin.ModelAdmin):
    list_display = (
        "client_order_id",
        "order_id",
        "trade_report_id",
        "client",
        "status",
        "side",
        "security",
        "quantity_filled",
        "last_quantity",
        "quantity_remaining",
        "price",
        "last_price",
        "status_text",
        "transact_time",
        "created",
        "modified",
    )

    ordering = ("-transact_time", )

    search_fields = ("client_order__id", "order_id", "execution_id", "trade_report_id", "client__account_id",)
    list_filter = ("status", "side", "security", "transact_time", "created", "modified")

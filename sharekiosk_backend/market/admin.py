from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html
from simple_history.admin import SimpleHistoryAdmin

import sharekiosk_backend.market.models_import_conflicts
from sharekiosk_backend.market import models

from datetime import datetime
from simple_history.admin import SimpleHistoryAdmin

@admin.register(models.Security)
class SecurityAdmin(SimpleHistoryAdmin, admin.ModelAdmin):

    list_display = (
        "symbol",
        "security_desc",
        "industry_sector",
        "id",
        "created",
        "modified",
        "tradable",
        "restricted",
    )
    search_fields = ["symbol", "security_desc", "id", "tradable", "restricted"]
    history_list_per_page = 100


@admin.register(models.SecurityTradingStatus)
class SecurityTradingStatusAdmin(SimpleHistoryAdmin, admin.ModelAdmin):

    list_display = ("security", "status", "created", "modified")
    search_fields = ["security__symbol", "security__name", "security__id"]
    list_filter = ["status"]
    history_list_per_page = 100


@admin.register(models.MarketData)
class MarketDataAdmin(SimpleHistoryAdmin, admin.ModelAdmin):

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
    history_list_per_page = 100


@admin.register(models.MarketDataEntry)
class MarketDataEntryAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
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
    history_list_per_page = 100


@admin.register(sharekiosk_backend.market.models_import_conflicts.ExecutionReport)
class ExecutionReportAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = (
        "client_order_id",
        "exec_type",
        "order_id",
        "trade_report_id",
        "link_to_account",
        "status",
        "side",
        "security",
        "quantity_filled",
        "last_quantity",
        "quantity_remaining",
        "price",
        "last_price",
        "average_price",
        "status_text",
        "transact_time",
        "created",
        "modified",
    )

    ordering = ("-transact_time", "trade_report_id")

    search_fields = (
        "client_order__id",
        "orig_cl_ord_id",
        "order_id",
        "execution_id",
        "trade_report_id",
        "account__id",
    )
    list_filter = (
        "status",
        "exec_type",
        "side",
        "security",
        "transact_time",
        "created",
        "modified",
    )

    def link_to_account(self, obj):
        link = reverse("admin:registry_account_change", args=[obj.account_id])
        return format_html(
            f"<a href='{link}'>{obj.account_id} - {obj.account.client.get_full_name()}</a>"
        )

    link_to_account.allow_tags = True
    link_to_account.short_description = "Account"
    history_list_per_page = 100


@admin.register(sharekiosk_backend.market.models_import_conflicts.Fee)
class FeeAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("order_details", "type", "amount", "created", "modified")

    ordering = ("-created",)

    search_fields = (
        "execution_report__id",
        "execution_report__client_order__id",
        "execution_report__order_id",
        "execution_report__account__id",
    )
    list_filter = ("type", "created", "modified")
    history_list_per_page = 100

    def order_details(self, fee):
        return (
            f"{fee.execution_report.client_order.id} / {fee.execution_report.order_id}"
        )

    order_details.short_description = "For order (client ID / order ID)"


@admin.register(models.PublicHoliday)
class PublicHolidayAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("name", "date", "close_time", "market_status")
    list_filter = ("date",)
    ordering = ("-date",)
    search_fields = ["name", "date"]
    history_list_per_page = 100
    
    fieldsets = (
        (None, {
            'fields': ('name', 'date')
        }),
        ('Market Hours', {
            'fields': ('close_time',),
            'description': 'Specify market closing time for this public holiday. '
                         'Leave blank if the market is closed all day.'
        }),
    )
    
    def market_status(self, obj):
        """Display whether the market is open or closed on this holiday."""
        if obj.is_market_open:
            return f"Open until {obj.close_time.strftime('%H:%M')}"
        return "Closed"
    
    market_status.short_description = "Market Status"

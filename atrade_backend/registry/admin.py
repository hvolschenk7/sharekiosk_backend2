from django.contrib import admin

from .models import Holdings, Transaction


@admin.register(Holdings)
class HoldingsAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "account_id",
        "security_id",
        "symbol",
        "cash_balance",
        "available_cash",
        "locked_cash",
        "security_balance",
        "available_security",
        "locked_security",
        "last_update_time",
        "created",
        "modified",
    )
    list_filter = ("symbol", "last_update_time", "created", "modified")
    ordering = ("-last_update_time",)

    search_fields = ("id", "account_id")


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "trade_id",
        "account_id",
        "symbol",
        "quantity",
        "price",
        "reporting_code",
        "description",
        "date",
        "last_update_time",
        "created",
        "modified",
    )
    list_filter = (
        "symbol",
        "reporting_code",
        "last_update_time",
        "date",
        "created",
        "modified",
    )
    ordering = ("-date",)

    search_fields = ("id", "trade_id", "account_id")

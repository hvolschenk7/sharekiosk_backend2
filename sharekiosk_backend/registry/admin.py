from django.contrib import admin

from .models import Holdings, Transaction, Account, Position


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "balance",
        "available_cash",
        "locked_cash",
        "last_update_time",
        "created",
        "modified",
    )
    list_filter = ("last_update_time", "created", "modified")
    ordering = ("-last_update_time",)

    search_fields = ("id",)


@admin.register(Position)
class PositionAdmin(admin.ModelAdmin):
    list_display = (
        "account_id",
        "symbol",
        "balance",
        "available_qty",
        "locked_qty",
        "last_update_time",
        "created",
        "modified",
    )
    list_filter = ("symbol", "last_update_time", "created", "modified")
    ordering = ("-last_update_time",)

    search_fields = ("account_id",)


@admin.register(Holdings)
class HoldingsAdmin(admin.ModelAdmin):
    list_display = (
        "account_id",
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

    search_fields = ("account_id",)


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "trade_id",
        "account_id",
        "symbol",
        "quantity",
        "price",
        "description",
        "date",
        "last_update_time",
        "created",
        "modified",
    )
    list_filter = (
        "symbol",
        "reporting_code",
        "description",
        "last_update_time",
        "date",
        "created",
        "modified",
    )
    ordering = ("-date",)

    search_fields = ("trade_id", "account_id")

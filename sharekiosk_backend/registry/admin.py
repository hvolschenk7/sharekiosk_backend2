from django.contrib import admin

from .models import Holdings, Transaction, Account, Position


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = (
        "account_id",
        "balance",
        "available",
        "locked",
        "last_update_time",
        "status",
        "created",
        "modified",
    )
    list_filter = ("status", "last_update_time", "created", "modified")
    ordering = ("-last_update_time",)

    search_fields = ("account_id",)


@admin.register(Position)
class PositionAdmin(admin.ModelAdmin):
    list_display = (
        "account_id",
        "symbol",
        "balance",
        "available",
        "locked",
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
        "registry_id",
        "broker_id",
        "transaction_type",
        "transaction_subtype",
        "symbol",
        "quantity",
        "price",
        "amount",
        "date",
        "created",
        "modified",
    )
    list_filter = (
        "symbol",
        "transaction_type",
        "date",
        "created",
        "modified",
    )
    ordering = ("-date",)

    search_fields = ("trade_id", "account_id")

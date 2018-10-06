from django.contrib import admin

from .models import Holdings, Transaction


@admin.register(Holdings)
class HoldingsAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "account_id",
        "client_id",
        "broker_id",
        "last_update_time",
        "status",
        "cash_balance",
        "available_cash",
        "locked_cash",
        "security_id",
        "symbol",
        "security_balance",
        "available_security",
        "locked_security",
        "created",
        "modified",
    )
    list_filter = ("broker_id", "created", "modified", "last_update_time")


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "account_id",
        "client_id",
        "broker_id",
        "broker_rep_id",
        "last_update_time",
        "security_id",
        "symbol",
        "transaction_type",
        "reporting_code",
        "description",
        "date",
        "quantity",
        "price",
        "trade_id",
        "created",
        "modified",
    )
    list_filter = ("broker_id", "created", "modified", "last_update_time", "date")

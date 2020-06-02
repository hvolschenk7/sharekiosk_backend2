from django.contrib import admin

from .models import ArchivedHoldings, Transaction, Account, Position, ArchivedTransaction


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


@admin.register(ArchivedHoldings)
class ArchivedHoldingsAdmin(admin.ModelAdmin):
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

    # We don't want to be able to add new archived records
    def has_add_permission(self, request):
        return False

    # We don't want to be able to add archived records
    def has_delete_permission(self, request, obj=None):
        return False

    # We don't want to be able to edit archived records
    def has_change_permission(self, request, obj=None):
        return False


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


@admin.register(ArchivedTransaction)
class ArchivedTransactionAdmin(admin.ModelAdmin):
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

    # We don't want to be able to add new archived records
    def has_add_permission(self, request):
        return False

    # We don't want to be able to add archived records
    def has_delete_permission(self, request, obj=None):
        return False

    # We don't want to be able to edit archived records
    def has_change_permission(self, request, obj=None):
        return False

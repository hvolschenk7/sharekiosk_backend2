from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from .models import (
    ArchivedHoldings,
    Transaction,
    Account,
    Position,
    ArchivedTransaction,
)


@admin.register(Account)
class AccountAdmin(admin.ModelAdmin):
    list_display = (
        "id",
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

    search_fields = ("id",)


@admin.register(Position)
class PositionAdmin(admin.ModelAdmin):
    list_display = (
        "account",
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

    search_fields = ("account__id",)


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
        "link_to_account",
        "type",
        "subtype_text",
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
        "type",
        "date",
        "created",
        "modified",
    )
    ordering = ("-date",)

    search_fields = ("registry_id", "trade_id", "account__id")

    def link_to_account(self, obj):
        link = reverse("admin:registry_account_change", args=[obj.account_id])
        return format_html(
            f"<a href='{link}'>{obj.account_id} - {obj.account.client.get_full_name()}</a>"
        )

    def subtype_text(self, obj):
        try:
            return Transaction.SUBTYPE_COICES[obj.type][obj.subtype]
        except KeyError:
            # No subtype defined - ignore
            return ""

    link_to_account.allow_tags = True
    link_to_account.short_description = "Account"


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

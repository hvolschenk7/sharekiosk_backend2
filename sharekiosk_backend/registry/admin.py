from django.contrib import admin
from django.urls import reverse
from django.utils.html import format_html

from simple_history.admin import SimpleHistoryAdmin

from .forms import AccountForm
from .models import (
    Transaction,
    Account,
    Position,
)


@admin.register(Account)
class AccountAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    form = AccountForm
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
class PositionAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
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


@admin.register(Transaction)
class TransactionAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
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

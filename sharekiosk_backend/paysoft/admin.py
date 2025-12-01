from django.contrib import admin

from simple_history.admin import SimpleHistoryAdmin

from sharekiosk_backend.paysoft import models


@admin.register(models.BankAccountVerificationIntegration)
class BankAccountVerificationIntegrationAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("enabled",)
    list_filter = ("enabled",)
    search_fields = ("enabled",)
    history_list_per_page = 100

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(models.BankAccountVerificationResult)
class BankAccountVerificationResultAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    actions = None
    list_display = (
        "bank_account_verification",
        "retrieved_at",
        "raw_response"
    )
    search_fields = ("bank_account_verification__account_number",)
    list_filter = ("created", "modified")
    readonly_fields = ("bank_account_verification", "retrieved_at", "raw_response")
    history_list_per_page = 100

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

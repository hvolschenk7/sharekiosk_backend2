from django.contrib import admin

from sharekiosk_backend.encumbrances import models
from simple_history.admin import SimpleHistoryAdmin
from .forms import EncumbranceForm


# Register your models here.
@admin.register(models.Encumbrance)
class EncumbranceAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    form = EncumbranceForm
    list_display = (
        "security_id",
        "get_account_name",
        "registry_id",
        "created",
        "modified",
        "status"
    )
    search_fields = ["security_id", "account__client_id", "registry_id", "status"]
    history_list_per_page = 100


    def get_account_name(self, obj):
        return obj.account.get_display_name

    get_account_name.short_description = "Account Name"

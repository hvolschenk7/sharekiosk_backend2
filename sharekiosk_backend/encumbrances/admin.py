from django.contrib import admin

from sharekiosk_backend.encumbrances import models
from simple_history.admin import SimpleHistoryAdmin


# Register your models here.
@admin.register(models.Encumbrance)
class EncumbranceAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = (
        "security_id",
        "account",
        "registry_id",
        "created",
        "modified",
        "status"
    )
    search_fields = ["security_id", "account__client_id", "registry_id", "status"]
    history_list_per_page = 100

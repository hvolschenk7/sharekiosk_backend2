from django.contrib import admin
from simple_history.admin import SimpleHistoryAdmin

from ..prelist import models


@admin.register(models.PreList)
class PreListAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("security", "quantity", "price", "created", "modified")
    list_filter = ("created", "modified")
    history_list_per_page = 100


@admin.register(models.PreListCommitment)
class PreListCommitmentAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("account", "prelist", "quantity", "created", "modified")
    list_filter = ("created", "modified")
    history_list_per_page = 100

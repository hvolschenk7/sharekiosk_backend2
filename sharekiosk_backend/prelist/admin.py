from django.contrib import admin

from ..prelist import models


@admin.register(models.PreList)
class PreListAdmin(admin.ModelAdmin):
    list_display = ("security", "quantity", "price", "created", "modified")
    list_filter = ("created", "modified")


@admin.register(models.PreListCommitment)
class PreListCommitmentAdmin(admin.ModelAdmin):
    list_display = ("account", "prelist", "quantity", "created", "modified")
    list_filter = ("created", "modified")

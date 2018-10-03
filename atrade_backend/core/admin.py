from django.contrib import admin
from . import models


class ConnectionStatusAdmin(admin.ModelAdmin):

    search_fields = ["host", "port", "alias"]
    list_filter = ["status"]
    list_display = ["__str__", "modified"]
    readonly_fields = ["host", "port", "status", "exception", "traceback"]


admin.site.register(models.ConnectionStatus, ConnectionStatusAdmin)

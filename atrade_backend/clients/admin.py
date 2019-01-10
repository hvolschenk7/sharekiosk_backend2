from django.contrib import admin
from ..clients import models


@admin.register(models.Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = (
        "account_id",
        "client_id",
        "get_full_name",
        "user",
        "created",
        "modified",
    )
    search_fields = ("account_id", "client_id")
    list_filter = ("created", "modified")


@admin.register(models.Individual)
class ClientAdmin(admin.ModelAdmin):
    list_display = (
        "identifier",
        "get_full_name",
        "created",
        "modified",
    )
    search_fields = ("identifier",)
    list_filter = ("created", "modified")


admin.site.register(models.IdentifierType)
admin.site.register(models.ClientGroup)
admin.site.register(models.ResidentialAddress)
admin.site.register(models.PostalAddress)
admin.site.register(models.Bank)
admin.site.register(models.BankAccount)
admin.site.register(models.Contact)
admin.site.register(models.Company)
admin.site.register(models.AlternateContact)
admin.site.register(models.DocumentType)
admin.site.register(models.Document)

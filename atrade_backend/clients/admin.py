from django.contrib import admin
from ..clients import models

admin.site.register(models.Address)
admin.site.register(models.Bank)
admin.site.register(models.BankAccount)
admin.site.register(models.Client)
admin.site.register(models.Contact)
admin.site.register(models.Organization)
admin.site.register(models.Individual)
admin.site.register(models.NextOfKin)
admin.site.register(models.DocumentType)
admin.site.register(models.Document)

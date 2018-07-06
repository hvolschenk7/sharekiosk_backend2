from django.contrib import admin

from . import models

admin.site.register(models.Bank)
admin.site.register(models.BankAccount)
admin.site.register(models.Client)
admin.site.register(models.ClientContact)
admin.site.register(models.CompanyClient)
admin.site.register(models.NextOfKin)

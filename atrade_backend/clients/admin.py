from django.contrib import admin
from ..clients import models

admin.site.register(models.IdentifierType)
admin.site.register(models.ClientGroup)
admin.site.register(models.JuristicPersonType)
admin.site.register(models.ResidentialAddress)
admin.site.register(models.PostalAddress)
admin.site.register(models.Bank)
admin.site.register(models.BankAccount)
admin.site.register(models.Client)
admin.site.register(models.Contact)
admin.site.register(models.Company)
admin.site.register(models.Individual)
admin.site.register(models.EstateLate)
admin.site.register(models.NextOfKin)
admin.site.register(models.DocumentType)
admin.site.register(models.Document)

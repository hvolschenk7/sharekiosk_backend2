from django.contrib import admin
from ..clients import models


@admin.register(models.AlternateContact)
class AlternateContactAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "email", "created", "modified")
    search_fields = ("name", "phone", "email")
    list_filter = ("created", "modified")


@admin.register(models.BankAccount)
class BankAccountAdmin(admin.ModelAdmin):
    list_display = (
        "bank_name",
        "account_holder",
        "account_number",
        "created",
        "modified",
    )
    search_fields = ("account_holder", "account_number")
    list_filter = ("bank_name", "created", "modified")


@admin.register(models.Bank)
class BankAdmin(admin.ModelAdmin):
    list_display = ("name", "created", "modified")
    search_fields = ("name",)
    list_filter = ("name", "created", "modified")


@admin.register(models.CashInstruction)
class CashInstructionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "client",
        "instruction_type",
        "status",
        "amount",
        "created",
        "modified",
    )
    search_fields = ("client__account_id",)
    list_filter = ("instruction_type", "status", "created", "modified")


@admin.register(models.ClientGroup)
class ClientGroupAdmin(admin.ModelAdmin):
    list_display = ("name", "default", "created", "modified")
    search_fields = ("name",)
    list_filter = ("name", "default", "created", "modified")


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
    search_fields = ("uuid", "account_id", "client_id")
    list_filter = ("created", "modified")


@admin.register(models.Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("registration_number", "name", "created", "modified")
    search_fields = ("name", "registration_number")
    list_filter = ("created", "modified")
    raw_id_fields = ("bank_account",)


@admin.register(models.Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = (
        "get_full_name",
        "cell_phone",
        "email_address",
        "individual",
        "company",
        "trust",
        "created",
        "modified",
    )
    search_fields = ("cell_phone", "email_address")
    list_filter = ("created", "modified")


@admin.register(models.DocumentType)
class DocumentTypeAdmin(admin.ModelAdmin):
    list_display = ("__str__", "created", "modified")
    search_fields = ("type",)
    list_filter = ("juristic_person_type", "created", "modified")


@admin.register(models.Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = (
        "type",
        "file",
        "status",
        "juristic_person_individual",
        "juristic_person_company",
        "juristic_person_trust",
        "created",
        "modified",
    )
    search_fields = ("type",)
    list_filter = ("status", "created", "modified")


@admin.register(models.IdentifierType)
class IdentifierTypeAdmin(admin.ModelAdmin):
    list_display = ("type", "luhn_formula_check", "default", "created", "modified")
    search_fields = ("type",)
    list_filter = ("created", "modified")


@admin.register(models.Individual)
class IndividualAdmin(admin.ModelAdmin):
    list_display = ("identifier", "get_full_name", "created", "modified")
    search_fields = ("identifier",)
    list_filter = ("created", "modified")
    raw_id_fields = ("bank_account",)


@admin.register(models.MarketOrder)
class MarketOrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "order_id",
        "client",
        "status",
        "side",
        "security",
        "quantity",
        "quantity_filled",
        "quantity_remaining",
        "price",
        "status_text",
        "transact_time",
        "created",
        "modified",
    )

    ordering = ("-transact_time", "-created")

    search_fields = ("id", "order_id", "client__account_id")
    list_filter = ("status", "side", "security", "transact_time", "created", "modified")


@admin.register(models.PostalAddress)
class PostalAddressAdmin(admin.ModelAdmin):
    list_display = (
        "line_1",
        "province",
        # "individual",
        # "company",
        # "trust",
        "created",
        "modified",
    )
    search_fields = ("line_1",)
    list_filter = ("created", "modified")


@admin.register(models.ResidentialAddress)
class ResidentialAddressAdmin(admin.ModelAdmin):
    list_display = (
        "line_1",
        "province",
        # "individual",
        # "company",
        # "trust",
        "created",
        "modified",
    )
    search_fields = ("line_1",)
    list_filter = ("created", "modified")


@admin.register(models.Trust)
class TrustAdmin(admin.ModelAdmin):
    list_display = ("trust_number", "name", "created", "modified")
    search_fields = ("trust_number", "name")
    list_filter = ("created", "modified")
    raw_id_fields = ("bank_account",)

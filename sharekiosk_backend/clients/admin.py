from django import forms
from django.contrib import admin, messages
from django.urls import reverse
from django.utils.html import format_html

from simple_history.admin import SimpleHistoryAdmin
from simple_history.utils import update_change_reason

from ..clients import models
from ..registry.utils import get_cached_client_accounts


@admin.register(models.AlternateContact)
class AlternateContactAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("name", "phone", "email", "created", "modified")
    search_fields = ("name", "phone", "email")
    list_filter = ("created", "modified")
    history_list_per_page = 100


@admin.register(models.BankAccount)
class BankAccountAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = (
        "bank_name",
        "account_holder",
        "account_number",
        "re_verify",
        "created",
        "modified",
    )
    search_fields = ("account_holder", "account_number")
    list_filter = ("bank_name", "created", "modified")
    history_list_per_page = 100


@admin.register(models.BankAccountVerification)
class BankAccountVerificationAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = (
        "reference",
        "bank_account",
        "bank_name",
        "account_number",
        "status",
        "verified_at",
        "created",
        "modified",
    )
    search_fields = ("account_number",)
    list_filter = ("bank_name", "status", "created", "modified")
    history_list_per_page = 100


@admin.register(models.BankAccountVerificationResult)
class BankAccountVerificationResultAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    actions = None
    list_display = (
        "bank_account_verification",
        "retrieved_at",
        "raw_response"
    )
    search_fields = ("bank_account_verification__account_number",)
    list_filter = ("created", "modified")
    readonly_fields = ("bank_account_verification", "retrieved_at", "raw_response")
    history_list_per_page = 100

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(models.Bank)
class BankAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("name", "created", "modified")
    search_fields = ("name",)
    list_filter = ("name", "created", "modified")
    history_list_per_page = 100


@admin.register(models.CashInstruction)
class CashInstructionAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = (
        "registry_id",
        "link_to_account",
        "type",
        "status",
        "amount",
        "created",
        "modified",
    )
    search_fields = (
        "account__id",
        "account__client__id",
        "reference",
    )
    list_filter = ("type", "status", "created", "modified")
    history_list_per_page = 100

    def link_to_account(self, obj):
        link = reverse("admin:registry_account_change", args=[obj.account_id])
        return format_html(
            f"<a href='{link}'>{obj.account_id} - {obj.account.client.get_full_name()}</a>"
        )

    link_to_account.allow_tags = True
    link_to_account.short_description = "Account"


@admin.register(models.CashWithdrawalInstructionInfo)
class CashWithdrawalInstructionInfoAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = (
        "link_to_account",
        "requested_amount",
        "total_withdrawal_charges",
        "net_amount",
    )
    search_fields = (
        "requested_amount",
        "cash_withdrawal_instruction__account__id",
    )
    list_filter = ("cash_withdrawal_instruction__type", "cash_withdrawal_instruction__status",)
    history_list_per_page = 100

    def link_to_account(self, obj):
        link = reverse("admin:registry_account_change", args=[obj.cash_withdrawal_instruction.account_id])
        return format_html(
            f"<a href='{link}'>{obj.cash_withdrawal_instruction.account_id} - "
            f"{obj.cash_withdrawal_instruction.account.client.get_full_name()}</a>"
        )

    link_to_account.allow_tags = True
    link_to_account.short_description = "Account"


@admin.register(models.ClientGroup)
class ClientGroupAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("name", "default", "created", "modified")
    search_fields = ("name",)
    list_filter = ("name", "default", "created", "modified")
    history_list_display = ("name",)
    history_list_per_page = 100


@admin.register(models.Client)
class ClientAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = (
        "client_id",
        "link_to_account",
        "get_full_name",
        "user",
        "created",
        "modified",
    )
    search_fields = ("uuid", "client_id", "accounts__id")
    list_filter = ("created", "modified")
    history_list_per_page = 100

    def link_to_account(self, obj):
        try:
            account_id = get_cached_client_accounts()[obj.id][0]
        except IndexError:
            return ""

        link = reverse("admin:registry_account_change", args=[account_id])
        return format_html(f"<a href='{link}'>{account_id}</a>")

    link_to_account.allow_tags = True
    link_to_account.short_description = "Account"


    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        extra_context = extra_context or {}

        if object_id:
            client_instance = self.get_object(request, object_id)

            if client_instance:
                extra_context["client_name"] = client_instance.get_display_name

        return super().changeform_view(request, object_id, form_url, extra_context)


    def message_user(self, *args, **kwargs):
        pass


    def save_model(self, request, obj):
        messages.add_message(request, messages.SUCCESS, f'The client "{obj.get_display_name}" was changed successfully.')


@admin.register(models.Company)
class CompanyAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("registration_number", "name", "created", "modified")
    search_fields = ("name", "registration_number")
    list_filter = ("created", "modified")
    raw_id_fields = ("bank_account",)
    history_list_per_page = 100


@admin.register(models.Contact)
class ContactAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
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
    history_list_per_page = 100


@admin.register(models.DocumentType)
class DocumentTypeAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("__str__", "created", "modified")
    search_fields = ("type",)
    list_filter = ("juristic_person_type", "created", "modified")
    history_list_per_page = 100


@admin.register(models.Document)
class DocumentAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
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
    history_list_per_page = 100


@admin.register(models.IdentifierType)
class IdentifierTypeAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("type", "luhn_formula_check", "default", "created", "modified")
    search_fields = ("type",)
    list_filter = ("created", "modified")
    history_list_per_page = 100


@admin.register(models.Individual)
class IndividualAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("identifier", "get_full_name", "created", "modified")
    search_fields = ("identifier",)
    list_filter = ("created", "modified")
    raw_id_fields = ("bank_account",)
    history_list_per_page = 100


@admin.register(models.MarketOrder)
class MarketOrderAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = (
        "id",
        "order_id",
        "link_to_account",
        "status",
        "side",
        "security",
        "quantity",
        "quantity_filled",
        "quantity_remaining",
        "price",
        "last_price",
        "average_price",
        "status_text",
        "transact_time",
        "created",
        "modified",
    )

    ordering = ("-transact_time", "-created")

    search_fields = ("id", "order_id", "account__id", "account__client__id")
    list_filter = ("status", "side", "security", "transact_time", "created", "modified")
    history_list_per_page = 100

    def link_to_account(self, obj):
        link = reverse("admin:registry_account_change", args=[obj.account_id])
        return format_html(
            f"<a href='{link}'>{obj.account_id} - {obj.account.client.get_full_name()}</a>"
        )

    link_to_account.allow_tags = True
    link_to_account.short_description = "Account"


@admin.register(models.PostalAddress)
class PostalAddressAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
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
    history_list_per_page = 100


@admin.register(models.ResidentialAddress)
class ResidentialAddressAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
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
    history_list_per_page = 100


@admin.register(models.Trust)
class TrustAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("trust_number", "name", "created", "modified")
    search_fields = ("trust_number", "name")
    list_filter = ("created", "modified")
    raw_id_fields = ("bank_account",)
    history_list_per_page = 100


@admin.register(models.ClientAccessGroup)
class ClientAccessGroupAdmin(SimpleHistoryAdmin, admin.ModelAdmin):
    list_display = ("access_group",)
    search_fields = ("access_group",)
    history_list_per_page = 100
    object_history_list_template = 'admin/clients/clientaccessgroup/object_history_list.html'



    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == "clients":
            kwargs["queryset"] = models.Client.objects.all()
            kwargs["widget"] = forms.SelectMultiple()
            field = forms.ModelMultipleChoiceField(
                queryset=kwargs["queryset"],
                label="Clients",
            )
            field.label_from_instance = lambda obj: obj.get_display_name
            return field
        return super().formfield_for_manytomany(db_field, request, **kwargs)


    def save_related(self, request, form, formsets, change):
        if change:
            old_clients = set(
                form.instance.__class__.objects.get(pk=form.instance.pk).clients.all()
            )
        else:
            old_clients = set()

        super().save_related(request, form, formsets, change)

        new_clients = set(form.instance.clients.all())

        added = new_clients - old_clients
        removed = old_clients - new_clients

        if added:
            reason = f"Client(s) added via admin: {', '.join(str(c.get_display_name) for c in added)}"
            update_change_reason(form.instance, reason)
            form.instance.save()

        if removed:
            reason = f"Client(s) removed via admin: {', '.join(str(c.get_display_name) for c in removed)}"
            update_change_reason(form.instance, reason)
            form.instance.save()

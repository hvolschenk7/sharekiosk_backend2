import datetime
import urllib.parse
from decimal import Decimal

from crispy_forms.utils import render_crispy_form
from dal import autocomplete
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.core import validators
from django.core.exceptions import (
    ValidationError,
    SuspiciousOperation,
    PermissionDenied,
)
from django.db import connection, transaction
from django.db.models import Q, Min
from django.forms import modelformset_factory, modelform_factory
from django.http import HttpResponseRedirect, Http404
from django.shortcuts import render, get_object_or_404
from django.template.context_processors import csrf
from django.urls import reverse
from django.utils.text import slugify
from django.utils import timezone
from django.views import View
from django.views.generic import (
    UpdateView,
    CreateView,
    DetailView,
    RedirectView,
    TemplateView,
)
from django.contrib.humanize.templatetags.humanize import naturalday
from django_tables2 import columns, tables, SingleTableView, A, MultiTableMixin
from extra_views import SearchableListMixin
from django.utils.translation import ugettext_lazy as _

from sharekiosk_backend.clients.filters import (
    CashInstructionFilter,
    CashInstructionFilterHelper,
    MarketOrderFilter,
    MarketOrderFilterHelper,
)
from sharekiosk_backend.clients.html_views import CashInstructionTable, MarketOrderTable
from sharekiosk_backend.core import utils
from sharekiosk_backend.registry import tasks as registry_tasks
from sharekiosk_backend.registry.html_views import PositionTable
from sharekiosk_backend.registry.models import Account
from sharekiosk_backend.registry.api.serializers.core import AccountSerializerV2
from ..core.utils import EPOCH
from ..core.views import NestedFormView, JsonResultResponse, BackNavigationMixin
from .models import (
    Client,
    Document,
    Individual,
    Company,
    JuristicPersonMixin,
    Trust,
    CashInstruction,
    CashWithdrawalInstructionInfo,
    MarketOrder,
    DocumentType,
    ClientAccessGroup,
)
from .forms import (
    IndividualClientForm,
    CompanyClientForm,
    DocumentForm,
    DocumentFormHelper,
    TrustClientForm,
    CashInstructionForm,
    CashInstructionFormHelper,
    CashWithdrawalInstructionInfoForm,
    MarketOrderForm,
    MarketOrderFormHelper,
)

from ..filter import get_filtered_data, filtered_clients


def _remove_alternate_contact_form_if_empty(forms):
    """ Remove alternate contact form from post request if it is empty. """

    alternate_contact_data = (
        value
        for key, value in forms["alternate_contact"].data.items()
        if key.startswith("alternate_contact")
    )

    if all(field in validators.EMPTY_VALUES for field in alternate_contact_data):
        forms.pop("alternate_contact")

    return forms


def _delete_alternate_contact_instance_if_empty(forms):
    """ Delete alternate contact instance if an empty form was posted. """

    if "alternate_contact" not in forms:
        instance = forms["client"].instance.juristic_person.contact.alternate_contact

        if instance is not None:
            instance.delete()


def _get_client_type_options():
    configured_client_types = JuristicPersonMixin.get_configured_person_types()

    client_type_options = {}

    for client_type in configured_client_types:
        client_type = (
            client_type.replace("juristic_person_", "").replace("_", " ").capitalize()
        )
        client_type_options[slugify(client_type)] = client_type

    return client_type_options


class CashInstructionListView(
    LoginRequiredMixin, PermissionRequiredMixin, TemplateView
):
    """
    Renders the list of cash instructions for the client specified by the UUID parameter.
    """

    permission_required = "clients.view_cashinstruction"
    template_name = "clients/cash_instruction_list.html"

    filterset_class = CashInstructionFilter

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context["filter"] = self.filterset_class()
        context["helper"] = CashInstructionFilterHelper()
        context["redirect_url_name"] = "clients:cash_instruction_list"
        context["html_table_view_url"] = reverse("clients:cash_instructions_html_table")

        return context


cash_instruction_list_view = CashInstructionListView.as_view()


class CashInstructionClientTable(CashInstructionTable):
    class Meta:
        fields = (
            "status",
            "amount",
            "status_message",
            "reference",
            "created_by",
            "modified",
            "approve",
            "cancel",
        )

        status_css_mappings = CashInstructionTable.Meta.status_css_mappings
        template_name = "django_tables2/bootstrap4-responsive.html"

    name = None


class CashInstructionClientListView(
    LoginRequiredMixin, PermissionRequiredMixin, SingleTableView
):
    """
    Renders the list of cash instructions for the client specified by the UUID parameter.
    """

    permission_required = "clients.view_cashinstruction"
    template_name = "clients/cash_instruction_client_list.html"

    ordering = "-modified"

    model = CashInstruction
    table_class = CashInstructionClientTable

    def get_queryset(self):
        self.client = get_object_or_404(Client, uuid=self.kwargs["uuid"])
        self.queryset = CashInstruction.objects.filter(
            account_id=self.client.account_id
        )

        return super().get_queryset()

    def get_context_data(self, *, object_list=None, **kwargs):

        last_change = None

        if self.client.account:
            last_change = max(
                self.client.account.transactions.all().aggregate(Min("modified"))[
                    "modified__min"
                ]
                or EPOCH,
                self.client.account.modified or EPOCH,
            )

            if last_change == EPOCH:
                last_change = None

        context = {
            "object": self.client,
            "last_change": last_change,
        }
        return super().get_context_data(**context)


cash_instruction_client_list_view = CashInstructionClientListView.as_view()


class CashInstructionCreateView(
    LoginRequiredMixin, PermissionRequiredMixin, SuccessMessageMixin, CreateView
):
    permission_required = "clients.add_cashinstruction"
    template_name = "clients/cash_instruction_form.html"

    model = CashInstruction
    form_class = CashInstructionForm


    def get_success_url(self):
        return reverse(
            "clients:cash_instruction_client_list", kwargs={"uuid": self.kwargs["uuid"]}
        )

    @property
    def success_message(self):
        return f"{self.model._meta.verbose_name.capitalize()} created!"

    @property
    def error_message(self):
        return (
            f"Error creating new {self.model._meta.verbose_name.capitalize()} "
            f"- please review validation errors for details."
        )

    def get_form_kwargs(self):
        """
        :return: The form context, with the client ID injected into the context for the form that will be submitted.
        """
        kwargs = super().get_form_kwargs()

        if self.request.method.lower() in ("post", "put"):
            client = get_object_or_404(Client, uuid=self.kwargs["uuid"])
            if not client.is_registry_approved:
                # UI only allows loading cash instructions for broker-linked clients - something suspicious here...
                raise SuspiciousOperation(
                    f"Cannot load cash instruction: client '{client}' has not been broker linked yet."
                )

            kwargs["data"] = kwargs["data"].copy()  # Get mutable copy of data
            kwargs["data"].update({"account": client.account_id})
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        client = get_object_or_404(Client, uuid=self.kwargs["uuid"])
        helper = CashInstructionFormHelper()

        last_change = max(
            client.account.transactions.all().aggregate(Min("modified"))[
                "modified__min"
            ]
            or EPOCH,
            client.account.modified or EPOCH,
        )

        if last_change == EPOCH:
            last_change = None

        context["object"] = client
        context["helper"] = helper
        context["last_change"] = last_change

        return context

    def form_invalid(self, form):
        messages.error(self.request, self.error_message)

        return super().form_invalid(form)


cash_instruction_create_view = CashInstructionCreateView.as_view()


class CashInstructionUpdateView(
    LoginRequiredMixin, PermissionRequiredMixin, SuccessMessageMixin, RedirectView
):
    """
    User's should only be able to either 'approve', or 'cancel' a cash instruction - all other fields are
    read-only.

    As such, we don't need a conventional Django 'update' screen and instead rely on using a post request for
    updating the CashInstruction's status and then redirecting back to the list view.
    """

    permission_required = "clients.change_cashinstruction"
    http_method_names = ["post"]  # Only accept 'POST' requests

    def _validate_status_transition(self, status):
        if status not in [
            CashInstruction.STATUS_CHOICES.pending,
            CashInstruction.STATUS_CHOICES.cancelled,
        ]:
            # UI only allows status changes to 'pending' or 'cancelled' - something suspicious here...
            raise SuspiciousOperation(
                f"Invalid status transition to '{CashInstruction.STATUS_CHOICES[status]}' attempted for "
                f"{self.instruction}."
            )

    def get_redirect_url(self, *args, **kwargs):
        return self.request.META["HTTP_REFERER"]

    def post(self, request, *args, **kwargs):
        self.instruction = get_object_or_404(CashInstruction, id=kwargs["id"])

        # Set the status as well as the user that made the change.
        status = kwargs["status"]
        self._validate_status_transition(status)

        try:
            if status == CashInstruction.STATUS_CHOICES.pending:
                # Instruction approved, submit to registry for processing
                message = self.submit_cash_instruction()
                messages.info(self.request, message)
            else:
                # Cancelled, update status and status message.
                self.instruction.status = status
                status_text = self.instruction.get_status_display()

                self.instruction.status_message = f"{status_text} by {request.user}"
                self.instruction.save()

                messages.success(
                    self.request, f"Cash instruction {status_text.lower()}!"
                )

        except ValidationError as e:
            messages.error(self.request, " ".join(e.messages))

        return super().post(request, *args, **kwargs)

    def submit_cash_instruction(self):
        """
        Submit a new cash instruction to the registry.

        NOTE: We specifically add this method to the view (as opposed to CashInstruction.save()) as we only want
        instructions to be submitted to the registry via the backend view and not whenever the CashInstruction is
        saved. This will avoid duplicate instructions from being submitted as the view also enforces the status
        transition from 'New' to 'Pending'.
        """
        delay = utils.delay_to_market_hours()
        localtime = timezone.localtime()
        if delay == 0:
            message = f"Submitted for immediate processing at {localtime:%H:%M:%S} on {localtime:%Y-%m-%d}."
        else:
            market_open_time = localtime + datetime.timedelta(milliseconds=delay)
            message = (
                f"Submitted for processing at {localtime:%H:%M:%S} on {localtime:%Y-%m-%d} for when "
                f"the market opens {naturalday(market_open_time)}."
            )

        self.instruction.status = CashInstruction.STATUS_CHOICES.pending
        self.instruction.status_message = message
        self.instruction.save()

        broker = connection.tenant

        transaction.on_commit(
            lambda: registry_tasks.submit_cash_instruction.send_with_options(
                args=(
                    self.instruction.id,
                    broker.registry_id,
                ),
                delay=delay,
            )
        )

        return message


cash_instruction_update_view = CashInstructionUpdateView.as_view()


class CashWithdrawalInstructionInfoTable(tables.Table):
    """Cash Withdrawal Instruction Table"""
    name = columns.Column(
        verbose_name="Name",
        accessor="get_full_name",
        order_by=(
            "juristic_person_individual__contact__first_name",
            "juristic_person_individual__contact__last_name",
            "juristic_person_company__contact__first_name",
            "juristic_person_company__contact__last_name",
            "juristic_person_trust__contact__first_name",
            "juristic_person_trust__contact__last_name",
        ),
        linkify=("clients:detail", [A("cash_withdrawal_instruction__account__client__uuid")]),
    )

    class Meta:
        model = CashWithdrawalInstructionInfo
        fields = (
            "name",
            "cash_withdrawal_instruction__account__id",
            "requested_amount",
            "withdrawal_fee_amount",
            "vat_amount",
            "total_withdrawal_charges",
            "net_amount",
            "cash_withdrawal_instruction__status",
        )
        sequence = fields

    cash_withdrawal_instruction__account__id = columns.Column(
        verbose_name="Account",
        linkify=(
            "clients:account_id_redirect",
            {"account_id": A('cash_withdrawal_instruction__account__id'), "view_name": "market_order_client_list"},
        ),
    )
    requested_amount = columns.Column(
        verbose_name="Requested Amount"
    )
    withdrawal_fee_amount = columns.Column(
        verbose_name="Withdrawal Fee"
    )
    vat_amount = columns.Column(
        verbose_name="VAT Amount"
    )
    total_withdrawal_charges = columns.Column(
        verbose_name="Withdrawal Charges"
    )
    net_amount = columns.Column(
        verbose_name="Net Amount"
    )


class CashWithdrawalInstructionInfoListView(
    LoginRequiredMixin, PermissionRequiredMixin, SearchableListMixin, SingleTableView
):
    permission_required = "clients.view_cashwithdrawalinstructioninfo"
    template_name = "clients/cash_withdrawal_instruction_info_list.html"
    ordering = "-modified"

    model = CashWithdrawalInstructionInfo
    table_class = CashWithdrawalInstructionInfoTable

    search_fields = ["cash_withdrawal_instruction__account__id, cash_withdrawal_instruction__status"]

    def get_queryset(self):
        qs = CashWithdrawalInstructionInfo.objects.all().order_by("-modified")
        query = self.get_search_query()
        if query:
            queries = [
                Q(cash_withdrawal_instruction__account__id__icontains=query) |
                Q(cash_withdrawal_instruction__account__client__user__first_name__icontains=query) |
                Q(cash_withdrawal_instruction__account__client__user__last_name__icontains=query) |
                Q(cash_withdrawal_instruction__account__client__juristic_person_individual__contact__first_name__icontains=query) |
                Q(cash_withdrawal_instruction__account__client__juristic_person_individual__contact__last_name__icontains=query) |
                Q(cash_withdrawal_instruction__account__client__juristic_person_trust__contact__first_name__icontains=query) |
                Q(cash_withdrawal_instruction__account__client__juristic_person_trust__contact__last_name__icontains=query) |
                Q(cash_withdrawal_instruction__account__client__juristic_person_company__contact__first_name__icontains=query) |
                Q(cash_withdrawal_instruction__account__client__juristic_person_company__contact__last_name__icontains=query)
            ]
            query_ = queries.pop()

            for item in queries:
                query_ |= item

            qs = qs.filter(
                query_
            )
        if self.request.user.accessgroup_set.exists():  # Filter clients as per the access group
            filtered = filtered_clients(self.request.user)
            qs = qs.filter(cash_withdrawal_instruction__account__client__in=filtered)
        return qs


cash_withdrawal_instruction_list_view = CashWithdrawalInstructionInfoListView.as_view()


class ClientTable(tables.Table):
    class Meta:
        model = Client
        fields = (
            "name",
            "client_id",
            "account__id",
            "identifier",
            "phone",
            "email",
            "user",
            "modified",
        )
        sequence = fields
        attrs = {"class": "table text-nowrap"}

    name = columns.Column(
        verbose_name="Name",
        accessor="get_full_name",
        order_by=(
            "juristic_person_individual__contact__first_name",
            "juristic_person_individual__contact__last_name",
            "juristic_person_company__contact__first_name",
            "juristic_person_company__contact__last_name",
            "juristic_person_trust__contact__first_name",
            "juristic_person_trust__contact__last_name",
        ),
        linkify=("clients:detail", [A("uuid")]),
    )

    client_id = columns.Column(verbose_name="Client", order_by=("client_id",))
    account__id = columns.Column(
        verbose_name="Account",
        order_by=("accounts",),
        linkify=("clients:cash_instruction_client_list", [A("uuid")]),
    )

    identifier = columns.Column(
        verbose_name="ID",
        accessor="juristic_person__identifier",
        order_by=(
            "juristic_person_individual__identifier",
            "juristic_person_company__registration_number",
            "juristic_person_trust__trust_number",
        ),
    )

    phone = columns.Column(
        verbose_name="Cell",
        accessor="juristic_person__contact__cell_phone",
        order_by=(
            "juristic_person_individual__contact__cell_phone",
            "juristic_person_company__contact__cell_phone",
            "juristic_person_trust__contact__cell_phone",
        ),
    )

    email = columns.EmailColumn(
        verbose_name="Email",
        accessor="juristic_person__contact__email_address",
        order_by=(
            "juristic_person_individual__contact__email_address",
            "juristic_person_company__contact__email_address",
            "juristic_person_trust__contact__email_address",
        ),
    )

    user = columns.RelatedLinkColumn()

    modified = columns.DateColumn(format="D, N j, Y, G:i")


class ClientListView(
    LoginRequiredMixin, PermissionRequiredMixin, SearchableListMixin, SingleTableView
):
    permission_required = "clients.view_client"
    ordering = "-modified"

    search_fields = [
        "user__username",
        "juristic_person_individual__identifier",
        "juristic_person_company__name",
        "juristic_person_company__registration_number",
        "juristic_person_trust__trust_number",
        "juristic_person_trust__name",
        "client_id",
    ]

    for person in JuristicPersonMixin.get_configured_person_types():
        search_fields.append(f"{person}__contact__first_name")
        search_fields.append(f"{person}__contact__last_name")
        search_fields.append(f"{person}__contact__cell_phone")
        search_fields.append(f"{person}__contact__email_address")

    model = Client
    table_class = ClientTable

    def get_context_data(self, **kwargs):
        kwargs["client_types"] = _get_client_type_options()
        return super().get_context_data(**kwargs)

    def get_queryset(self):
        qs = super().get_queryset()
        query = self.get_search_query()

        if query:
            # Also perform search on related Account IDs
            client_ids = Account.objects.values_list("client_id", flat=True).filter(
                id__icontains=query
            )

            if client_ids:
                qs = qs | Client.objects.filter(id__in=client_ids).distinct()
        if self.request.user.accessgroup_set.exists():
            filtered = filtered_clients(self.request.user)
            qs = qs.intersection(filtered)
        return qs


client_list_view = ClientListView.as_view()


class ClientAccountIDRedirectView(RedirectView):
    """
    Given an account ID, redirect to the detail page of the corresponding Client.
    """

    def get_redirect_url(self, account_id, view_name, *args, **kwargs):
        client = get_object_or_404(Account, id=account_id).client

        return reverse(f"clients:{view_name}", kwargs={"uuid": client.uuid})


client_account_id_redirect_view = ClientAccountIDRedirectView.as_view()


class ClientAutoCompleteView(
    LoginRequiredMixin, PermissionRequiredMixin, autocomplete.Select2QuerySetView
):
    """
    An instantiation of django-autocomplete-light view that performs queries based on a Client's account_id or name.
    """

    permission_required = "clients.view_client"

    def get_result_value(self, result: Client):
        """Returns the Client uuid as the result."""
        return str(result.uuid)

    def get_results(self, context):
        """Return data for the 'results' key of the response."""
        return [
            {
                "id": self.get_result_value(result),
                "account_id": result.account_id,  # Inject the account_id if available
                "text": self.get_result_label(result),
                "selected_text": self.get_selected_result_label(result),
            }
            for result in context["object_list"]
        ]

    def get_queryset(self):
        qs = Client.objects.none()
        if self.q:
            # Try searching by account_id first as the query is a lot less expensive.
            client_ids = Account.objects.values_list("client_id", flat=True).filter(
                id__istartswith=self.q
            )
            qs = Client.objects.filter(id__in=client_ids)

            if len(qs) > 0:
                return qs

            queries = [
                Q(juristic_person_individual__contact__first_name__istartswith=self.q),
                Q(juristic_person_individual__contact__last_name__istartswith=self.q),
                Q(juristic_person_company__name__istartswith=self.q),
                Q(juristic_person_trust__name__istartswith=self.q),
            ]
            # Take one Q object from the list
            query = queries.pop()

            # 'or' the Q object with the ones remaining in the list
            for item in queries:
                query |= item

            qs = Client.objects.filter(query)

        return qs


client_autocomplete_view = ClientAutoCompleteView.as_view()


class ClientView(LoginRequiredMixin, PermissionRequiredMixin, NestedFormView):
    permission_required = "clients.view_client"

    form_mappings = {
        slugify(Individual._meta.verbose_name.title()): IndividualClientForm,
        slugify(Company._meta.verbose_name.title()): CompanyClientForm,
        slugify(Trust._meta.verbose_name.title()): TrustClientForm,
    }

    class Meta:
        abstract = True

    @property
    def client_type(self):
        client_type = self.kwargs.get("type", None)
        if client_type is None and self.object is not None:
            client_type = slugify(self.object.type)

        return client_type

    @property
    def form_class(self):
        return self.form_mappings[self.client_type]

    def get_context_data(self, **kwargs):
        kwargs["client_type_display"] = _get_client_type_options()[self.client_type]
        kwargs["client_type"] = self.client_type
        context = super().get_context_data(**kwargs)

        if self.object is not None:
            # Add FICA doc status so that badges can be rendered in the nav menu
            context.update(**DocumentView.get_doc_status_context(self.object))

        return context

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()

        data = kwargs.get("data", {})

        # Copy residential address to postal address, if required.
        if (
            self.request.method.lower() in ("post", "put")
            and data.get("postal-checkbox", "") == "on"
        ):
            new_data = data.copy()

            for key, value in data.items():
                if key.startswith("residential_address"):
                    new_data[key.replace("residential", "postal")] = value

            kwargs["data"] = new_data

        return kwargs

    def post(self, request, *args, **kwargs):

        forms = self.get_forms()
        forms = _remove_alternate_contact_form_if_empty(forms)

        # Run through all of the form validations so that the
        # error dictionaries are populated
        forms_valid = all(form.is_valid() for form in forms.values())
        if not forms_valid:
            return self.forms_invalid(forms)

        response = self.forms_valid(forms)

        _delete_alternate_contact_instance_if_empty(forms)
        data = request.body.decode('utf-8')
        client_data = urllib.parse.parse_qs(data)
        if "client-access_group" in client_data:
            added_access_group_ids = list(map(int, client_data["client-access_group"]))
            for access_group in added_access_group_ids:
                client_access_group = ClientAccessGroup.objects.get(id=access_group)
                client_access_group.clients.add(self.object)
        return response


class ClientCreateView(ClientView, CreateView):
    permission_required = "clients.add_client"
    model = Client

    @property
    def success_message(self):
        return f"{self.model._meta.verbose_name.capitalize()} created!"

    @property
    def error_message(self):
        return (
            f"Error creating new {self.model._meta.verbose_name.capitalize()} "
            f"- please review validation errors for details."
        )

    def post(self, request, *args, **kwargs):
        self.object = None

        return super().post(request, *args, **kwargs)


client_create_view = ClientCreateView.as_view()


class ClientUpdateView(ClientView, UpdateView):
    permission_required = "clients.change_client"
    model = Client

    slug_field = "uuid"
    slug_url_kwarg = "uuid"

    @property
    def success_message(self):
        if self.object.registry_sync_active:
            return (
                f"{super().success_message} It may take a few minutes for data obtained from the registry "
                f"to reflect."
            )

    def get(self, request, *args, **kwargs):
        self.object = self.get_object()

        kwargs["has_identical_addresses"] = (
            self.object.juristic_person.residential_address
            == self.object.juristic_person.postal_address
        )

        context = self.get_context_data(**kwargs)

        return self.render_to_response(context)

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        # Updating the access group for a client.
        data = request.body.decode('utf-8')
        client_data = urllib.parse.parse_qs(data)
        if 'client-clear_access_groups' in client_data and client_data["client-clear_access_groups"][0] == 'on':
            self.object.clientaccessgroup_set.clear()
        else:
            if 'client-access_group' in client_data:
                added_access_group_ids = list(map(int, client_data["client-access_group"]))
                current_access_groups_ids = list(self.object.clientaccessgroup_set.all().values_list('id', flat=True))
                access_group_ids = list(set(added_access_group_ids) - set(current_access_groups_ids))
                access_groups_remove = list(set(current_access_groups_ids) - set(added_access_group_ids))

                # Remove access groups
                if len(access_groups_remove) > 0:
                    self.object.clientaccessgroup_set.remove(*access_groups_remove)

                if access_group_ids:
                    for access_group in access_group_ids:
                        client_access_group = ClientAccessGroup.objects.get(id=access_group)
                        if self.object.clientaccessgroup_set.exists():
                            self.object.clientaccessgroup_set.add(access_group)
                        else:
                            client_access_group.clients.add(self.object)

        # Update the sumsub verified date if status is changed to verified.
        if (self.object.sumsub_status != Client.SUMSUB_STATUS_CHOICES.verified
            and client_data["client-sumsub_status"][0] == Client.SUMSUB_STATUS_CHOICES.verified):
            self.object.sumsub_verified_date = datetime.datetime.now()
            self.object.save()

        return super().post(request, *args, **kwargs)


client_update_view = ClientUpdateView.as_view()


class ClientDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    permission_required = "clients.view_client"

    model = Client

    slug_field = "uuid"
    slug_url_kwarg = "uuid"

    def get(self, request, *args, **kwargs):
        self.object = self.get_object()

        kwargs["has_identical_addresses"] = (
            self.object.juristic_person.residential_address
            == self.object.juristic_person.postal_address
        )

        context = self.get_context_data(**kwargs)
        context.update(**DocumentView.get_doc_status_context(self.object))
        access_groups = self.object.clientaccessgroup_set.all()
        if access_groups:
            context["access_groups"] = access_groups

        return self.render_to_response(context)


client_detail_view = ClientDetailView.as_view()


class DocumentView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = "clients.view_document"
    slug_field = "uuid"
    slug_url_kwarg = "uuid"

    class Meta:
        abstract = True

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.read_only = True

    def _get_document_formset(self, client, request=None):

        extra = 0 if self.read_only else 1

        document_formset = modelformset_factory(
            Document,
            form=DocumentForm.type_limited_document_form_factory(
                client.juristic_person
            ),
            extra=extra,
            can_delete=not self.read_only,
        )

        if request is None:
            # Build formset containing all documents for this client
            return document_formset(
                queryset=client.juristic_person.documents.all().order_by("created")
            )
        else:
            # Build document formset from request
            return document_formset(request.POST, request.FILES)

    @classmethod
    def get_doc_status_context(cls, client):
        has_docs = client.juristic_person.documents.count() > 0
        outstanding_docs = client.juristic_person.get_outstanding_document_types()
        unverified_docs = []

        if has_docs:
            unverified_docs = client.juristic_person.get_documents_by_status(
                [Document.STATUS_CHOICES.N, Document.STATUS_CHOICES.P]
            )

        context = {
            "has_docs": has_docs,
            "outstanding_docs": outstanding_docs,
            "outstanding_counter": len(outstanding_docs),
            "unverified_docs": unverified_docs,
            "unverified_counter": len(unverified_docs),
        }
        return context

    def get(self, request, uuid, **kwargs):

        client = get_object_or_404(Client, uuid=uuid)
        formset = self._get_document_formset(client)
        helper = DocumentFormHelper(read_only=self.read_only)

        return render(
            self.request,
            "clients/document_form.html",
            {
                "object": client,
                "formset": formset,
                "helper": helper,
                "form_id": "document-list",
                **self.get_doc_status_context(client),
            },
        )


class DocumentDetailView(DocumentView):
    # Exactly the same as parent class
    pass


document_detail_view = DocumentDetailView.as_view()


class DocumentUpdateView(DocumentView):
    permission_required = "clients.change_document"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.read_only = False

    def post(self, request, *args, **kwargs):
        client = get_object_or_404(Client, uuid=kwargs["uuid"])

        if len(request.FILES) > 0:
            # Uploading files
            return self._upload_files(request, client)
        else:
            return self._save_changes(request, client)

    def _save_changes(self, request, client):

        # Saving changes to existing documents
        formset = self._get_document_formset(client, request)
        formset_errors = {}

        if formset.is_valid():
            saved = len(formset.forms) - formset.extra
            deleted = len(formset.deleted_forms)
            deleted_message = ""

            if deleted > 0:
                saved -= deleted if saved > 0 else 0
                deleted_message = _(f" Deleted {deleted} document(s).")
            # Checking if form is an individual and its identity type
            # Creating a new account in registry if Identity document is verified

            for form in formset:
                if form.errors:
                    formset_errors.update(form.errors.get_json_data())

            identity_id = DocumentType.objects.get(type='Identity document')
            for form in formset:
                data = form.cleaned_data
                if len(data.keys()) > 0:
                    if data["type"] is not None:
                        if data['type'].id == identity_id.id:
                            if not data['DELETE']:
                                if client.juristic_person.type == 'individual':
                                    if data['status'] == 'V':
                                        if not Account.objects.filter(client_id=client.id).exists():
                                            balance = Decimal(0.00)
                                            available = Decimal(0.00)
                                            locked = Decimal(0.00)
                                            localtime = timezone.localtime()
                                            new_account = Account(client=client, balance=balance, locked=locked,
                                                                  available=available, last_update_time=localtime)
                                            new_account.save()
                    else:
                        messages.error(request, _(f"Error saving update changes: Document does not have a type."))

                        return HttpResponseRedirect(
                            reverse("clients:documents_update", kwargs={"uuid": client.uuid})
                        )
            formset.save()
            messages.success(
                request, _(f"Saved changes to {saved} document(s).{deleted_message}")
            )

            return HttpResponseRedirect(
                reverse("clients:documents_detail", kwargs={"uuid": client.uuid})
            )

        # Remove error when clicking on save changes that file not not found.
        if client.juristic_person_individual:
            doc = Document.objects.filter(juristic_person_individual_id=client.juristic_person_individual)
        elif client.juristic_person_trust:
            doc = Document.objects.filter(juristic_person_trust_id=client.juristic_person_trust)
        elif client.juristic_person_company:
            doc = Document.objects.filter(juristic_person_company_id=client.juristic_person_company)
        else:
            pass
        if doc.count() > 0:
            if len(request.FILES) == 0:
                formset_errors = {}
                return HttpResponseRedirect(
                    reverse("clients:documents_detail", kwargs={"uuid": client.uuid})
                )
        return JsonResultResponse(False, _("Error saving update changes"), formset_errors)

    def _upload_files(self, request, client):

        if next(request.FILES.items())[0].startswith("dropzone"):
            # Uploading files from drop zone
            prefix = "dropzone"
        else:
            prefix = next(request.FILES.items())[0]
            prefix = prefix[: prefix.index("-file")]

        document_form = modelform_factory(
            Document,
            form=DocumentForm.type_limited_document_form_factory(
                client.juristic_person, prefix=prefix
            ),
        )

        document_id = request.POST.get(f"{prefix}-uuidmodel_ptr", "")

        if document_id:
            # Replacing file for an existing document
            document = get_object_or_404(Document, id=document_id)
            form = document_form(request.POST, request.FILES, instance=document)
        else:
            # Uploading file for new document.
            # Set juristic person to that of current client to ensure form is valid when constructed
            document = Document(juristic_person=client.juristic_person)
            form = document_form(request.POST, request.FILES, instance=document)

        if form.is_valid():
            document_type = form.cleaned_data["type"]
            document_type = document_type.type if document_type else "file"

            if document_id:
                message = _(
                    f"Replaced existing {document_type} with '{form.cleaned_data['file'].name}'"
                )
            else:
                message = _(
                    f"Uploaded {document_type} '{form.cleaned_data['file'].name}'"
                )

            form.save()

            formset = self._get_document_formset(client)
            helper = DocumentFormHelper()
            context = {
                "object": client,
                "formset": formset,
                "helper": helper,
                "form_id": "document-list",
            }
            context.update(csrf(request))

            formset_html = render_crispy_form(formset, helper=helper, context=context)

            return JsonResultResponse(True, message, formset_html)

        return JsonResultResponse(
            False, _("Error uploading documents"), form.errors.get_json_data()
        )


document_update_view = DocumentUpdateView.as_view()


class ExchangeApprovalsTable(tables.Table):
    selection = columns.CheckBoxColumn(accessor="uuid", orderable=False,
                                       attrs={'th__input': {'onclick': 'toggle(this)'}})

    class Meta:
        model = Client
        fields = (
            "name",
            "client_id",
            "account__id",
            "sumsub_status",
            "sumsub_verified_date",
            "exchange_approved",
        )
        sequence = ("selection", "name", "client_id", "account__id", "sumsub_status", "sumsub_verified_date",
                    "exchange_approved")
        attrs = {"class": "table text-nowrap"}

    name = columns.Column(
        verbose_name="Name",
        accessor="get_full_name",
        order_by=(
            "juristic_person_individual__contact__first_name",
            "juristic_person_individual__contact__last_name",
            "juristic_person_company__contact__first_name",
            "juristic_person_company__contact__last_name",
            "juristic_person_trust__contact__first_name",
            "juristic_person_trust__contact__last_name",
        ),
        linkify=("clients:detail", [A("uuid")]),
    )
    client_id = columns.Column(verbose_name="Client", order_by=("client_id",))
    account__id = columns.Column(
        verbose_name="Account",
        order_by=("accounts",),
        linkify=("clients:cash_instruction_client_list", [A("uuid")]),
    )
    sumsub_status = columns.Column(
        verbose_name="Sumsub Status"
    )
    sumsub_verified_date = columns.DateColumn(
        verbose_name="Sumsub Verified Date",
        format="D, N j, Y, G:i"
    )
    exchange_approved = columns.BooleanColumn(
        verbose_name="Exchange Approved"
    )


class ExchangeApprovalsListView(LoginRequiredMixin, PermissionRequiredMixin, SearchableListMixin, SingleTableView):
    """
     Renders the list of exchange approvals for clients who have been approved
    """
    permission_required = "clients.change_client"
    template_name = "clients/exchange_approvals_list.html"
    ordering = "-modified"
    http_method_names = ["get", "post"]

    search_fields = [
        "user__username",
        "juristic_person_individual__identifier",
        "juristic_person_company__name",
        "juristic_person_company__registration_number",
        "juristic_person_trust__trust_number",
        "juristic_person_trust__name",
        "client_id",
    ]
    for person in JuristicPersonMixin.get_configured_person_types():
        search_fields.append(f"{person}__contact__first_name")
        search_fields.append(f"{person}__contact__last_name")
        search_fields.append(f"{person}__contact__cell_phone")
        search_fields.append(f"{person}__contact__email_address")

    model = Client
    table_class = ExchangeApprovalsTable

    def get_context_data(self, **kwargs):
        kwargs["client_types"] = _get_client_type_options()
        return super().get_context_data(**kwargs)

    def get_queryset(self):
        qs = super().get_queryset()
        query = self.get_search_query()

        if query:
            # Also perform search on related Account IDs
            client_ids = Account.objects.values_list("client_id", flat=True).filter(
                id__icontains=query
            )
            if client_ids:
                qs = qs | Client.objects.filter(id__in=client_ids).distinct()
        if self.request.user.accessgroup_set.exists():
            filtered = filtered_clients(self.request.user)
            qs = qs.intersection(filtered)

        qs = qs.filter(exchange_approved=False,
                       sumsub_status=Client.SUMSUB_STATUS_CHOICES.verified,
                       juristic_person_individual__isnull=False)  # Only allow individuals
        return qs

    def post(self, request, *args, **kwargs):
        client_uuids = request.POST.getlist("selection")
        if client_uuids:
            try:
                for uuid in client_uuids:
                    client = get_object_or_404(Client, uuid=uuid)
                    client.exchange_approved = True
                    client.save()
                messages.success(request, _(f"{len(client_uuids)} clients exchange approved updated successfully."))
            except Exception as e:
                messages.error(request, _(f"Could not update the exchange approved with error {e}."))

        return HttpResponseRedirect(
            reverse("clients:exchange_approvals")
        )


exchange_approvals_list_view = ExchangeApprovalsListView.as_view()


class MarketOrderListView(LoginRequiredMixin, PermissionRequiredMixin, TemplateView):
    """
    Renders the list of market orders for the client specified by the UUID parameter.
    """

    permission_required = "clients.view_marketorder"
    template_name = "clients/market_order_list.html"

    filterset_class = MarketOrderFilter

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context["filter"] = self.filterset_class()
        context["helper"] = MarketOrderFilterHelper()
        context["redirect_url_name"] = "clients:market_order_list"
        context["html_table_view_url"] = reverse("clients:market_orders_html_table")

        return context


market_order_list_view = MarketOrderListView.as_view()


class PositionClientTable(PositionTable):
    class Meta:
        template_name = "django_tables2/bootstrap4-responsive.html"

    account_id = None
    modified = None

    @classmethod
    def prep_client_table_data(cls, client_positions):
        data = []

        for position in client_positions:
            if position.broker_locked == Decimal(0.00):
                # No broker-locked shares: show registry status as is.
                encumbered = (
                    f"{utils.render_value(position.broker_encumbered, decimals=0)}"
                )
                locked = (
                    f"{utils.render_value(position.broker_locked + position.locked, decimals=0)}"
                    f"({utils.render_value(position.broker_locked, decimals=0)})"
                )
                available = (
                    f"{utils.render_value(position.broker_available, decimals=0)} "
                    f"({utils.render_value(position.broker_available - position.available, decimals=0)})"
                )
            else:
                # Provide visual indication of shares that are locked on broker side.
                if position.broker_encumbered > Decimal(0.00):
                    locked = (
                        f"{utils.render_value(position.broker_locked + position.locked, decimals=0)} "
                        f"({utils.render_value(position.broker_locked, decimals=0)})"
                    )

                    encumbered = (
                        f"{utils.render_value(position.broker_encumbered, decimals=0)}"
                    )

                    available = (
                        f"{utils.render_value(position.broker_available, decimals=0)} "
                        f"({utils.render_value(position.broker_available - position.available, decimals=0)})"
                    )
                else:
                    locked = (
                        f"{utils.render_value(position.broker_locked + position.locked, decimals=0)} "
                        f"({utils.render_value(position.broker_locked, decimals=0)})"
                    )

                    encumbered = (
                        f"{utils.render_value(position.broker_encumbered, decimals=0)} "
                    )

                    available = (
                        f"{utils.render_value(position.broker_available, decimals=0)} "
                        f"({utils.render_value(position.broker_available - position.available, decimals=0)})"
                    )
            data.append(
                {
                    "symbol": position.symbol,
                    "balance": position.balance,
                    "locked": locked,
                    "encumbered": encumbered,
                    "available": available,
                }
            )
        return data


class MarketOrderCreateView(
    LoginRequiredMixin,
    PermissionRequiredMixin,
    SuccessMessageMixin,
    SingleTableView,
    CreateView,
):
    permission_required = "clients.add_marketorder"
    template_name = "clients/market_order_form.html"

    model = MarketOrder
    form_class = MarketOrderForm
    table_class = PositionClientTable

    object = None
    object_list = None

    last_change = None

    def get_success_url(self):
        return reverse(
            "clients:market_order_client_list", kwargs={"uuid": self.kwargs["uuid"]}
        )

    @property
    def success_message(self):
        return f"{self.model._meta.verbose_name.capitalize()} created!"

    @property
    def error_message(self):
        return (
            f"Error creating new {self.model._meta.verbose_name.capitalize()} "
            f"- please review validation errors for details."
        )

    def get(self, request, *args, **kwargs):
        self.object = get_object_or_404(Client, uuid=self.kwargs["uuid"])

        return super().get(request, *args, **kwargs)

    def get_form_kwargs(self):
        """
        :return: The form context, with the client ID injected into the context for the form that will be submitted.
        """
        kwargs = super().get_form_kwargs()

        if self.request.method.lower() in ("post", "put"):

            self.object = get_object_or_404(Client, uuid=self.kwargs["uuid"])

            if not self.object.is_registry_approved:
                # UI only allows loading market orders for broker-linked clients - something suspicious here...
                raise SuspiciousOperation(
                    f"Cannot create market order: client '{self.object}' has not been broker linked yet."
                )

            kwargs["data"] = kwargs["data"].copy()  # Get mutable copy of data
            kwargs["data"].update({"account": self.object.account_id})

        return kwargs

    def get_queryset(self):
        queryset = self.object.positions
        self.last_change = queryset.aggregate(Min("modified"))["modified__min"]

        return queryset

    def get_table_data(self):
        self.object_list = PositionClientTable.prep_client_table_data(
            self.get_queryset()
        )

        return super().get_table_data()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        helper = MarketOrderFormHelper()

        context.update(
            {
                "object": self.object,
                "tables": [
                    context["table"]
                ],  # Generic client header template expects a list of tables.
                "helper": helper,
                "last_change": self.last_change,
            }
        )

        return context

    def form_invalid(self, form):
        messages.error(self.request, self.error_message)

        return super().form_invalid(form)


market_order_create_view = MarketOrderCreateView.as_view()


class MarketOrderDetailView(
    LoginRequiredMixin, PermissionRequiredMixin, BackNavigationMixin, DetailView
):
    permission_required = "clients.view_marketorder"
    template_name = "clients/market_order_detail.html"

    query_string = True
    model = MarketOrder

    slug_field = "id"
    slug_url_kwarg = "id"


market_order_detail_view = MarketOrderDetailView.as_view()


class MarketOrderUpdateView(
    LoginRequiredMixin,
    PermissionRequiredMixin,
    SuccessMessageMixin,
    BackNavigationMixin,
    RedirectView,
):
    """
    User's should only be able to either 'approve', or 'cancel' a market order - all other fields are
    read-only.

    As such, we don't need a conventional Django 'update' screen and instead rely on using a post request for
    updating the MarketOrder's status and then redirecting back to the list view.
    """

    permission_required = "clients.view_marketorder"
    http_method_names = ["post"]  # Only accept 'POST' requests

    def _validate_status_transition(self, order_id, status):
        if status not in [
            MarketOrder.STATUS_CHOICES.pending,
            MarketOrder.STATUS_CHOICES.request_cancel,
        ]:
            # UI only allows status changes to 'pending' or 'request_cancel' - something suspicious here...
            raise SuspiciousOperation(
                f"Invalid status transition to '{MarketOrder.STATUS_CHOICES[status]}' attempted for "
                f"order with ID: {order_id}."
            )

    def get_redirect_url(self, *args, **kwargs):
        return f"{self.request.META['HTTP_REFERER']}?back_url={self.get_back_url()}"

    def post(self, request, *args, **kwargs):
        order_id = kwargs["id"]

        # Set the status as well as the user that made the change.
        status = kwargs["status"]
        self._validate_status_transition(order_id, status)

        try:
            if status == MarketOrder.STATUS_CHOICES.pending:
                if not request.user.has_perm("clients.change_marketorder"):
                    raise PermissionDenied

                # Order approved, submit to exchange for processing
                message = MarketOrder.submit(
                    order_id, self.request.user.broker_rep_id.registry_id
                )
                messages.info(request, message)
            else:
                # Cancellation
                if not (
                    request.user.has_perm("clients.change_marketorder")
                    or request.user.has_perm("clients.cancel_marketorder")
                ):
                    raise PermissionDenied

                message = MarketOrder.cancel(
                    order_id, self.request.user.broker_rep_id.registry_id
                )
                messages.info(request, message)

        except ValidationError as e:
            messages.error(self.request, " ".join(e.messages))

        except MarketOrder.DoesNotExist:
            raise Http404("No MarketOrder matches the given query.")

        return super().post(request, *args, **kwargs)


market_order_update_view = MarketOrderUpdateView.as_view()


class MarketOrderClientTable(MarketOrderTable):
    class Meta:
        fields = (
            "order_id",
            "status",
            "side",
            "security",
            "quantity",
            "quantity_filled",
            "quantity_remaining",
            "price",
            "trade_value_estimate",
            "status_text",
            "created_by",
            "transact_time",
            "approve",
            "cancel",
        )

        status_css_mappings = MarketOrderTable.Meta.status_css_mappings
        template_name = "django_tables2/bootstrap4-responsive.html"
        attrs = {"class": "table text-nowrap"}

    name = None


class MarketOrderClientListView(
    LoginRequiredMixin, PermissionRequiredMixin, MultiTableMixin, TemplateView
):
    """
    Renders the list of market order for the client specified by the UUID parameter.
    """

    permission_required = "clients.view_marketorder"
    template_name = "clients/market_order_client_list.html"

    client = None

    model = MarketOrder
    tables = [PositionClientTable, MarketOrderClientTable]
    tables_data = None
    table_pagination = {"per_page": 10}

    last_change = None

    def get(self, request, *args, **kwargs):
        self.client = get_object_or_404(Client, uuid=kwargs["uuid"])

        return super().get(request, *args, **kwargs)

    def get_client_position_queryset(self):
        queryset = self.client.positions
        self.last_change = queryset.aggregate(Min("modified"))["modified__min"]

        return queryset

    def get_market_orders_queryset(self):
        queryset = MarketOrder.objects.filter(
            account_id=self.client.account_id
        ).order_by("-transact_time", "-created")

        return queryset

    def get_tables_data(self):
        self.tables_data = [
            PositionClientTable.prep_client_table_data(
                self.get_client_position_queryset()
            ),
            self.get_market_orders_queryset(),
        ]

        return super().get_tables_data()

    def get_context_data(self, *, object_list=None, **kwargs):
        context = super().get_context_data(**kwargs)

        context.update({"object": self.client, "last_change": self.last_change})

        return context


market_order_client_list_view = MarketOrderClientListView.as_view()


class WorkflowView(LoginRequiredMixin, PermissionRequiredMixin, View):
    permission_required = "comments.view_workflowcomment"
    slug_field = "uuid"
    slug_url_kwarg = "uuid"

    class Meta:
        abstract = True

    def get(self, request, uuid, **kwargs):
        client = get_object_or_404(Client, uuid=uuid)

        return render(
            self.request,
            "clients/workflow_form.html",
            {"object": client, **DocumentView.get_doc_status_context(client)},
        )


workflow_view = WorkflowView.as_view()


class FicaTable(tables.Table):
    class Meta:
        model = Client
        fields = ["channel", "start"]
        sequence = ("name", "channel", "start", "modified")
        attrs = {"class": "table text-nowrap"}

    name = columns.Column(
        verbose_name="Name",
        accessor="get_full_name",
        order_by="juristic_person_individual__contact__first_name",
        linkify=("clients:documents_detail", [A("uuid")]),
    )

    start = columns.DateColumn(
        verbose_name="Registered", format="D, N j, Y", order_by="start"
    )
    modified = columns.DateColumn(format="D, N j, Y, G:i")


class FicaListView(
    LoginRequiredMixin, PermissionRequiredMixin, SearchableListMixin, SingleTableView
):
    permission_required = "clients.view_client"

    search_fields = [
        "user__username",
        "juristic_person_individual__identifier",
        "juristic_person_company__name",
        "juristic_person_company__registration_number",
        "juristic_person_trust__trust_number",
        "juristic_person_trust__name",
        "account_id",
        "client_id",
    ]

    for person in JuristicPersonMixin.get_configured_person_types():
        search_fields.append(f"{person}__contact__first_name")
        search_fields.append(f"{person}__contact__last_name")
        search_fields.append(f"{person}__contact__cell_phone")
        search_fields.append(f"{person}__contact__email_address")

    model = Client
    table_class = FicaTable

    template_name = "clients/fica_list.html"

    def get_queryset(self):
        qs = Client.objects.not_fica_compliant().order_by("-start")
        if self.request.user.accessgroup_set.exists():
            filtered = filtered_clients(self.request.user)
            qs = qs.intersection(filtered)
        return qs

    def get_context_data(self, **kwargs):
        kwargs["client_types"] = _get_client_type_options()
        return super().get_context_data(**kwargs)


fica_list_view = FicaListView.as_view()

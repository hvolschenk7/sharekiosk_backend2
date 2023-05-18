from tkinter.messagebox import NO
from django_tables2 import columns, tables, SingleTableView, A, TemplateColumn
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.utils.html import format_html
from django.views.generic import CreateView, RedirectView, UpdateView, DeleteView
from django.db.models import Q
from django.shortcuts import render, get_object_or_404
from django_tables2.export.views import ExportMixin


from rest_framework import status
from rest_framework.viewsets import ModelViewSet
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from extra_views import SearchableListMixin
from django.urls import reverse, reverse_lazy
import csv
from django.http import HttpResponse
from rest_framework.views import APIView

from sharekiosk_backend.registry.models import Account

from ..prelist import serializers
from ..prelist import models
from .forms import PreListCommitmentForm, PreListForm, PreListCommitmentForm
from datetime import datetime
from dal import autocomplete
from sharekiosk_backend.market.models import Security, SecurityTradingStatus

from ..filter import get_filtered_data, filtered_clients


class PreListModelViewSet(ModelViewSet):
    authentication_classes = (TokenAuthentication,)
    permission_classes = (IsAuthenticated,)
    serializer_class = serializers.PrelistModelSerializer
    renderer_classes = (JSONRenderer,)
    queryset = models.PreList.objects.filter(active=True, end__gte=datetime.now().date())
    filterset_fields = ['security__id', 'security__name']



class PreListCommitmentModelViewSet(ModelViewSet):
    authentication_classes = (TokenAuthentication,)
    permission_classes = (IsAuthenticated,)
    serializer_class = serializers.PreListCommitmentModelSerializer
    renderer_classes = (JSONRenderer,)
    queryset = models.PreListCommitment.objects.all()
    filterset_fields = ['account__id', 'prelist__id']


class PreListCommitmentTable(tables.Table):
    total_price = columns.Column(
        accessor='get_total_price'
    )
    account_Name = columns.Column(
        accessor='get_account_name'
    )
    security = columns.Column(
        accessor='get_security'
    )
    security_ID = columns.Column(
        accessor='get_security_ID'
    )
    investment_fee = columns.Column(
        accessor='get_investment_fee'
    )
    vat_fee = columns.Column(
        accessor='get_vat_fee'
    )
    delete = TemplateColumn(template_name='prelist/delete_template.html', orderable=False)
    edit = TemplateColumn(template_name='prelist/edit_template.html', orderable=False)



    class Meta:
        model = models.PreListCommitment
        fields = (
            "account_Name",
            "account",
            "prelist",
            "security",
            "security_ID",
            "quantity",
            "total_price",
            "investment_fee",
            "vat_fee",
            "payment_status",
            "payment_method",
            "edit",
            "delete"
        )
        sequence = fields
        attrs = {"class": "table text-nowrap"}

    account = columns.Column(
        verbose_name="Account",
        order_by=("account",),
    )

    prelist = columns.Column(
        verbose_name="Prelist",
        order_by=("prelist",),
    )

    quantity = columns.Column(
        verbose_name="Quantity",
        order_by=(
            "quantity",
        ),
    )

    @staticmethod
    def render_total_price(value):
        return f"{format(value, '.2f')}"


    @staticmethod
    def render_investment_fee(value):
        return f"{format(value, '.2f')}"

    @staticmethod
    def render_vat_fee(value):
        return f"{format(value, '.2f')}"

    @staticmethod
    def render_account(value):
        return value.id

    @staticmethod
    def render_client(value):
        return value.client.id
    @staticmethod
    def render_prelist(value):
        return value.id


class PreListCommitmentListView(
    ExportMixin,
    LoginRequiredMixin,
    PermissionRequiredMixin,
    SearchableListMixin,
    SingleTableView
):
    permission_required = "clients.view_client"
    ordering = "-modified"
    export_name = "PreListCommitments"
    exclude_columns = ['edit', 'delete']


    model = models.PreListCommitment
    table_class = PreListCommitmentTable

    def get(self, request, prelist_id=None, *args, **kwargs):
        if prelist_id:
            self.prelist = get_object_or_404(models.PreList, id=prelist_id)

        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        qs = models.PreListCommitment.objects.all()
        query = self.get_search_query()
        prelist_id = self.kwargs.get('prelist_id', None)
        if query:
            try:
                qs = qs.filter(
                    Q(account__id=query) |
                    Q(account__client_id=query) |
                    Q(prelist__security__id=query) |
                    Q(prelist_id=query)
                )
            except:
                qs = qs.filter(
                    Q(prelist__security__name__icontains=query) |
                    Q(account__client__user__first_name__icontains=query)
                )
        if prelist_id:
            qs = qs.filter(prelist__id=prelist_id)

        if self.request.user.accessgroup_set.exists():
            data = get_filtered_data(self.request.user, Account, models.PreListCommitment)
            qs = qs.intersection(data)
        return qs


prelistcommitment_list_view = PreListCommitmentListView.as_view()


class PreListIDRedirectView(RedirectView):

    def get_redirect_url(self, prelist_id, view_name, *args, **kwargs):
        prelist = get_object_or_404(models.PreList, id=prelist_id)

        return reverse(f"prelist:{view_name}", kwargs={"prelist_id": prelist.id})


prelist_id_redirect_view = PreListIDRedirectView.as_view()


class CommitmentEditRedirectView(RedirectView):

    def get_redirect_url(self, commitment_id, view_name, *args, **kwargs):
        commitment = get_object_or_404(models.PreListCommitment, id=commitment_id)

        return reverse(f"prelist:{view_name}", kwargs={"commitment_id": commitment.id})


commitment_edit_redirect_view = CommitmentEditRedirectView.as_view()


class PreListTable(tables.Table):
    balance = columns.Column(
        accessor='get_balance'
    )
    security_ID = columns.Column(
        accessor='get_security_ID'
    )
    id = columns.Column(
        linkify=(
            "prelists:prelist_id_redirect",
            {
                "prelist_id": A('get_prelist_ID'),
                "view_name": "commitment_list"
            },
            ),
        )
    delete = TemplateColumn(template_name='prelist/list/delete_template.html', orderable=False)
    edit = TemplateColumn(template_name='prelist/list/edit_template.html', orderable=False)

    class Meta:
        model = models.PreList
        fields = (
            "id",
            "security",
            "security_ID",
            "quantity",
            "balance",
            "price",
            "investment_fee",
            "vat_fee",
            "image",
            "start",
            "end",
            "edit",
            "delete"
        )
        sequence = fields
        attrs = {"class": "table text-nowrap"}

    security = columns.Column(
        verbose_name="Security",
        order_by=("security",),
    )

    price = columns.Column(
        verbose_name="Price",
        order_by=("price",),
    )

    quantity = columns.Column(
        verbose_name="Quantity",
        order_by=(
            "quantity",
        ),
    )
    investment_fee = columns.Column(
        verbose_name="Investment Fee",
        order_by=(
            "investment_fee",
        ),
    )

    vat_fee = columns.Column(
        verbose_name="Vat Fee",
        order_by=(
            "vat_fee",
        ),
    )

    image = columns.Column(
        verbose_name="Prelist Image"
    )

    @staticmethod
    def render_price(value):
        return f"{format(value, '.2f')}"

    @staticmethod
    def render_investment_fee(value):
        return f"{format(value, '.2f')}%"

    @staticmethod
    def render_vat_fee(value):
        return f"{format(value, '.2f')}%"

    @staticmethod
    def render_security(value):
        return value.name


class PreListListView(
    LoginRequiredMixin, PermissionRequiredMixin, SearchableListMixin, SingleTableView
):
    permission_required = "clients.view_client"
    ordering = "-modified"

    search_fields = ["security"]

    model = models.PreList
    table_class = PreListTable

    def get_queryset(self):
        qs = models.PreList.objects.filter(active=True, end__gte=datetime.now().date())
        query = self.get_search_query()
        if query:
            qs = qs.filter(
                Q(security__id=query) |
                Q(security__name__icontains=query)
            )
        return qs


prelist_list_view = PreListListView.as_view()



class PreListCreateView(CreateView):
    template_name = "prelist/prelist_form.html"
    model = models.PreList
    form_class = PreListForm

    def get_success_url(self):
        return reverse("prelist:list")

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
        return super().post(request, *args, **kwargs)


prelist_create_view = PreListCreateView.as_view()


class PreListCommitmentCreateView(CreateView):
    template_name = "prelist/prelistcommitment_form.html"
    model = models.PreListCommitment
    form_class = PreListCommitmentForm

    def get_success_url(self):
        return reverse("prelist:commitment_list")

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
        return super().post(request, *args, **kwargs)


prelistcommitment_create_view = PreListCommitmentCreateView.as_view()


class PreListCommitmentUpdateView(UpdateView):
    template_name = "prelist/edit_comm_form.html"
    model = models.PreListCommitment
    form_class = PreListCommitmentForm

    def get_success_url(self):
        return reverse("prelist:commitment_list")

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
        return super().post(request, *args, **kwargs)


prelistcommitment_update_view = PreListCommitmentUpdateView.as_view()


class PreListUpdateView(UpdateView):
    template_name = "prelist/list/edit_form.html"
    model = models.PreList
    form_class = PreListForm

    def get_success_url(self):
        return reverse("prelist:list")

    @property
    def success_message(self):
        return f"{self.model._meta.verbose_name.capitalize()} updated!"

    @property
    def error_message(self):
        return (
            f"Error updating new {self.model._meta.verbose_name.capitalize()} "
            f"- please review validation errors for details."
        )

    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


prelist_update_view = PreListUpdateView.as_view()

class PreListCommitmentDeleteView(DeleteView):
    model = models.PreListCommitment
    form_class = PreListCommitmentForm
    success_url = reverse_lazy("prelist:commitment_list")

    def get(self, request, *args, **kwargs) -> HttpResponse:
        return super().delete(request, *args, **kwargs)


prelistcommitment_delete_view = PreListCommitmentDeleteView.as_view()


class PreListDeleteView(DeleteView):
    model = models.PreList
    form_class = PreListForm
    success_url = reverse_lazy("prelist:list")

    def get(self, request, *args, **kwargs) -> HttpResponse:
        return super().delete(request, *args, **kwargs)


prelist_delete_view = PreListDeleteView.as_view()

class AccountAutoCompleteView(
    LoginRequiredMixin, PermissionRequiredMixin, autocomplete.Select2QuerySetView
):

    permission_required = "market.view_security"

    def get_result_value(self, result: Account):
        """Returns the Security id as the result."""
        return str(result.id)

    def get_result_label(self, result):
        return f"{result.client.get_full_name()} - {result.balance}"

    def get_results(self, context):
        """Return data for the 'results' key of the response."""
        return [
            {
                "id": self.get_result_value(result),
                "text": self.get_result_label(result),
                "selected_text": self.get_selected_result_label(result),
            }
            for result in context["object_list"]
        ]

    def get_queryset(self):
        qs =Account.objects.all()
        if self.q:
            query = Q(security__symbol__icontains=self.q) | Q(security__security_desc__icontains=self.q)
            qs = qs.filter(query)

        return qs


account_autocomplete_view = AccountAutoCompleteView.as_view()


class PreListAutoCompleteView(
    LoginRequiredMixin, PermissionRequiredMixin, autocomplete.Select2QuerySetView
):

    permission_required = "market.view_security"

    def get_result_value(self, result: models.PreList):
        """Returns the Security id as the result."""
        return str(result.id)

    def get_result_label(self, result):
        return f"{result.security.symbol} - {result.security.security_desc}"

    def get_results(self, context):
        """Return data for the 'results' key of the response."""
        return [
            {
                "id": self.get_result_value(result),
                "text": self.get_result_label(result),
                "selected_text": self.get_selected_result_label(result),
            }
            for result in context["object_list"]
        ]

    def get_queryset(self):
        qs =models.PreList.objects.filter(active=True, end__gte=datetime.now().date())
        if self.q:
            query = Q(security__symbol__icontains=self.q) | Q(security__security_desc__icontains=self.q)
            qs = qs.filter(query)

        return qs


prelist_autocomplete_view = PreListAutoCompleteView.as_view()


class SecurityAutoCompleteView(
    LoginRequiredMixin, PermissionRequiredMixin, autocomplete.Select2QuerySetView
):
    """
    An instantiation of django-autocomplete-light view that performs queries based on a Security's symbol or name.
    """

    permission_required = "market.view_security"

    def get_result_value(self, result: Security):
        """Returns the Security id as the result."""
        return str(result.id)

    def get_result_label(self, result):
        return f"{result.symbol} - {result.security_desc}"

    def get_results(self, context):
        """Return data for the 'results' key of the response."""
        return [
            {
                "id": self.get_result_value(result),
                "text": self.get_result_label(result),
                "selected_text": self.get_selected_result_label(result),
            }
            for result in context["object_list"]
        ]

    def get_queryset(self):
        qs = Security.objects.all().exclude(
            trading_status__status=SecurityTradingStatus.TRADING_STATUS.de_listed
        )
        if self.q:
            query = Q(symbol__icontains=self.q) | Q(security_desc__icontains=self.q)
            qs = qs.filter(query)

        return qs


security_autocomplete_view = SecurityAutoCompleteView.as_view()

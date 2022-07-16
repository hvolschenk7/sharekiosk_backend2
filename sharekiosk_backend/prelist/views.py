from django_tables2 import columns, tables, SingleTableView, A, MultiTableMixin
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.views.generic import (
    UpdateView,
    CreateView,
    DetailView,
    RedirectView,
    TemplateView,
)

from rest_framework.viewsets import ModelViewSet
from rest_framework.renderers import JSONRenderer
from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticated
from extra_views import SearchableListMixin
from django.utils.text import slugify
from django.core import validators
from django.urls import reverse
import csv
from django.http import HttpResponse
from rest_framework.views import APIView

from ..prelist import serializers
from ..prelist import models
from ..core.views import NestedFormView
from .forms import PreListCommitmentForm, PreListForm, PreListCommitmentForm


class PreListModelViewSet(ModelViewSet):
    authentication_classes = (TokenAuthentication,)
    permission_classes = (IsAuthenticated,)
    serializer_class = serializers.PrelistModelSerializer
    renderer_classes = (JSONRenderer,)
    queryset = models.PreList.objects.all()


class PreListCommitmentModelViewSet(ModelViewSet):
    authentication_classes = (TokenAuthentication,)
    permission_classes = (IsAuthenticated,)
    serializer_class = serializers.PreListCommitmentModelSerializer
    renderer_classes = (JSONRenderer,)
    queryset = models.PreListCommitment.objects.all()


class PreListCommitmentTable(tables.Table):
    total_price = columns.Column(
        accessor='get_total_price'
    )
    client = columns.Column(
        accessor='get_client'
    )

    class Meta:
        model = models.PreListCommitment
        fields = (
            "account",
            "prelist",
            "quantity"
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
    def render_account(value):
        return value.id


class PreListCommitmentListView(
    LoginRequiredMixin, PermissionRequiredMixin, SearchableListMixin, SingleTableView
):
    permission_required = "clients.view_client"
    ordering = "-modified"


    model = models.PreListCommitment
    table_class = PreListCommitmentTable

    def get_queryset(self):
        qs = models.PreListCommitment.objects.all()
        query = self.get_search_query()

        if query:
            qs = models.PreListCommitment.objects.filter(
                Q(account__id=query) |
                Q(account__client_id=query) |
                Q(security__name__icontains=query)
            )

        return qs


prelistcommitment_list_view = PreListCommitmentListView.as_view()


class PreListTable(tables.Table):
    balance = columns.Column(
        accessor='get_balance'
    )

    class Meta:
        model = models.PreList
        fields = (
            "security",
            "quantity",
            "balance",
            "price",
            "start",
            "end"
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
    
    @staticmethod
    def render_price(value):
        return f"{format(value, '.2f')}"
    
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
        qs = models.PreList.objects.all()
        query = self.get_search_query()
        if query:
            qs = models.PreList.objects.filter(
                security__name__icontains=query
            )
        return qs


prelist_list_view = PreListListView.as_view()



class PreListCreateView(CreateView):
    template_name = "prelist/prelist_form.html"
    model = models.PreList
    form_class = PreListForm

    #fields = ["security", "quantity", "price", "start", "end"]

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
        print('Ttatatatatattatatatta')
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


class ExportCSVEncumbrances(APIView):

    def get(self, request, *args, **kwargs):
        encumbrances = models.PreListCommitment.objects.all()
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="file.csv"'
        writer = csv.writer(response)
        writer.writerow(['Account', 'Quantity', 'PreList'])
        for encumbrance in encumbrances:
            writer.writerow(
                [encumbrance.account.id, encumbrance.quantity, encumbrance.prelist])
        return response


export_view = ExportCSVEncumbrances.as_view()

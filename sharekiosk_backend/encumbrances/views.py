from django.shortcuts import render

from django_tables2 import columns, tables, SingleTableView, A, MultiTableMixin
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from extra_views import SearchableListMixin
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated, AllowAny

from .api.serializers.serializers import EncumbranceSerializer, EncumbranceReadSerializer
from .models import Encumbrance

# Create your views here.
class EncumbranceViewset(viewsets.ModelViewSet):
    """
    A viewset for the encumbrances
    """
    queryset = Encumbrance.objects.all()
    serializer_class = EncumbranceSerializer

    permission_classes = (AllowAny,)


encumbrance_view = EncumbranceViewset.as_view({'get': 'list', 'post': 'create'})


class EncumbranceTable(tables.Table):
    client_id = columns.Column(accessor='getClientID')

    class Meta:
        model = Encumbrance
        fields = (
            "client_id",
            "account__id",
            "security_id",
            "registry_id",
            "quantity",
            "symbol",
            "status",
            "last_update_time",
        )
        sequence = fields
        attrs = {"class": "table text-nowrap"}

    account__id = columns.Column(
        verbose_name="Account",
        order_by=("accounts",),
        # linkify=("clients:cash_instruction_client_list", [A("uuid")]),
    )

    security_id = columns.Column(
        verbose_name="Security ID",
        order_by=("security_id",),
    )

    registry_id = columns.Column(
        verbose_name="Registry_ID",
        order_by=("registry_id",),
    )

    quantity = columns.Column(
        verbose_name="Quantity",
        order_by=(
            "quantity",
        ),
    )

    symbol = columns.Column(
        verbose_name="Symbol",
        order_by=(
            "symbol",
        )
    )

    status = columns.Column(
        verbose_name="Status",
        order_by=(
            "status",
        )
    )

    last_update_time = columns.DateColumn(format="D, N j, Y, G:i")


class EncumbranceListView(
    LoginRequiredMixin, PermissionRequiredMixin, SearchableListMixin, SingleTableView
):
    permission_required = "clients.view_client"
    ordering = "-modified"

    search_fields = [
        "client_id",
        "account__id",
        "security_id",
        "registry_id",
        "status"
    ]

    model = Encumbrance
    table_class = EncumbranceTable

    def get_queryset(self):
        qs = Encumbrance.objects.all()
        query = self.get_search_query()

        if query:
            account_ids = Encumbrance.objects.values_list("account", flat=True).filter(
                registry_id__icontains=query
            )

            if account_ids:
                qs = qs
        return qs


encumbrance_list_view = EncumbranceListView.as_view()

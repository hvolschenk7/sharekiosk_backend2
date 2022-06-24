from django.shortcuts import render

from django_tables2 import columns, tables, SingleTableView, A, MultiTableMixin
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from extra_views import SearchableListMixin
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework import status

from .api.serializers.serializers import EncumbranceSerializer, EncumbranceReadSerializer
from .models import Encumbrance

from sharekiosk_backend.clients.filters import ClientFilter, ClientFilterHelper


# Create your views here.
class EncumbranceViewset(viewsets.ModelViewSet):
    """
    A viewset for the encumbrances
    """
    queryset = Encumbrance.objects.all()
    serializer_class = EncumbranceSerializer

    permission_classes = (AllowAny,)

    lookup_field = "pk"


    # def destroy(self, request, pk=None, *args, **kwargs):
    #     """
    #     Overrides the destroy function and changes the quantity value for
    #     the encumbrance to zero (0)
    #     :param request: request object
    #     :param pk: primary key field
    #     :param args:
    #     :param kwargs:
    #     :return: Updated encumbrance object with updated quantity.
    #     """
    #
    #     instance = self.get_object()
    #     data = {
    #         "quantity": 0,
    #     }
    #     serializer = self.serializer_class(instance=instance,
    #                                        data=data,
    #                                        partial=True)
    #     if serializer.is_valid():
    #         serializer.save()
    #         return Response(data=serializer.data, status=status.HTTP_201_CREATED)
    #     else:
    #         return Response(data=serializer.errors, status=status.HTTP_400_BAD_REQUEST)


encumbrance_view = EncumbranceViewset.as_view({'get': 'list',
                                               'post': 'create',
                                               })
encumbrance_view_get = EncumbranceViewset.as_view({'get': 'retrieve',
                                                   'put': 'update',
                                                   'patch': 'partial_update',
                                                   'delete': 'destroy'})


class EncumbranceTable(tables.Table):
    accounts = columns.Column(accessor='getClientID',
                              linkify=(
                                  "clients:account_id_redirect",
                                  {"account_id": A('getClientID'), "view_name": "market_order_client_list"},
                              ),
                            )

    class Meta:
        model = Encumbrance
        fields = (
            "accounts",
            "security_id",
            "registry_id",
            "quantity",
            "symbol",
            "status",
            "last_update_time",
        )
        sequence = fields
        attrs = {"class": "table text-nowrap"}

    # account__id = columns.Column(
    #     verbose_name="Account",
    #     order_by=("accounts",),
    #     linkify=(
    #         "clients:account_id_redirect",
    #         {"account_id": A("account_id"), "view_name": "market_order_client_list"},
    #     ),
    # )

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

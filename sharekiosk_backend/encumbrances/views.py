from django.shortcuts import render

from django_tables2 import columns, tables, SingleTableView, A, MultiTableMixin
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.utils.translation import ugettext_lazy as _

from extra_views import SearchableListMixin
from rest_framework import viewsets
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response

from sharekiosk_backend.core.api import serializers
from sharekiosk_backend.core.views import JsonResultResponse

from .api.serializers.serializers import EncumbranceSerializer, EncumbranceReadSerializer
from .models import Encumbrance


# Create your views here.
class EncumbranceViewset(viewsets.ModelViewSet):
    """
    A viewset for the encumbrances
    """
    queryset = Encumbrance.objects.all()
    serializer_class = EncumbranceSerializer

    permission_classes = (IsAuthenticated,)

    lookup_field = "pk"

    def partial_update(self, request, pk=None, *args, **kwargs):
        """
        Overrides the  function and changes the quantity value for
        the encumbrance to zero (0)
        :param request: request object
        :param pk: primary key field
        :param args:
        :param kwargs:
        :return: Updated encumbrance object with updated quantity.
        """

        instance = self.get_object()
        data = {
            "quantity": 0,
        }
        serializer = self.serializer_class(instance=instance,
                                           data=data,
                                           partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(data=serializer.data, status=status.HTTP_201_CREATED)
        else:
            return Response(data=serializer.errors, status=status.HTTP_400_BAD_REQUEST)


encumbrance_view = EncumbranceViewset.as_view({'get': 'list',
                                               })
encumbrance_view_get = EncumbranceViewset.as_view({'get': 'retrieve',
                                                   'put': 'update',
                                                   'patch': 'partial_update'
                                                   })


class EncumbranceReadViewset(viewsets.ModelViewSet):
    """
    A read viewset for the encumbrances
    """
    serializer_class = EncumbranceSerializer

    permission_classes = (IsAuthenticated,)

    lookup_field = "account"

    def get_queryset(self):
        account = self.request.parser_context.get('kwargs')['account']

        if account is None:
            queryset = Encumbrance.objects.none()
        else:
            queryset = Encumbrance.objects.filter(account=account)
        return queryset

    def retrieve(self, request, pk=None, *args, **kwargs):
        queryset = self.get_queryset()
        pk = self.request.parser_context.get('kwargs')['pk'] or None
        try:
            queryset = queryset.filter(pk=pk)
        except ValidationError as e:
            return JsonResultResponse(
                False,
                _("Could not retrieve client account encumbrance with the id passed"),
                serializers.get_error_details(e.detail),
            )

        serializer = self.get_serializer(queryset, many=True)

        if not serializer.data:
            return JsonResultResponse(
                False,
                _("Could not retrieve client account encumbrance with the id passed"),
                serializer.data,
            )

        return JsonResultResponse(
            True, _("Successfully retrieved client account encumbrance"), serializer.data
        )

    def list(self, request, *args, **kwargs):
        try:
            queryset = self.get_queryset()
        except ValidationError as e:
            return JsonResultResponse(
                False,
                _("Could not retrieve client account encumbrances."),
                serializers.get_error_details(e.detail),
            )

        serializer = self.get_serializer(queryset, many=True)

        if not serializer.data:
            return JsonResultResponse(
                False,
                _("Could not retrieve client account encumbrances."),
                serializer.data,
            )

        return JsonResultResponse(
            True, _("Successfully retrieved client account encumbrances."), serializer.data
        )


encumbrance_read_view = EncumbranceReadViewset.as_view({'get': 'list',
                                                        })
encumbrance_read_view_one = EncumbranceReadViewset.as_view({'get': 'retrieve',
                                                            })


class EncumbranceTable(tables.Table):
    accounts = columns.Column(accessor='getAccountID',
                              linkify=(
                                  "clients:account_id_redirect",
                                  {"account_id": A('getAccountID'), "view_name": "market_order_client_list"},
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

    @staticmethod
    def render_quantity(value):
        return f"{format(value, '.2f')}"


class EncumbranceListView(
    LoginRequiredMixin, PermissionRequiredMixin, SearchableListMixin, SingleTableView
):
    permission_required = "clients.view_client"
    ordering = "-modified"

    search_fields = [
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

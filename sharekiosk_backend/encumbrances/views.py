from django.shortcuts import render

from dal import autocomplete

from django.db.models import Q
from django_tables2 import columns, tables, SingleTableView, A, MultiTableMixin
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.utils.translation import ugettext_lazy as _

from extra_views import SearchableListMixin
from rest_framework import viewsets
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response

from sharekiosk_backend.clients.models import Client
from sharekiosk_backend.registry.models import Account
from sharekiosk_backend.core.api import serializers
from sharekiosk_backend.core.views import JsonResultResponse

from .api.serializers.serializers import EncumbranceSerializer, EncumbranceReadSerializer
from .models import Encumbrance
from ..filter import filtered_clients, get_filtered_data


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
        "account__client_id",
        "security_id",
        "registry_id",
        "status",
    ]

    model = Encumbrance
    table_class = EncumbranceTable

    @staticmethod
    def get_encumbrance_accounts():
        """
        This method returns all accounts
        :return: registry accounts
        """
        registry_accounts = []
        account_ids = Encumbrance.objects.all()
        for account in account_ids:
            registry_accounts.append(account.getAccountID)
        return registry_accounts

    def get_queryset(self):
        qs = super().get_queryset()
        query = self.get_search_query()

        accounts = self.get_encumbrance_accounts()

        # Query to search via registry account numbers
        if query:
            query = int(query)
            if int(query) in accounts:
                client_id = Account.objects.values_list("client_id", flat=True).filter(id=query)

                if client_id:
                    client_id = int(client_id[0])
                    client_id_value = Client.objects.values_list("client_id", flat=True).filter(id=client_id)
                    if client_id_value:
                        qs = Encumbrance.objects.all().filter(account=client_id_value[0])
        if self.request.user.accessgroup_set.exists():
            filtered = filtered_clients(self.request.user)
            qs = qs.filter(account__in=filtered)

        qs = qs.order_by("-modified")
        return qs


encumbrance_list_view = EncumbranceListView.as_view()


class EncumbranceAutoCompleteView(
    LoginRequiredMixin, PermissionRequiredMixin, autocomplete.Select2QuerySetView
):
    """
    An instantiation of django-autocomplete-light view that performs queries based on a Client's account_id.
    """

    permission_required = "clients.view_client"

    def get_result_value(self, result: Encumbrance):
        """Returns the Client Account ID as the result."""
        return str(result.getAccountID)

    def get_results(self, context):
        """Return data for the 'results' key of the response."""
        return [
            {
                "id": self.get_result_value(result),
                "account_id": result.getAccountID,  # Inject the account_id if available
                "text": self.get_result_label(result),
                "selected_text": self.get_selected_result_label(result),
            }
            for result in context["object_list"]
        ]

    def get_queryset(self):
        qs = Encumbrance.objects.none()
        if self.q:
            # Try searching by client_id first as the query is a lot less expensive.
            client_ids = Encumbrance.objects.values_list("account", flat=True).filter(
                id__istartswith=self.q
            )
            qs = Client.objects.filter(id__in=client_ids)

            if len(qs) > 0:
                return qs

        return qs


encumbrance_autocomplete_view = EncumbranceAutoCompleteView.as_view()

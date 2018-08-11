from django.contrib.auth.mixins import LoginRequiredMixin
from django_tables2 import columns, tables, SingleTableView, A
from extra_views import SearchableListMixin

from atrade_backend.common.views import (
    BaseNestedFormCreateView,
    BaseNestedFormUpdateView,
    BaseNestedFormDetailView,
)
from .models import Client
from .forms import IndividualClientForm, OrganizationClientForm


class ClientTable(tables.Table):
    class Meta:
        model = Client
        fields = ["id", "user", "client_group"]
        sequence = ("id", "name", "user", "client_group", "type", "modified")

    id = columns.Column(verbose_name="Account #")

    user = columns.Column(linkify=("users:detail", [A("user")]))

    name = columns.Column(
        verbose_name="Name",
        accessor="get_full_name",
        order_by="juristic_person_individual__contact__first_name",
        linkify=("clients:detail", [A("uuid")]),
    )

    type = columns.Column(verbose_name="Type", accessor="type", orderable=False)

    modified = columns.DateColumn(format="D, N j, Y, G:i")

    def render_type(self, value):
        return value.label


class ClientViewMixin:
    @property
    def form_class(self):
        client_type_id = self.kwargs.get("type", None)
        if client_type_id is None and self.object is not None:
            client_type_id = self.object.type.id

        if client_type_id is not None:
            if client_type_id.lower() == Client.ORGANIZATION.id.lower():
                return OrganizationClientForm

        return IndividualClientForm


class ClientListView(LoginRequiredMixin, SearchableListMixin, SingleTableView):
    search_fields = [
        "id",
        "user__username",
        "juristic_person_individual__contact__first_name",
        "juristic_person_individual__contact__last_name",
        "juristic_person_organization__contact__first_name",
        "juristic_person_organization__contact__last_name",
    ]
    model = Client
    table_class = ClientTable

    # def get_queryset(self):
    #     self.queryset = Client.objects.all().values("id", "uuid", "juristic_person_individual_id", "juristic_person_organization_id", "client_group", "user", "modified")
    #     return super(ClientListView, self).get_queryset()

    def get_table_data(self):
        data = super(ClientListView, self).get_table_data()
        return data


client_list_view = ClientListView.as_view()


class ClientCreateView(LoginRequiredMixin, ClientViewMixin, BaseNestedFormCreateView):
    model = Client


client_create_view = ClientCreateView.as_view()


class ClientUpdateView(LoginRequiredMixin, ClientViewMixin, BaseNestedFormUpdateView):
    model = Client

    slug_field = "uuid"
    slug_url_kwarg = "uuid"


client_update_view = ClientUpdateView.as_view()


class ClientDetailView(LoginRequiredMixin, ClientViewMixin, BaseNestedFormDetailView):
    model = Client

    slug_field = "uuid"
    slug_url_kwarg = "uuid"


client_detail_view = ClientDetailView.as_view()

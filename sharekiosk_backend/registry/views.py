import requests
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core.exceptions import ImproperlyConfigured
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.views.generic.base import TemplateView, RedirectView

from sharekiosk_backend.clients.filters import ClientFilter, ClientFilterHelper
from sharekiosk_backend.clients.models import Client
from sharekiosk_backend.registry import tasks
from sharekiosk_backend.registry.filters import (
    TransactionFilter,
    TransactionFilterHelper,
)


class RegistryListView(LoginRequiredMixin, PermissionRequiredMixin, TemplateView):
    permission_required = None
    template_name = None

    filterset_class = ClientFilter

    def __init__(self, *args, **kwargs):
        if self.permission_required is None:
            raise ImproperlyConfigured(
                "No permissions provided for this registry table view."
            )

        super().__init__(*args, **kwargs)

    class Meta:
        abstract = True

    def get_context_data(self, **kwargs):
        """
        Injects the client 'filter' into the context.

        :param kwargs: The usual keyword arguments.
        :return: Context with 'filter' and 'helper' added to it.
        """
        context = super().get_context_data(**kwargs)

        context["filter"] = self.filterset_class()
        context["helper"] = ClientFilterHelper()

        return context


class AccountListView(RegistryListView):
    permission_required = "registry.view_account"
    template_name = "registry/registry_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["table_type"] = "Accounts"
        context["html_table_view_url"] = reverse("registry:account_html_table")

        return context


account_list_view = AccountListView.as_view()


class PositionListView(RegistryListView):
    permission_required = "registry.view_position"
    template_name = "registry/registry_list.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["table_type"] = "Positions"
        context["html_table_view_url"] = reverse("registry:position_html_table")

        return context


position_list_view = PositionListView.as_view()


class TransactionsListView(RegistryListView):
    permission_required = "registry.view_transaction"
    template_name = "registry/transactions_list.html"

    filterset_class = TransactionFilter

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["helper"] = TransactionFilterHelper()
        context["table_type"] = "Transactions"
        context["html_table_view_url"] = reverse("registry:transactions_html_table")

        return context


transactions_list_view = TransactionsListView.as_view()

class EncumbrancesListView(RegistryListView):
    #TODO: How are these permissions defined?
    permission_required = "registry.view_transaction"
    template_name = "registry/encumbrances_list.html"

    filterset_class = TransactionFilter

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["helper"] = TransactionFilterHelper()
        context["table_type"] = "Encumbrances"
        context["html_table_view_url"] = reverse("registry:encumbrances_html_table")

        return context


encumbrances_list_view = EncumbrancesListView.as_view()


class RegistryRefreshRedirectView(RedirectView):
    @property
    def success_message(self):
        return "Registry data refreshed"

    def get_redirect_url(self, *args, **kwargs):
        client = get_object_or_404(Client, uuid=kwargs["uuid"])
        self.pattern_name = kwargs["view_name"]

        # Pull Holdings and get Transactions in foreground so that balances will be updated on redirect
        try:
            tasks.get_accounts(account_ids=[str(client.account_id)])
            tasks.get_positions(account_ids=[str(client.account_id)])
            tasks.get_transactions(account_ids=[str(client.account_id)], max_days=7)

            messages.success(
                self.request, f"Registry data for client {client} refreshed!"
            )

        except requests.exceptions.ConnectionError:
            messages.error(
                self.request, "Refresh failed - could not connect to registry!"
            )

        return reverse(f"{self.pattern_name}", kwargs={"uuid": client.uuid})


refresh_redirect_view = RegistryRefreshRedirectView.as_view()

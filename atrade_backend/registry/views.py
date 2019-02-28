from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core.exceptions import ImproperlyConfigured
from django.urls import reverse
from django.views.generic.base import TemplateView

from atrade_backend.clients.filters import ClientFilter, ClientFilterHelper
from atrade_backend.registry.filters import TransactionFilter


class RegistryTableView(
    LoginRequiredMixin, PermissionRequiredMixin, TemplateView
):
    permission_required = None
    template_name = "registry/records_list.html"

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


class HoldingsView(RegistryTableView):
    permission_required = "registry.view_holdings"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["table_type"] = "Holdings"
        context["html_table_view_url"] = reverse("registry:holdings_html_table")

        return context


holdings_view = HoldingsView.as_view()


class TransactionsView(RegistryTableView):
    permission_required = "registry.view_transaction"
    filterset_class = TransactionFilter

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["table_type"] = "Transactions"
        context["html_table_view_url"] = reverse("registry:transactions_html_table")

        return context


transactions_view = TransactionsView.as_view()

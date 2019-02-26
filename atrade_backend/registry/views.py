from crispy_forms.helper import FormHelper
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core.exceptions import ImproperlyConfigured
from django.views.generic.base import TemplateView

from atrade_backend.clients.filters import ClientFilter
from atrade_backend.registry.filters import TransactionFilter


class RegistryTableFilterView(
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
        Injects the client 'filter_form' into the context.

        :param kwargs: The usual keyword arguments.
        :return: Context with 'filter_form' added to it.
        """
        context = super().get_context_data(**kwargs)
        filter = self.filterset_class()

        helper = FormHelper()
        helper.html5_required = True
        helper.form_show_labels = False

        context["filter"] = filter
        context["filter_form_helper"] = helper
        return context


class HoldingsView(RegistryTableFilterView):
    permission_required = "registry.view_holdings"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["table_type"] = "Holdings"

        return context


holdings_view = HoldingsView.as_view()


class TransactionsView(RegistryTableFilterView):
    permission_required = "registry.view_transaction"
    filterset_class = TransactionFilter

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["table_type"] = "Transactions"

        context["filter"] = self.filterset_class()

        return context


transactions_view = TransactionsView.as_view()

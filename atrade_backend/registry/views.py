from crispy_forms.helper import FormHelper
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core.exceptions import ImproperlyConfigured
from django.views.generic.base import TemplateView

from atrade_backend.clients.forms import AutoFillClientSearchForm


class RegistrySearchTableView(LoginRequiredMixin, PermissionRequiredMixin, TemplateView):
    permission_required = None
    template_name = None

    def __init__(self, *args, **kwargs):
        if self.permission_required is None:
            raise ImproperlyConfigured("No permissions provided for this registry table view.")

        if self.template_name is None:
            raise ImproperlyConfigured("No template name specified for this registry table view.")

        super().__init__(*args, **kwargs)

    def get_context_data(self, **kwargs):
        """
        Injects the client 'search_form' into the context.

        :param kwargs: The usual keyword arguments.
        :return: Context with 'search_form' added to it.
        """
        context = super().get_context_data(**kwargs)
        search_form = AutoFillClientSearchForm()

        helper = FormHelper()
        helper.html5_required = True
        helper.form_show_labels = False

        context["search_form"] = search_form
        context["helper"] = helper
        return context


class HoldingsView(RegistrySearchTableView):
    permission_required = "registry.view_holdings"
    template_name = "registry/holdings.html"


holdings_view = HoldingsView.as_view()


class TransactionsView(RegistrySearchTableView):
    permission_required = "registry.view_transaction"
    template_name = "registry/transactions.html"


transactions_view = TransactionsView.as_view()

from crispy_forms.helper import FormHelper
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core.exceptions import ImproperlyConfigured
from django.views.generic.base import TemplateView

from atrade_backend.clients.forms import AutoFillClientSearchForm


class RegistryTableFilterView(LoginRequiredMixin, PermissionRequiredMixin, TemplateView):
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
        Injects the client 'filter_form' into the context.

        :param kwargs: The usual keyword arguments.
        :return: Context with 'filter_form' added to it.
        """
        context = super().get_context_data(**kwargs)
        filter_form = AutoFillClientSearchForm()

        helper = FormHelper()
        helper.html5_required = True
        helper.form_show_labels = False

        context["filter_form"] = filter_form
        context["filter_form_helper"] = helper
        return context


class HoldingsView(RegistryTableFilterView):
    permission_required = "registry.view_holdings"
    template_name = "registry/holdings.html"


holdings_view = HoldingsView.as_view()


class TransactionsView(RegistryTableFilterView):
    permission_required = "registry.view_transaction"
    template_name = "registry/transactions.html"


transactions_view = TransactionsView.as_view()

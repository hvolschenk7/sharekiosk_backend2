from crispy_forms.helper import FormHelper
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.views.generic.base import TemplateView
from django_tables2 import tables, columns

from atrade_backend.clients.forms import AutoFillClientSearchForm


class HoldingsTable(tables.Table):
    class Meta:
        attrs = {"class": "table text-nowrap"}

    account_id = columns.Column(verbose_name="Account ID")
    symbol = columns.Column()
    available = columns.Column()
    locked = columns.Column()
    balance = columns.Column()
    last_update_time = columns.DateColumn(
        verbose_name="Last Registry Change", format="D, N j, Y, G:i"
    )
    modified = columns.DateColumn(verbose_name="Last Synced", format="D, N j, Y, G:i")


class HoldingsView(LoginRequiredMixin, PermissionRequiredMixin, TemplateView):
    permission_required = "registry.view_holdings"

    template_name = "registry/holdings.html"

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


holdings_view = HoldingsView.as_view()

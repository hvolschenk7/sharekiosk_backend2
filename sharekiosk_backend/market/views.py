from dal import autocomplete
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db.models import Q

from sharekiosk_backend.market.models import Security, SecurityTradingStatus


class SecurityAutoCompleteView(
    LoginRequiredMixin, PermissionRequiredMixin, autocomplete.Select2QuerySetView
):
    """
    An instantiation of django-autocomplete-light view that performs queries based on a Security's symbol or name.
    """

    permission_required = "market.view_security"

    def get_result_value(self, result: Security):
        """Returns the Security id as the result."""
        return str(result.id)

    def get_result_label(self, result):
        return f"{result.symbol} - {result.security_desc}"

    def get_results(self, context):
        """Return data for the 'results' key of the response."""
        return [
            {
                "id": self.get_result_value(result),
                "text": self.get_result_label(result),
                "selected_text": self.get_selected_result_label(result),
            }
            for result in context["object_list"]
        ]

    def get_queryset(self):
        qs = Security.objects.filter(tradable=True).exclude(
            trading_status__status=SecurityTradingStatus.TRADING_STATUS.de_listed
        )
        if self.q:
            query = Q(symbol__icontains=self.q) | Q(security_desc__icontains=self.q)
            qs = qs.filter(query)

        return qs


security_autocomplete_view = SecurityAutoCompleteView.as_view()

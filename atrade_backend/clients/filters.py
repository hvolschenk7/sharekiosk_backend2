import django_filters
from crispy_forms.bootstrap import InlineField
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout
from dal import autocomplete
from django.urls import reverse
from django.utils.translation import ugettext_lazy as _

from atrade_backend.clients.models import CashInstruction, Client


class ClientFilter(django_filters.FilterSet):
    """
    django-autocomplete-light form that does auto-completion based on a Client's account_id or name.
    """

    account_id = django_filters.ModelChoiceFilter(
        queryset=Client.objects.all(),
        widget=autocomplete.ModelSelect2(
            attrs={"data-placeholder": _("Client name or account ID")}
        ),
    )

    class Meta:
        model = Client
        fields = ["account_id"]

    def __init__(self, *args, **kwargs):
        """
        Wait until the form is being constructed before setting the widget URL.

        Avoids referential import issues on 'reverse' method call.
        :param args: The standard form arguments.
        :param kwargs: The standard form keyword arguments.
        """
        super().__init__(*args, **kwargs)
        self.form.fields["account_id"].widget.url = reverse("clients:autocomplete")


class CashInstructionFilter(django_filters.FilterSet):
    status = django_filters.MultipleChoiceFilter(choices=CashInstruction.STATUS_CHOICES)

    class Meta:
        model = CashInstruction
        fields = ["status"]


class CashInstructionFilterHelper(FormHelper):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.form_class = "form-inline"
        self.field_template = "bootstrap4/layout/inline_field.html"

        self.layout = Layout(
            InlineField(
                "status",
                css_class="custom-select-multiple",
                # Hide multi-select box until after 'select2' formatting is applied.
                # (reduces screen flicker).
                wrapper_class="d-none",
            )
        )

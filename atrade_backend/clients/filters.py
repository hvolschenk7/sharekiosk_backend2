import django_filters
from crispy_forms.bootstrap import InlineField
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout

from atrade_backend.clients.models import CashInstruction


class CashInstructionFilter(django_filters.FilterSet):
    status = django_filters.MultipleChoiceFilter(
        choices=CashInstruction.STATUS_CHOICES,
    )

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
                wrapper_class="d-none"
            )
        )

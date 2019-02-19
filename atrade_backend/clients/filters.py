import django_filters
from crispy_forms.bootstrap import InlineField
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout

from atrade_backend.clients.models import CashInstruction


class CashInstructionFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(choices=CashInstruction.STATUS_CHOICES, empty_label="All")

    class Meta:
        model = CashInstruction
        fields = ["status"]


class CashInstructionFilterHelper(FormHelper):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.form_class = "form-inline"
        self.field_template = "bootstrap4/layout/inline_field.html"

        self.layout = Layout(InlineField("status", css_class="custom-select"))

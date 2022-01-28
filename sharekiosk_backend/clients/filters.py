import django_filters
from crispy_forms.bootstrap import InlineField
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Hidden, Div
from dal import autocomplete
from django.urls import reverse
from django.utils.translation import ugettext_lazy as _
from django.db import models
from django_filters.constants import EMPTY_VALUES

from sharekiosk_backend.clients.models import CashInstruction, Client, MarketOrder
from sharekiosk_backend.market.models import Security


class ClientFilter(django_filters.FilterSet):
    """
    django-autocomplete-light form that does auto-completion based on a Client's account_id or name.
    """

    client_uuid = django_filters.ModelChoiceFilter(
        queryset=Client.objects.all(),
        to_field_name="uuid",
        widget=autocomplete.ModelSelect2(
            attrs={"data-placeholder": _("Client name or account ID")}
        ),
    )

    class Meta:
        model = Client
        fields = ["client_uuid"]

    def __init__(self, *args, **kwargs):
        """
        Wait until the form is being constructed before setting the widget URL - avoids referential
        import issues on 'reverse' method call.

        :param args: The standard form arguments.
        :param kwargs: The standard form keyword arguments.
        """
        super().__init__(*args, **kwargs)
        self.form.fields["client_uuid"].widget.url = reverse("clients:autocomplete")

    def coerce_filter_value(self, name, value):
        """
        Can be used to retrieve a specific attribute of a model instead of the default 'pk'.
        """
        return value

    def filter_queryset(self, queryset):
        for name, value in self.form.cleaned_data.items():
            value = self.coerce_filter_value(name, value)

            if value in EMPTY_VALUES:
                continue

            queryset = self.filters[name].filter(queryset, value)

            assert isinstance(
                queryset, models.QuerySet
            ), "Expected '{}.{}' to return a QuerySet, but got a {} instead.".format(
                type(self).__name__,
                name,
                type(queryset).__name__,
            )

        return queryset


class ClientFilterHelper(FormHelper):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.html5_required = True
        self.form_show_labels = False
        self.disable_csrf = True  # Don't need CSRF protection for GET requests

        self.layout = Layout(
            Div(css_class="col-sm-0 col-lg-4"),
            InlineField("client_uuid", wrapper_class="col-sm-12 col-lg-8"),
            # Add hidden inputs that will be used to preserve table sort order and pagination
            Hidden(id="sort", name="sort", value="{{ request.GET.sort }}"),
            Hidden(id="page", name="page", value="{{ request.GET.page }}"),
        )


class CashInstructionFilter(ClientFilter):
    status = django_filters.MultipleChoiceFilter(
        choices=sorted(CashInstruction.STATUS_CHOICES, key=lambda tup: tup[1].lower())
    )

    class Meta:
        model = CashInstruction
        fields = ["status", "client_uuid"]


class CashInstructionFilterHelper(ClientFilterHelper):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.form_class = "form-inline"
        self.field_template = "bootstrap4/layout/inline_field.html"

        self.layout = Layout(
            # Add hidden inputs that will be used to preserve table sort order and pagination
            Hidden(id="sort", name="sort", value="{{ request.GET.sort }}"),
            Hidden(id="page", name="page", value="{{ request.GET.page }}"),
            InlineField(
                "status",
                css_class="custom-select-multiple",
                # d-none: hide multi-select box until after 'select2' formatting is applied.
                # (reduces screen flicker).
                wrapper_class="d-none col-sm-0 col-md-6",
            ),
            InlineField("client_uuid", wrapper_class="d-none col-sm-12 col-md-6 mb-3"),
        )


class MarketOrderFilter(ClientFilter):
    status = django_filters.MultipleChoiceFilter(
        choices=sorted(MarketOrder.STATUS_CHOICES, key=lambda tup: tup[1].lower())
    )

    security = django_filters.MultipleChoiceFilter(
        choices=tuple(Security.objects.all().values_list('id', 'name').order_by('name'))
    )
    #Retrieve the security objects from the Security Model and order by name

    class Meta:
        model = MarketOrder
        fields = ["status", "client_uuid", "security"]


class MarketOrderFilterHelper(ClientFilterHelper):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.form_class = "form-inline"
        self.field_template = "bootstrap4/layout/inline_field.html"

        self.layout = Layout(
            # Add hidden inputs that will be used to preserve table sort order and pagination
            Hidden(id="sort", name="sort", value="{{ request.GET.sort }}"),
            Hidden(id="page", name="page", value="{{ request.GET.page }}"),
            InlineField(
                "status",
                css_class="custom-select-multiple",
                # d-none: hide multi-select box until after 'select2' formatting is applied.
                # (reduces screen flicker).
                wrapper_class="d-none col-sm-0 col-md-6",
            ),
            InlineField("client_uuid", wrapper_class="d-none col-sm-12 col-md-6 mb-3"),
            InlineField(
                "security",
                css_class="custom-select-multiple_",
                # d-none: hide multi-select box until after 'select2' formatting is applied.
                # (reduces screen flicker).
                wrapper_class="d-none col-sm-0 col-md-6",
            ),
        )

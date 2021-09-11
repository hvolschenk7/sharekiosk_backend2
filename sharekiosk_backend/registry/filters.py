import collections

from crispy_forms.bootstrap import InlineField
from crispy_forms.layout import Layout, Hidden
from django_filters import DateTimeFromToRangeFilter
from django_filters.constants import EMPTY_VALUES
from django_filters.widgets import RangeWidget
from django.db import models

from sharekiosk_backend.clients.filters import ClientFilter, ClientFilterHelper
from sharekiosk_backend.registry.models import Transaction


class RegistryFilter(ClientFilter):
    def coerce_filter_value(self, name, value):
        if name == "client_uuid" and value not in EMPTY_VALUES:
            return value.account_id

        return super().coerce_filter_value(name, value)


class TransactionFilter(ClientFilter):
    date = DateTimeFromToRangeFilter(
        widget=RangeWidget(attrs={"placeholder": "YYYY/MM/DD H:MM"})
    )

    def coerce_filter_value(self, name, value):
        if name == "client_uuid" and value not in EMPTY_VALUES:
            return value.account_id

        return super().coerce_filter_value(name, value)

    def get_form_class(self):
        fields = {}
        date_labels = ["From date", "To date"]

        for name, filter_ in self.filters.items():
            if name == "date":
                for widget_no in range(
                    2
                ):  # DateTimeFromToRangeFilter provides two fields for the min and max values
                    field = filter_.field.fields[widget_no]
                    field.label = date_labels[widget_no]
                    fields[f"{name}_{filter_.field.widget.suffixes[widget_no]}"] = field
            else:
                fields[name] = filter_.field

        return type(str("%sForm" % type(self).__name__), (self._meta.form,), fields)

    def filter_queryset(self, queryset):
        uuid = self.form.cleaned_data.get("client_uuid", None)
        if uuid is not None:
            queryset = self.filters["client_uuid"].filter(
                queryset, self.form.cleaned_data["client_uuid"].account_id
            )

        assert isinstance(
            queryset, models.QuerySet
        ), "Expected '{}.{}' to return a QuerySet, but got a {} instead.".format(
            type(self).__name__,
            "account_id",
            type(queryset).__name__,
        )

        DateRange = collections.namedtuple("DateRange", ["start", "stop"])

        date_range = DateRange(
            self.form.cleaned_data["date_min"], self.form.cleaned_data["date_max"]
        )

        if date_range.start is not None or date_range.stop is not None:
            queryset = self.filters["date"].filter(queryset, date_range)

            assert isinstance(
                queryset, models.QuerySet
            ), "Expected '{}.{}' to return a QuerySet, but got a {} instead.".format(
                type(self).__name__,
                "date",
                type(queryset).__name__,
            )

        return queryset

    class Meta:
        model = Transaction
        fields = ["date"]


class TransactionFilterHelper(ClientFilterHelper):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.form_class = "form-inline"
        self.field_template = "bootstrap4/layout/inline_field.html"

        self.layout = Layout(
            # Add hidden inputs that will be used to preserve table sort order and pagination
            Hidden(id="sort", name="sort", value="{{ request.GET.sort }}"),
            Hidden(id="page", name="page", value="{{ request.GET.page }}"),
            InlineField(
                "date_min",
                data_provide="datepicker",
                wrapper_class="col-sm-0 col-md-3 col-lg-2 mb-3",
            ),
            InlineField(
                "date_max",
                data_provide="datepicker",
                wrapper_class="col-sm-0 col-md-3 col-lg-2 mb-3",
            ),
            InlineField(
                "client_uuid", wrapper_class="d-none col-sm-12 col-md-6 col-lg-8 mb-3"
            ),
        )

class EncumbranceFilter(ClientFilter):
    def coerce_filter_value(self, name, value):
        if name == "client_uuid" and value not in EMPTY_VALUES:
            return value.account_id

        return super().coerce_filter_value(name, value)

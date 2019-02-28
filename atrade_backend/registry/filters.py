import collections
from django_filters import DateTimeFromToRangeFilter
from django_filters.constants import EMPTY_VALUES
from django_filters.widgets import RangeWidget
from django.db import models

from atrade_backend.clients.filters import ClientFilter
from atrade_backend.registry.models import Transaction


class HoldingsFilter(ClientFilter):

    def coerce_filter_value(self, name, value):
        if name == "client_uuid" and value not in EMPTY_VALUES:
            return value.account_id

        return super().coerce_filter_value(name, value)


class TransactionFilter(ClientFilter):
    date = DateTimeFromToRangeFilter(
        widget=RangeWidget(attrs={'placeholder': 'YYYY/MM/DD H:MM'})
    )

    def coerce_filter_value(self, name, value):
        if name == "client_uuid" and value not in EMPTY_VALUES:
            return value.account_id

        return super().coerce_filter_value(name, value)

    def get_form_class(self):
        fields = {}
        for name, filter_ in self.filters.items():
            if name == "date":
                for widget in range(2):
                    fields[f"{name}_{filter_.field.widget.suffixes[widget]}"] = filter_.field.fields[widget]
            else:
                fields[name] = filter_.field

        return type(str('%sForm' % self.__class__.__name__),
                    (self._meta.form,), fields)

    def filter_queryset(self, queryset):
        uuid = self.form.cleaned_data.get("client_uuid", None)
        if uuid is not None:
            queryset = self.filters["client_uuid"].filter(queryset, self.form.cleaned_data["client_uuid"].account_id)

        assert isinstance(queryset, models.QuerySet), \
            "Expected '%s.%s' to return a QuerySet, but got a %s instead." \
            % (type(self).__name__, "account_id", type(queryset).__name__)

        DateRange = collections.namedtuple("DateRange", ["start", "stop"])

        date_range = DateRange(self.form.cleaned_data["date_min"], self.form.cleaned_data["date_max"])

        if date_range.start is not None or date_range.stop is not None:
            queryset = self.filters["date"].filter(queryset, date_range)

            assert isinstance(queryset, models.QuerySet), \
                "Expected '%s.%s' to return a QuerySet, but got a %s instead." \
                % (type(self).__name__, "date", type(queryset).__name__)

        return queryset

    class Meta:
        model = Transaction
        fields = ["date"]

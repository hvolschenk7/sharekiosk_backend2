import django_filters
from crispy_forms.bootstrap import InlineField
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Hidden, Div
from dal import autocomplete
from django.urls import reverse
from django.utils.translation import ugettext_lazy as _
from django.db import models
from django_filters.constants import EMPTY_VALUES

from sharekiosk_backend.encumbrances.models import Encumbrance


class EncumbranceFilter(django_filters.FilterSet):
    """
    django-autocomplete-light form that does auto-completion based on a Client's ID.
    """

    account = django_filters.ModelChoiceFilter(
        queryset=Encumbrance.objects.all(),
        to_field_name="account",
        widget=autocomplete.ModelSelect2(
            attrs={"data-placeholder": _("ClientID")}
        ),
    )

    class Meta:
        model = Encumbrance
        fields = ["account"]

    def __init__(self, *args, **kwargs):
        """
        Wait until the form is being constructed before setting the widget URL - avoids referential
        import issues on 'reverse' method call.

        :param args: The standard form arguments.
        :param kwargs: The standard form keyword arguments.
        """
        super().__init__(*args, **kwargs)
        self.form.fields["account"].widget.url = reverse("encumbrance:autocomplete")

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


class EncumbranceFilterHelper(FormHelper):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.html5_required = True
        self.form_show_labels = False
        self.disable_csrf = True

        self.layout = Layout(
            Div(css_class="col-sm-0 col-lg-4"),
            InlineField("account", wrapper_class="col-sm-12 col-lg-8"),
            # Add hidden inputs that will be used to preserve table sort order and pagination
            Hidden(id="sort", name="sort", value="{{ request.GET.sort }}"),
            Hidden(id="page", name="page", value="{{ request.GET.page }}"),
        )



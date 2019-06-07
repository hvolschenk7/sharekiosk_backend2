from datetime import timedelta

from chartjs.views.base import JSONResponseMixin
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core.validators import EMPTY_VALUES
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.functional import cached_property
from django.views.generic import TemplateView
from django.db.models.functions import TruncWeek
from django.views.generic.base import ContextMixin, View

from ..clients.models import Client, ClientGroup


class SimpleChartView(JSONResponseMixin, ContextMixin, View):
    """
    Based on django-chartjs BaseLineChartView. Excludes color styling which will be done in Javascript instead.
    """

    class Meta:
        abstract = True

    providers = {}

    def get(self, request, *args, **kwargs):
        context = self.get_context_data(**kwargs)
        return self.render_to_response(context)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({"datasets": self.get_datasets(), "labels": self.get_labels()})
        return context

    def get_datasets(self):
        datasets = []
        data = self.get_data()
        providers = self.get_providers()
        num = len(providers)
        for i, entry in enumerate(data):
            dataset = {"data": entry}
            if i < num:
                dataset["label"] = providers[i]  # series labels for Chart.js
                dataset["name"] = providers[i]  # HighCharts may need this
            datasets.append(dataset)
        return datasets

    def get_labels(self,):
        raise NotImplementedError(  # pragma: no cover
            "Method not implemented to retrieve chart labels list. "
            '(i.e: ["January", ...])'
        )

    def get_data(self):
        raise NotImplementedError(  # pragma: no cover
            "Method not implemented to retrieve chart data. "
            "(i.e: [[25, 34, 0, 1, 50], ...])."
        )

    def get_providers(self):
        return []


class OverviewView(LoginRequiredMixin, PermissionRequiredMixin, TemplateView):
    """
    Dashboard containing an overview of various charts and statistics.
    """

    permission_required = "brokers.view_broker"
    template_name = "dashboards/overview.html"


dashboard_overview_view = OverviewView.as_view()


class StatsView(LoginRequiredMixin, PermissionRequiredMixin, SimpleChartView):
    """
    Show statistics using a 'statcard' from the Bootstrap 'dashboard' theme. Typically contains a counter, percentage
    change indicator, and a small graph at the bottom.

    Subclasses should only need to set the 'model' attribute in Meta to specify the database objects to be queried,
    and the 'date_field_name' (which should be some sort of DateField that can be used to select instances by date).
    """

    class Meta:
        abstract = True
        model = None  # The model that will be queried.
        date_field_name = None

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._start_date = None
        self.__start_date_set = False
        self._previous_period_start_date = None
        self.__previous_period_start_date_set = False

        model_name = self.Meta.model.__name__.lower()
        if self.permission_required in EMPTY_VALUES:
            self.permission_required = f"{model_name}.view_{model_name}"

    @property
    def start_date(self):
        return self._start_date

    @start_date.setter
    def start_date(self, date):
        """
        Dont' allow the start_date to be changed once it is set. Assumes that start_date will be constant for the
        duration of the request so that we can safely cache various database queries.

        :param date: The date to set start date to.
        :return:
        """
        if self.__start_date_set is False:
            self._start_date = date
            self.__start_date_set = True
        else:
            raise Exception("Cannot change start date once it has been set!")

    @property
    def previous_period_start_date(self):
        return self._previous_period_start_date

    @previous_period_start_date.setter
    def previous_period_start_date(self, date):
        """
        Dont' allow the start_date to be changed once it is set. Assumes that start_date will be constant for the
        duration of the request so that we can safely cache various database queries.

        :param date: The date to set start date to.
        :return:
        """
        if self.__previous_period_start_date_set is False:
            self._previous_period_start_date = date
            self.__previous_period_start_date_set = True
        else:
            raise Exception(
                "Cannot change previous period start date once it has been set!"
            )

    @cached_property
    def count_all(self):
        """
        Count all objects.

        :return: A full count of all of the objects that exist for this type of model.
        """
        return self.Meta.model.objects.count()

    @cached_property
    def count_before_period(self):
        """
        Count objects that pre-date the given period.

        :return: Number of objects for which date_field_name < start_date.
        """
        return self.Meta.model.objects.filter(
            **{f"{self.Meta.date_field_name}__lt": self.start_date}
        ).count()

    @cached_property
    def count_period(self):
        """
        Count the number of objects after the given period.

        :return: Number of objects for which date_field_name > start_date.
        """
        return self.Meta.model.objects.filter(
            **{f"{self.Meta.date_field_name}__gt": self.start_date}
        ).count()

    @cached_property
    def count_previous_period(self):
        """
        Count the number of objects that fell in the previous period.

        :return: Number of objects for which date field was in the prior period.
        """
        return self.Meta.model.objects.filter(
            **{
                f"{self.Meta.date_field_name}__range": (
                    self.previous_period_start_date,
                    self.start_date,
                )
            }
        ).count()

    @cached_property
    def change_percentage(self):
        """
        Calculate change percentage for the period.

        :return: If doing a comparison: the percentage change since the previous period, otherwise the percentage
                 change relative to all objects.
        """
        if self.previous_period_start_date is not None:
            numerator = self.count_period
            divider = self.count_previous_period
        else:
            numerator = self.count_period
            divider = self.count_all - self.count_period

        divider = max(divider, 1)
        return (numerator / divider) * 100

    @cached_property
    def data(self):
        """
        Get the data for the chart.

        :return: If doing a comparison: the number of objects for which date_field_name fell within the period, grouped
                 by week. Otherwise the cumulative increase in the number of objects during the period.
        """
        data = (
            self.Meta.model.objects.filter(
                **{f"{self.Meta.date_field_name}__gte": self.start_date}
            )
            .annotate(
                week=TruncWeek("start")
            )  # Truncate to week and add to select list
            .values("week")  # Group by week
            .annotate(num=Count("id"))  # Select the count of the grouping
            .order_by()
        ).order_by("week")

        chart_data = [item["num"] for item in data]
        if self.previous_period_start_date is None and len(chart_data) > 0:
            # Show aggregate values
            chart_data[0] += self.count_before_period
            for i in range(1, len(chart_data)):
                chart_data[i] += chart_data[i - 1]

        return chart_data

    def get_data(self):
        return [self.data]

    def get_labels(self):
        """
        Generate some default labels for the chart. Defaults to just showing the index numbers.

        :return: A list of label names.
        """
        return [i for i in range(len(self.data))]

    def get_context_data(self, **kwargs):
        """
        Populate the context with everything needed to render the statcard.

        :param kwargs: Parametrs passed in with the request.
        :return: A fully populated context that can be accessed in the template.
        """
        self.extra_context = {}

        if kwargs.get("compare", None) is not None:
            self.extra_context["count"] = self.count_period
            self.extra_context["change"] = self.change_percentage
        else:
            self.extra_context["count"] = self.count_all
            self.extra_context["change"] = self.change_percentage

        context = super().get_context_data(**kwargs)
        return context

    def get_providers(self):
        return [str(self.Meta.model._meta.verbose_name.title()).capitalize()]

    def get(self, request, *args, **kwargs):
        today = timezone.now().date()
        self.start_date = today - timedelta(days=kwargs["period_days"])
        if kwargs.get("compare", None) is not None:
            self.previous_period_start_date = today - timedelta(
                days=2 * kwargs["period_days"]
            )

        return super().get(self, request, *args, **kwargs)


class ClientStatsView(StatsView):

    permission_required = "brokers.view_broker"

    class Meta:
        model = Client
        date_field_name = "start"


client_stats_view = ClientStatsView.as_view()


class FicaComplianceChartView(
    LoginRequiredMixin, PermissionRequiredMixin, SimpleChartView
):
    permission_required = "brokers.view_broker"

    @cached_property
    def data(self):

        compliant = Client.objects.filter(
            Q(juristic_person_individual__fica_compliant=True)
            | Q(juristic_person_company__fica_compliant=True)
            | Q(juristic_person_trust__fica_compliant=True)
        ).count()

        return [compliant, Client.objects.count() - compliant]

    def get_providers(self):
        return ["FICA"]

    def get_labels(self):
        return ["Compliant", "Non-Compliant"]

    def get_data(self):
        return [list(self.data)]


fica_chart_view = FicaComplianceChartView.as_view()


class ClientGroupChartView(
    LoginRequiredMixin, PermissionRequiredMixin, SimpleChartView
):
    permission_required = "brokers.view_broker"

    @cached_property
    def data(self):

        groups = (
            Client.objects.values("client_group")
            .order_by("client_group")
            .annotate(num=Count("client_group"))
        )
        return groups

    def get_providers(self):
        return ["Client groups"]

    def get_labels(self):
        groups = ClientGroup.objects.filter(
            id__in=[item["client_group"] for item in self.data]
        )
        return [item.name for item in groups.iterator()]

    def get_data(self):
        return [[item["num"] for item in self.data.iterator()]]


client_group_chart_view = ClientGroupChartView.as_view()

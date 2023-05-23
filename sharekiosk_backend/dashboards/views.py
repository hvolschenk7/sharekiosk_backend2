from datetime import timedelta
from decimal import Decimal
import abc
from statistics import median, StatisticsError

from chartjs.views.base import JSONResponseMixin
from django.contrib.humanize.templatetags.humanize import intcomma
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core.validators import EMPTY_VALUES
from django.db.models import Count, Q, Sum
from django.http import HttpResponseRedirect, HttpResponse
from django.utils import timezone
from django.utils.functional import cached_property
from django.urls import reverse
from django.views.generic import TemplateView
from django.db.models.functions import TruncWeek
from django.views.generic.base import ContextMixin, View

from sharekiosk_backend.core import utils
from sharekiosk_backend.market.models_import_conflicts import ExecutionReport, Fee
from sharekiosk_backend.registry.models import Transaction
from ..clients.models import Client, ClientGroup


class SimpleChartView(JSONResponseMixin, ContextMixin, View, abc.ABC):
    """
    Based on django-chartjs BaseLineChartView. Excludes color styling which will be done in Javascript instead.
    """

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

    @abc.abstractmethod
    def get_labels(
        self,
    ):
        """Generate the list of labels to be used in the chart"""

    @abc.abstractmethod
    def get_data(self):
        """Get the chart data"""

    def get_providers(self):
        """Get the name of the data provider (usually just the model name)"""
        return [str(self.Meta.model._meta.verbose_name.title()).capitalize()]


class OverviewView(LoginRequiredMixin, PermissionRequiredMixin, TemplateView):
    """
    Dashboard containing an overview of various charts and statistics.
    """

    permission_required = ("brokers.view_broker",)
    template_name = "dashboards/overview.html"

    def get(self, request, *args, **kwargs):
        if not self.request.user.has_perm("users.view_dashboard_link"):
            return HttpResponseRedirect(reverse('clients:list'))
        return super().get(request, *args, **kwargs)

dashboard_overview_view = OverviewView.as_view()


class StatsView(LoginRequiredMixin, PermissionRequiredMixin, SimpleChartView, abc.ABC):
    """
    Show statistics using a 'statcard' from the Bootstrap 'dashboard' theme. Typically contains a counter, percentage
    change indicator, and a small graph at the bottom.

    Subclasses should only need to set the 'model' attribute in Meta to specify the database objects to be queried,
    and the 'date_field_name' (which should be some sort of DateField that can be used to select instances by date).
    """

    class Meta:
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


class SimpleTotalsView(
    LoginRequiredMixin,
    PermissionRequiredMixin,
    JSONResponseMixin,
    ContextMixin,
    View,
    abc.ABC,
):
    @abc.abstractmethod
    def get_data(self):
        """Retrieve the total value to be rendered"""

    def get(self, request, *args, **kwargs):
        context = self.get_context_data(**kwargs)
        return self.render_to_response(context)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        total, change = self.get_data(**kwargs)

        context.update({"total": total, "change": change})
        return context

    def get_change_percentage(self, current_value, prev_value):
        if prev_value == 0:
            # Nothing to compare against
            return None

        return utils.round_decimal(Decimal(((current_value / prev_value) - 1) * 100))


class NumTradesView(SimpleTotalsView):

    permission_required = "brokers.view_broker"

    def _get_num_trades_for_period(self, start_date, end_date):

        return ExecutionReport.objects.cleared(start=start_date, end=end_date).count()

    def get_data(self, **kwargs):
        period_end = timezone.now()
        period_start = period_end - timedelta(days=kwargs["period_days"])

        change = None
        num_trades = self._get_num_trades_for_period(period_start, period_end)

        if kwargs.get("compare", None) is not None:
            previous_period_start = period_end - timedelta(
                days=2 * kwargs["period_days"]
            )

            prev_num_trades = self._get_num_trades_for_period(
                previous_period_start, period_start
            )
            change = self.get_change_percentage(num_trades, prev_num_trades)

        return intcomma(num_trades), change


num_trades_view = NumTradesView.as_view()


class TradeValueView(SimpleTotalsView):

    permission_required = "brokers.view_broker"

    def _get_trade_value_for_period(self, start_date, end_date):

        trades = ExecutionReport.objects.values_list(
            "last_price", "last_quantity"
        ).cleared(start=start_date, end=end_date)

        return sum(trade[0] * trade[1] / 100 for trade in trades) or Decimal(0.00)

    def get_data(self, **kwargs):
        period_end = timezone.now()
        period_start = period_end - timedelta(days=kwargs["period_days"])

        change = None

        trade_value = self._get_trade_value_for_period(period_start, period_end)

        if kwargs.get("compare", None) is not None:
            previous_period_start = period_end - timedelta(
                days=2 * kwargs["period_days"]
            )

            prev_trade_value = self._get_trade_value_for_period(
                previous_period_start, period_start
            )
            change = self.get_change_percentage(trade_value, prev_trade_value)

        return f"R {intcomma(utils.round_decimal(trade_value))}", change


trade_value_view = TradeValueView.as_view()


class AvgTradeValueView(SimpleTotalsView):

    permission_required = "brokers.view_broker"

    def _get_avg_trade_value_for_period(self, start_date, end_date):

        trades = ExecutionReport.objects.values_list(
            "last_price", "last_quantity"
        ).cleared(start=start_date, end=end_date)

        trade_values = [trade[0] * trade[1] / 100 for trade in trades]

        if len(trade_values) == 0:
            return Decimal(0.00)

        return sum(trade_values) / Decimal(len(trade_values))

    def get_data(self, **kwargs):
        period_end = timezone.now()
        period_start = period_end - timedelta(days=kwargs["period_days"])

        change = None

        avg_trade_value = self._get_avg_trade_value_for_period(period_start, period_end)

        if kwargs.get("compare", None) is not None:
            previous_period_start = period_end - timedelta(
                days=2 * kwargs["period_days"]
            )

            prev_avg_trade_value = self._get_avg_trade_value_for_period(
                previous_period_start, period_start
            )
            change = self.get_change_percentage(avg_trade_value, prev_avg_trade_value)

        return f"R {intcomma(utils.round_decimal(avg_trade_value))}", change


avg_trade_value_view = AvgTradeValueView.as_view()


class MedianTradeValueView(SimpleTotalsView):

    permission_required = "brokers.view_broker"

    def _get_median_trade_value_for_period(self, start_date, end_date):

        trades = ExecutionReport.objects.values_list(
            "last_price", "last_quantity"
        ).cleared(start=start_date, end=end_date)

        try:
            return median(trade[0] * trade[1] / 100 for trade in trades)
        except StatisticsError:
            # No trades available
            return Decimal(0.00)

    def get_data(self, **kwargs):
        period_end = timezone.now()
        period_start = period_end - timedelta(days=kwargs["period_days"])

        change = None

        median_trade_value = self._get_median_trade_value_for_period(
            period_start, period_end
        )

        if kwargs.get("compare", None) is not None:
            previous_period_start = period_end - timedelta(
                days=2 * kwargs["period_days"]
            )

            prev_median_trade_value = self._get_median_trade_value_for_period(
                previous_period_start, period_start
            )
            change = self.get_change_percentage(
                median_trade_value, prev_median_trade_value
            )

        return f"R {intcomma(utils.round_decimal(median_trade_value))}", change


median_trade_value_view = MedianTradeValueView.as_view()


class CommissionView(SimpleTotalsView):

    permission_required = "brokers.view_broker"

    def _get_commission_for_period(self, start_date, end_date):

        trades = ExecutionReport.objects.values_list("id", flat=True).cleared(
            start=start_date, end=end_date
        )

        commission = Decimal(0.00)

        if len(trades) > 0:
            commission = Fee.objects.filter(
                execution_report_id__in=trades, type=Fee.TYPE_CHOICES.brokerage
            ).aggregate(Sum("amount"))["amount__sum"] or Decimal(0.00)

        return commission

    def get_data(self, **kwargs):
        period_end = timezone.now()
        period_start = period_end - timedelta(days=kwargs["period_days"])

        change = None

        commission = self._get_commission_for_period(period_start, period_end)

        if kwargs.get("compare", None) is not None:
            previous_period_start = period_end - timedelta(
                days=2 * kwargs["period_days"]
            )

            prev_commission = self._get_commission_for_period(
                previous_period_start, period_start
            )
            change = self.get_change_percentage(commission, prev_commission)

        return f"R {intcomma(utils.round_decimal(commission))}", change


commission_view = CommissionView.as_view()


class AvgCommissionView(SimpleTotalsView):

    permission_required = "brokers.view_broker"

    def _get_avg_commission_for_period(self, start_date, end_date):

        trades = ExecutionReport.objects.values_list(
            "id", "last_price", "last_quantity"
        ).cleared(start=start_date, end=end_date)

        trade_values = {trade[0]: trade[1] * trade[2] / 100 for trade in trades}

        commissions = Fee.objects.values_list("execution_report_id", "amount").filter(
            execution_report_id__in=(report_id for report_id in trade_values.keys()),
            type=Fee.TYPE_CHOICES.brokerage,
        )

        commission_percs = [
            commission[1] / trade_values[commission[0]] for commission in commissions
        ]

        if len(commission_percs) == 0:
            return Decimal(0.00)

        return sum(commission_percs) / Decimal(len(commission_percs)) * 100

    def get_data(self, **kwargs):
        period_end = timezone.now()
        period_start = period_end - timedelta(days=kwargs["period_days"])

        change = None

        avg_commission = self._get_avg_commission_for_period(period_start, period_end)

        if kwargs.get("compare", None) is not None:
            previous_period_start = period_end - timedelta(
                days=2 * kwargs["period_days"]
            )
            prev_avg_commission = self._get_avg_commission_for_period(
                previous_period_start, period_start
            )

            change = self.get_change_percentage(avg_commission, prev_avg_commission)

        return f"{intcomma(utils.round_decimal(Decimal(avg_commission)))}%", change


avg_commission_view = AvgCommissionView.as_view()


class EffectiveCommissionView(SimpleTotalsView):

    permission_required = "brokers.view_broker"

    def _get_effective_commission_for_period(self, start_date, end_date):

        trades = ExecutionReport.objects.values_list(
            "id", "last_price", "last_quantity"
        ).cleared(start=start_date, end=end_date)

        report_ids = []
        trade_totals = Decimal(0.00)

        for trade in trades:
            report_ids.append(trade[0])
            trade_totals += trade[1] * trade[2] / 100

        if trade_totals == Decimal(0.00):
            # No trades so far
            return trade_totals

        commission_totals = Fee.objects.filter(
            execution_report_id__in=report_ids, type=Fee.TYPE_CHOICES.brokerage
        ).aggregate(Sum("amount"))["amount__sum"] or Decimal(0.00)

        return commission_totals / trade_totals * 100

    def get_data(self, **kwargs):
        period_end = timezone.now()
        period_start = period_end - timedelta(days=kwargs["period_days"])

        change = None

        avg_commission = self._get_effective_commission_for_period(
            period_start, period_end
        )

        if kwargs.get("compare", None) is not None:
            previous_period_start = period_end - timedelta(
                days=2 * kwargs["period_days"]
            )
            prev_avg_commission = self._get_effective_commission_for_period(
                previous_period_start, period_start
            )

            change = utils.round_decimal(avg_commission - prev_avg_commission)

        return f"{intcomma(utils.round_decimal(Decimal(avg_commission)))}%", change


eff_commission_view = EffectiveCommissionView.as_view()


class CashMovementView(SimpleTotalsView, abc.ABC):
    @abc.abstractmethod
    def get_transaction_type_filter(self):
        pass

    def _get_cash_movement_for_period(self, start_date, end_date):
        return Transaction.objects.filter(
            date__range=(start_date, end_date), type=self.get_transaction_type_filter()
        ).aggregate(Sum("amount"))["amount__sum"] or Decimal(0.00)

    def get_data(self, **kwargs):
        # TODO: Optimize: this query will be painfully slow as it has to read each database entry sequentially.
        period_end = timezone.now()
        period_start = period_end - timedelta(days=kwargs["period_days"])

        change = None

        total = self._get_cash_movement_for_period(period_start, period_end)

        if kwargs.get("compare", None) is not None:
            previous_period_start = period_end - timedelta(
                days=2 * kwargs["period_days"]
            )

            prev_total = self._get_cash_movement_for_period(
                previous_period_start, period_start
            )
            change = self.get_change_percentage(total, prev_total)

        return f"R {intcomma(abs(utils.round_decimal(total)))}", change


class DepositsView(CashMovementView):

    permission_required = "brokers.view_broker"

    def get_transaction_type_filter(self):
        return Transaction.TYPE_CHOICES.deposit


deposits_view = DepositsView.as_view()


class WithdrawalsView(CashMovementView):

    permission_required = "brokers.view_broker"

    def get_transaction_type_filter(self):
        return Transaction.TYPE_CHOICES.withdrawal


withdrawals_view = WithdrawalsView.as_view()

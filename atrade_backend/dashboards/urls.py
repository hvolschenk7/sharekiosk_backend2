from django.urls import path

from . import views

app_name = "dashboards"

urlpatterns = [
    path("", view=views.dashboard_overview_view, name="overview"),
    path(
        "client_stats/<int:period_days>/<str:compare>/",
        view=views.client_stats_view,
        name="client_stats_compare",
    ),
    path(
        "client_stats/<int:period_days>/",
        view=views.client_stats_view,
        name="client_stats",
    ),
    path("fica_chart/", view=views.fica_chart_view, name="fica_chart"),
    path(
        "client_group_chart/",
        view=views.client_group_chart_view,
        name="client_group_chart",
    ),
    path(
        "num_trades/<int:period_days>/<str:compare>/",
        view=views.num_trades_view,
        name="num_trades",
    ),
    path(
        "trade_value/<int:period_days>/<str:compare>/",
        view=views.trade_value_view,
        name="trade_value",
    ),
    path(
        "avg_trade_value/<int:period_days>/<str:compare>/",
        view=views.avg_trade_value_view,
        name="avg_trade_value",
    ),
    path(
        "median_trade_value/<int:period_days>/<str:compare>/",
        view=views.median_trade_value_view,
        name="median_trade_value",
    ),
    path(
        "commission/<int:period_days>/<str:compare>/",
        view=views.commission_view,
        name="commission",
    ),
    path(
        "avg_commission/<int:period_days>/<str:compare>/",
        view=views.avg_commission_view,
        name="avg_commission",
    ),
    path(
        "eff_commission/<int:period_days>/<str:compare>/",
        view=views.eff_commission_view,
        name="eff_commission",
    ),
    path(
        "deposits/<int:period_days>/<str:compare>/",
        view=views.deposits_view,
        name="deposits",
    ),
    path(
        "withdrawals/<int:period_days>/<str:compare>/",
        view=views.withdrawals_view,
        name="withdrawals",
    ),
]

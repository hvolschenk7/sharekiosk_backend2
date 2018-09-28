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
]

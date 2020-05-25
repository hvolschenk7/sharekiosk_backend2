from django.urls import path

from sharekiosk_backend.market import views
from .api import views as api_views

app_name = "market"

urlpatterns = [
    # APIs
    path(
        "api/v2/securities/",
        view=api_views.security_list_view_v2,
        name="security_list_view_v2",
    ),
    path(
        "api/v2/market_data/<str:security_id>/",
        view=api_views.market_data_list_view_v2,
        name="market_data_list_view_v2",
    ),
    path(
        "api/v2/overview/<str:security_id>/",
        view=api_views.security_overview_view_v2,
        name="security_overview_view_v2",
    ),
    path(
        "api/v2/mds_connection_status/",
        view=api_views.market_data_connection_status_view_v2,
        name="mds_connection_status_api_v2",
    ),
    path(
        "api/v2/oms_connection_status/",
        view=api_views.order_management_connection_status_view_v2,
        name="oms_connection_status_api_v2",
    ),
    path(
        "api/v2/status/",
        view=api_views.market_status_view_v2,
        name="market_status_api_v2",
    ),
    # Views
    path("autocomplete/", view=views.security_autocomplete_view, name="autocomplete"),
]

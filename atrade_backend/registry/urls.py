from django.urls import path

from . import views
from .api import views as api_views
from . import html_views as html_views

app_name = "registry"

urlpatterns = [
    # APIs
    path(
        "api/v1/holdings/<str:account_id>/",
        view=api_views.holdings_view_v1,
        name="holdings_api_v1",
    ),
    path(
        "api/v2/holdings/<str:account_id>/",
        view=api_views.holdings_view_v2,
        name="holdings_api_v2",
    ),
    path(
        "api/v1/holdings_detail/",
        view=api_views.holdings_detail_view_v1,
        name="holdings_detail_api_v1",
    ),
    path(
        "api/v1/transactions/<str:account_id>/",
        view=api_views.transactions_view_v1,
        name="transactions_api_v1",
    ),
    path(
        "api/v1/connection_status/",
        view=api_views.connection_status_view_v1,
        name="connection_status_api_v1",
    ),
    # Views
    path("holdings/", view=views.holdings_list_view, name="holdings"),
    path("transactions/", view=views.transactions_list_view, name="transactions"),
    path(
        "sync/<uuid:uuid>/<str:view_name>/",
        view=views.refresh_redirect_view,
        name="refresh_holdings",
    ),
    # Rendered HTML fragments
    path(
        "html/holdings/table/",
        view=html_views.holdings_html_table_view,
        name="holdings_html_table",
    ),
    path(
        "html/transactions/table/",
        view=html_views.transactions_html_table_view,
        name="transactions_html_table",
    ),
]

from django.urls import path

from . import views
from .api import views as api_views
from . import html_views as html_views

app_name = "registry"

urlpatterns = [
    # APIs
    path(
        "api/v2/accounts/<str:account_id>/",
        view=api_views.accounts_view_v2,
        name="accounts_api_v2",
    ),
    path(
        "api/v2/account_detail/",
        view=api_views.account_detail_view_v2,
        name="account_detail_api_v2",
    ),
    path(
        "api/v2/transactions/<str:account_id>/",
        view=api_views.transactions_view_v2,
        name="transactions_api_v2",
    ),
    path(
        "api/v2/connection_status/",
        view=api_views.connection_status_view_v2,
        name="connection_status_api_v2",
    ),
    # Views
    path("accounts/", view=views.account_list_view, name="accounts"),
    path("positions/", view=views.position_list_view, name="positions"),
    path("transactions/", view=views.transactions_list_view, name="transactions"),
    path("encumbrances/", view=views.encumbrances_list_view, name="encumbrances"),
    path(
        "sync/<uuid:uuid>/<str:view_name>/",
        view=views.refresh_redirect_view,
        name="refresh_holdings",
    ),
    # Rendered HTML fragments
    path(
        "html/accounts/table/",
        view=html_views.account_html_table_view,
        name="account_html_table",
    ),
    path(
        "html/positions/table/",
        view=html_views.position_html_table_view,
        name="position_html_table",
    ),
    path(
        "html/transactions/table/",
        view=html_views.transactions_html_table_view,
        name="transactions_html_table",
    ),
    path(
        "html/encumbrances/table/",
        view=html_views.encumbrances_html_table_view,
        name="encumbrances_html_table",
    ),
]

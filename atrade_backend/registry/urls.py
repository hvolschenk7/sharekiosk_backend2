from django.urls import path

from .api import views

app_name = "registry"

urlpatterns = [
    path("api/v1/holdings/<uuid:uuid>/", view=views.holdings_view_v1, name="holdings"),
    path("api/v1/transactions/<uuid:uuid>/", view=views.transactions_view_v1, name="transactions"),
    path("api/v1/connection_status/", view=views.connection_status_view_v1, name="connection_status"),
]

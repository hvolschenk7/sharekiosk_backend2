from django.urls import path

from .api import views

app_name = "registry"

urlpatterns = [
    path("holdings/<uuid:uuid>/", view=views.holdings_view, name="holdings"),
    path("connection_status/", view=views.connection_status_view, name="connection_status"),
]

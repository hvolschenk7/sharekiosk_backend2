from django.urls import path

from . import views

app_name = "registry"

urlpatterns = [
    path("holdings/<uuid:uuid>/", view=views.holdings_view, name="holdings"),
]

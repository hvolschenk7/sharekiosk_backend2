from django.urls import path

from .api import views as api_views

app_name = "market"

urlpatterns = [
    # APIs
    path(
        "api/v1/securities/",
        view=api_views.security_list_view_v1,
        name="security_list_view_v1",
    ),
]

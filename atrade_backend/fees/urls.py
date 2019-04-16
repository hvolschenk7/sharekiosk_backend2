from django.urls import path

from .api import views as api_views

app_name = "fees"

urlpatterns = [
    # APIs
    path(
        "api/v1/estimate/<int:quantity>/<str:price>/<int:side>/",
        view=api_views.fee_estimate_view_v1,
        name="fee_estimate_view_v1",
    ),
]

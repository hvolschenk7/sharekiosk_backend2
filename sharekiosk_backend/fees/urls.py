from django.urls import path

from .api import views as api_views

app_name = "fees"

urlpatterns = [
    # APIs
    path(
        "api/v2/estimate/<int:quantity>/<str:price>/<int:side>/",
        view=api_views.fee_estimate_view_v2,
        name="fee_estimate_view_v2",
    )
]

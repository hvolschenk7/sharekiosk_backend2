from django.urls import path

from .api import views as api_views

app_name = "fees"

urlpatterns = [
    # APIs
    path(
        "api/v2/estimate/",
        view=api_views.fee_estimate_view_v2,
        name="fee_estimate_view_v2",
    ),
    path(
        "api/v2/withdrawal/",
        view=api_views.withdrawal_fee_view_v2,
        name="withdrawal_fee_view_v2",
    )
]

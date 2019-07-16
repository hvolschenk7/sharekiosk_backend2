from django.urls import path

from sharekiosk_backend.clickatell.api import views

app_name = "clickatell"

urlpatterns = [
    path("api/v1/balance/", view=views.balance_view_v1, name="balance_api_v1"),
    path("api/v1/otp/<uuid:uuid>/", view=views.otp_view_v1, name="otp_api_v1"),
]

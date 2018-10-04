from django.urls import path

from atrade_backend.clickatell.api import views

app_name = "clickatell"

urlpatterns = [
    path("api/v1/balance/", view=views.balance_view_v1, name="balance"),
    path("api/v1/otp/<uuid:uuid>/", view=views.otp_view_v1, name="otp"),
]

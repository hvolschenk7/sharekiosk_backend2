from django.urls import path

from . import views

app_name = "clickatell"

urlpatterns = [
    path("balance/", view=views.balance_view, name="balance"),
    path("otp/<uuid:uuid>/", view=views.otp_view, name="otp"),
]

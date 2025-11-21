from django.urls import path, include

from sharekiosk_backend.paysoft.api import views as api_views

app_name = "paysoft"

urlpatterns = [
    path("api/v2/callback/", view=api_views.paysoft_callback_view_v2, name="paysoft_callback_api_v2")
]


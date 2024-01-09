from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .api import views as api_views
from .views import onboarding_list_view

app_name = "onboarding"

router = DefaultRouter()
router.register(r"api/v2/onboarding", api_views.OnboardingViewSet, basename="onboarding_view")

urlpatterns = [
    # APIs
    path("", view=onboarding_list_view, name="list"),
    path("", include(router.urls)),
    path("api/v2/sumsub-webhook-receiver", api_views.SumsubWebhookReceiverView.as_view(), name="sumsub_webhook_receiver"),
]

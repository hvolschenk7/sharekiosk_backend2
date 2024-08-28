from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .api import views as api_views

app_name = "sumsub_integration"

router = DefaultRouter()

urlpatterns = [
    # APIs
    path("", include(router.urls)),
    path("api/v2/sumsub-applicant/", api_views.CreateSumsubApplicantInformation.as_view(),
         name="create-sumsub-applicant-information"),
    path("api/v2/sumsub-integration-webhook-receiver/", api_views.SumsubIntegrationWebhookReceiverView.as_view(),
         name="sumsub-integration-webhook-receiver"),
]

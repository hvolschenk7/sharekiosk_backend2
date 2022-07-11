from django.urls import path,include
from rest_framework.routers import DefaultRouter

from .views import PreListCommitmentModelViewSet, PreListModelViewSet

app_name = "prelist"

router = DefaultRouter()
router.register(r"api/v2/prelist", PreListModelViewSet)
router.register(r"api/v2/prelistcommitment", PreListCommitmentModelViewSet)


urlpatterns = [path("", include(router.urls)),]

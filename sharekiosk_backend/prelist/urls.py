from django.urls import path,include
from rest_framework.routers import DefaultRouter

from .views import (
    PreListCommitmentModelViewSet,
    PreListModelViewSet,
    prelist_list_view,
    prelist_create_view,
    prelistcommitment_list_view,
    prelistcommitment_create_view,
    export_view
)

app_name = "prelist"

router = DefaultRouter()
router.register(r"api/v2/prelist", PreListModelViewSet)
router.register(r"api/v2/prelistcommitment", PreListCommitmentModelViewSet)


urlpatterns = [
    path("", view=prelist_list_view, name="list"),
    path("commitment", view=prelistcommitment_list_view, name="commitment_list"),
    path("commitment/create", view=prelistcommitment_create_view, name="commitment_create"),
    path("create/", prelist_create_view, name="create"),
    path("exportcsv/", view=export_view, name="exportcsv"),
    path("", include(router.urls)),
]

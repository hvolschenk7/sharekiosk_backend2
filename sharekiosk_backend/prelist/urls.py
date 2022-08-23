from django.urls import path,include
from rest_framework.routers import DefaultRouter

from .views import (
    PreListCommitmentModelViewSet,
    PreListModelViewSet,
    prelist_list_view,
    prelist_create_view,
    prelistcommitment_list_view,
    prelistcommitment_create_view,
    prelist_id_redirect_view,
    security_autocomplete_view,
    prelist_autocomplete_view,
    account_autocomplete_view,
    commitment_edit_redirect_view,
    prelistcommitment_update_view,
    prelistcommitment_delete_view,
    prelist_delete_view,
    prelist_update_view
)

app_name = "prelist"

router = DefaultRouter()
router.register(r"api/v2/prelist", PreListModelViewSet)
router.register(r"api/v2/prelistcommitment", PreListCommitmentModelViewSet)


urlpatterns = [
    path("", view=prelist_list_view, name="list"),
    path("commitment/", view=prelistcommitment_list_view, name="commitment_list"),
    path("commitment/<int:prelist_id>", view=prelistcommitment_list_view, name="commitment_list"),
    path("commitment/create", view=prelistcommitment_create_view, name="commitment_create"),
    path("commitment/update/<int:pk>", view=prelistcommitment_update_view, name="commitment_update"),
    path("update/<int:pk>", view=prelist_update_view, name="prelist_update"),
    path("commitment/delete/<int:pk>", view=prelistcommitment_delete_view, name="commitment_delete"),
    path("prelist/delete/<int:pk>", view=prelist_delete_view, name="prelist_delete"),
    path("create/", prelist_create_view, name="create"),
    path(
        "<int:prelist_id>/<str:view_name>/",
        prelist_id_redirect_view,
        name="prelist_id_redirect",
    ),
    path("autocomplete/", view=security_autocomplete_view, name="autocomplete"),
    path("prelist_autocomplete/", view=prelist_autocomplete_view, name="prelist_autocomplete"),
    path("account_autocomplete/", view=account_autocomplete_view, name="account_autocomplete"),

    path(
        "<int:commitment_id>/<str:view_name>/",
        commitment_edit_redirect_view,
        name="commitment_edit_redirect",
    ),
    path("", include(router.urls)),
]

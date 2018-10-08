from django.urls import path

from . import views

app_name = "clients"

urlpatterns = [
    path("", view=views.client_list_view, name="list"),
    path("<uuid:uuid>/", views.client_detail_view, name="detail"),
    path("update/<uuid:uuid>/", views.client_update_view, name="update"),
    path("create/<str:type>/", views.client_create_view, name="create"),
    path("autocomplete/", view=views.client_autocomplete_view, name="autocomplete"),
    path("documents/<uuid:uuid>/", views.document_detail_view, name="documents_detail"),
    path(
        "documents/update/<uuid:uuid>/",
        views.document_update_view,
        name="documents_update",
    ),
    path("workflow/<uuid:uuid>/", views.workflow_view, name="workflow"),
    path("fica/", views.fica_list_view, name="fica_list"),
]

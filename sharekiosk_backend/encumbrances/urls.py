from django.urls import path

from . import views

app_name = "encumbrances"

urlpatterns = [
    # api views
    path("api/v2/encumbrance/",
         view=views.encumbrance_view,
         name="encumbrance_create"),
    path("api/v2/encumbrance/<int:pk>/",
         view=views.encumbrance_view_get,
         name="encumbrance_update"),

    # Views
    path("", view=views.encumbrance_list_view, name="list"),
    #path("<id:id>/", views.client_detail_view, name="detail"),

]


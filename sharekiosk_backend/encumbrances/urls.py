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
    path("api/v2/encumbrance/account/<int:account>/",
         view=views.encumbrance_read_view,
         name="encumbrance_read"),
    path("api/v2/encumbrance/account/<int:account>/<int:pk>/",
         view=views.encumbrance_read_view_one,
         name="encumbrance_read_one"),



    # Views
    path("", view=views.encumbrance_list_view, name="list"),
    path("autocomplete/", view=views.encumbrance_autocomplete_view, name="autocomplete"),

]


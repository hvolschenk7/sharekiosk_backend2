from django.urls import path

from . import views

app_name = "encumbrances"

urlpatterns = [
    # api views
    path("api/v2/encumbrance/",
         view=views.encumbrance_view,
         name="encumbrance_create"),

    # Views
    path("", view=views.encumbrance_list_view, name="list"),
    #path("<id:id>/", views.client_detail_view, name="detail"),

]


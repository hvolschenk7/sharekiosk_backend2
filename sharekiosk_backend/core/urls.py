from django.urls import re_path

from . import views

app_name = "core"

urlpatterns = [
    re_path(r"^(?P<path>.*)", view=views.media_view, name="media")
]  # Match everything after '/media/'

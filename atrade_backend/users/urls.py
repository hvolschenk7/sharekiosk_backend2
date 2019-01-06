from django.urls import path

from atrade_backend.users.api import views
from atrade_backend.users.views import (
    user_list_view,
    user_redirect_view,
    user_update_view,
    user_detail_view,
)

app_name = "users"
urlpatterns = [
    path("", view=user_list_view, name="list"),
    path("~redirect/", view=user_redirect_view, name="redirect"),
    path("update/<uuid:uuid>/", view=user_update_view, name="update"),
    path("<uuid:uuid>/", view=user_detail_view, name="detail"),
    path("api/v1/exists/<str:username>/", view=views.user_exists_view_v1, name="user_exists_view_v1"),
]

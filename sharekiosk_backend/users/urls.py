from django.urls import path

from sharekiosk_backend.users.api import views
from sharekiosk_backend.users.views import (
    user_list_view,
    user_redirect_view,
    user_update_view,
    user_detail_view,
    user_email_view,
)

app_name = "users"
urlpatterns = [
    path("", view=user_list_view, name="list"),
    path("~redirect/", view=user_redirect_view, name="redirect"),
    path("update/<uuid:uuid>/", view=user_update_view, name="update"),
    path("<uuid:uuid>/", view=user_detail_view, name="detail"),
    path("email/<uuid:uuid>/", view=user_email_view, name="email"),
    path("api/v2/login/", view=views.login_view_v2, name="login_view_v2"),
    path("api/v2/logout/", view=views.logout_view_v2, name="logout_view_v2"),
    path(
        "api/v2/change_password/",
        view=views.change_password_view_v2,
        name="change_password_view_v2",
    ),
    path(
        "api/v2/reset_password/",
        view=views.reset_password_view_v2,
        name="reset_password_view_v2",
    ),
    path(
        "api/v2/reset_password_from_key/",
        view=views.reset_password_from_key_view_v2,
        name="reset_password_from_key_view_v2",
    ),
    path(
        "api/v2/verify_email_from_key/",
        view=views.verify_email_from_key_view_v2,
        name="verify_email_from_key_view_v2",
    ),
    path("api/v2/exists/", view=views.exists_view_v2, name="exists_view_v2"),
]

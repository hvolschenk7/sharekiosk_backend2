from django.urls import reverse, resolve


def test_detail(user):
    assert reverse("users:detail", kwargs={"uuid": user.uuid}) == f"/users/{user.uuid}/"
    assert resolve(f"/users/{user.uuid}/").view_name == "users:detail"


def test_list():
    assert reverse("users:list") == "/users/"
    assert resolve("/users/").view_name == "users:list"


def test_update(user):
    assert (
        reverse("users:update", kwargs={"uuid": user.uuid})
        == f"/users/update/{user.uuid}/"
    )
    assert resolve(f"/users/update/{user.uuid}/").view_name == "users:update"


def test_redirect():
    assert reverse("users:redirect") == "/users/~redirect/"
    assert resolve("/users/~redirect/").view_name == "users:redirect"


def test_login_view_v1():
    assert reverse("users:login_view_v1") == "/users/api/v1/login/"
    assert resolve("/users/api/v1/login/").view_name == "users:login_view_v1"


def test_logout_view_v1():
    assert reverse("users:logout_view_v1") == "/users/api/v1/logout/"
    assert resolve("/users/api/v1/logout/").view_name == "users:logout_view_v1"


def test_change_password_view_v1():
    assert reverse("users:change_password_view_v1") == "/users/api/v1/change_password/"
    assert (
        resolve("/users/api/v1/change_password/").view_name
        == "users:change_password_view_v1"
    )


def test_reset_password_view_v1():
    assert reverse("users:reset_password_view_v1") == "/users/api/v1/reset_password/"
    assert (
        resolve("/users/api/v1/reset_password/").view_name
        == "users:reset_password_view_v1"
    )


def test_reset_password_from_key_view_v1():
    assert (
        reverse("users:reset_password_from_key_view_v1")
        == "/users/api/v1/reset_password_from_key/"
    )
    assert (
        resolve("/users/api/v1/reset_password_from_key/").view_name
        == "users:reset_password_from_key_view_v1"
    )


def test_verify_email_from_key_view_v1():
    assert (
        reverse("users:verify_email_from_key_view_v1")
        == "/users/api/v1/verify_email_from_key/"
    )
    assert (
        resolve("/users/api/v1/verify_email_from_key/").view_name
        == "users:verify_email_from_key_view_v1"
    )


def test_user_email_view(user):
    assert (
        reverse("users:email", kwargs={"uuid": user.uuid})
        == f"/users/email/{user.uuid}/"
    )
    assert resolve(f"/users/email/{user.uuid}/").view_name == "users:email"


def test_user_exists_view(user):
    assert reverse("users:exists_view_v1") == f"/users/api/v1/exists/"
    assert resolve(f"/users/api/v1/exists/").view_name == "users:exists_view_v1"

import pytest
from django.urls import reverse, resolve

pytestmark = pytest.mark.django_db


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

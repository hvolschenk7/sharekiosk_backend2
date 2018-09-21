import pytest
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from selenium.common.exceptions import NoSuchElementException

from ...users.models import User
from ...users.views import UserRedirectView, UserUpdateView, UserDetailView

pytestmark = pytest.mark.django_db


class TestUserDetailView:
    def test_get_unauthorized(self, user, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/users/{user.uuid}/")
            request.user = logged_in_user
            UserDetailView.as_view()(request, uuid=user.uuid)

    @pytest.mark.webtest
    def test_get_authorized_view_does_not_show_edit_button(
        self, user, live_server, authenticated_browser, logged_in_user
    ):
        with pytest.raises(NoSuchElementException):
            content_type = ContentType.objects.get_for_model(User)

            logged_in_user.user_permissions.add(
                Permission.objects.get(
                    codename="view_user", content_type=content_type
                )
            )
            authenticated_browser.get(
                f"{live_server.url}/users/{user.uuid}/"
            )
            authenticated_browser.find_element_by_id("edit-button")

    @pytest.mark.webtest
    def test_get_authorized_change_shows_edit_button(
        self, user, live_server, authenticated_browser, logged_in_user
    ):
        content_type = ContentType.objects.get_for_model(User)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_user", content_type=content_type),
            Permission.objects.get(codename="change_user", content_type=content_type),
        )
        authenticated_browser.get(
            f"{live_server.url}/users/{user.uuid}/"
        )
        authenticated_browser.find_element_by_id("edit-button")

    @pytest.mark.webtest
    def test_ui_view(self, user, live_server, admin_browser):
        admin_browser.get(f"{live_server.url}/users/{user.uuid}/")

        # Shows edit button
        admin_browser.find_element_by_id("edit-button")

        # Shows correct user
        admin_browser.find_element_by_xpath(
            f"//span[contains(text(), '{user.username}')]"
        )

        # 'Users' nav link is active
        assert "active" in admin_browser.find_element_by_xpath(
            "//a[text()='Users']"
        ).get_attribute("class")


class TestUserUpdateView:
    """
    TODO:
        extracting view initialization code as class-scoped fixture
        would be great if only pytest-django supported non-function-scoped
        fixture db access -- this is a work-in-progress for now:
        https://github.com/pytest-dev/pytest-django/pull/258
    """

    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/users/update/")
            request.user = logged_in_user
            UserUpdateView.as_view()(request, uuid=logged_in_user.uuid)

    def test_get_authorized_change(self, user, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(User)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="change_user", content_type=content_type)
        )
        request = rf.get(f"/users/update/", follow=False)
        request.user = logged_in_user
        response = UserUpdateView.as_view()(
            request, uuid=user.uuid
        )

        assert response.status_code == 200
        assert response.template_name[0] == "users/user_form.html"


class TestUserRedirectView:
    def test_get_redirect_url(
        self, rf, logged_in_user
    ):
        test_view = UserRedirectView()
        request = rf.get("/fake-url/")
        request.user = logged_in_user
        test_view.request = request

        assert test_view.get_redirect_url() == f"/users/{logged_in_user.uuid}/"

import pytest
from allauth.account.models import EmailAddress
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core import mail
from django.core.exceptions import PermissionDenied
from selenium.common.exceptions import NoSuchElementException

from sharekiosk_backend.users.tests.factories import UserFactory
from sharekiosk_backend.users import tasks as user_tasks
from ...users.models import User
from ...users.views import (
    UserRedirectView,
    UserUpdateView,
    UserDetailView,
    UserEmailView,
)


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
                Permission.objects.get(codename="view_user", content_type=content_type)
            )
            authenticated_browser.get(f"{live_server.url}/users/{user.uuid}/")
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
        authenticated_browser.get(f"{live_server.url}/users/{user.uuid}/")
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
        response = UserUpdateView.as_view()(request, uuid=user.uuid)

        assert response.status_code == 200
        assert response.template_name[0] == "users/user_form.html"


class TestUserRedirectView:
    def test_get_redirect_url(self, rf, logged_in_user):
        test_view = UserRedirectView()
        request = rf.get("/fake-url/")
        request.user = logged_in_user
        test_view.request = request

        assert test_view.get_redirect_url() == f"/users/{logged_in_user.uuid}/"


class TestUserEmailView:
    def test_get_unauthorized(self, user, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/users/email/{user.uuid}/")
            request.user = logged_in_user
            UserEmailView.as_view()(request, uuid=user.uuid)

    @pytest.mark.webtest
    def test_ui_view_shows_email_for_correct_user(
        self, user, live_server, admin_browser
    ):
        admin_browser.get(f"{live_server.url}/users/email/{user.uuid}/")

        # Shows correct user email
        assert admin_browser.find_element_by_xpath(
            f"//label[@for='email_radio_1']"
        ).text.startswith(str(user.email))

    @pytest.mark.webtest
    def test_ui_view_click_re_send_sends_email(
        self, user, live_server, admin_browser, transactional_db, worker, broker
    ):
        broker.join(user_tasks.send_mail.queue_name)
        worker.join()
        mail.outbox.clear()

        admin_browser.get(f"{live_server.url}/users/email/{user.uuid}/")

        admin_browser.find_element_by_xpath(
            f"//button[@name='action_send']"
        ).click()  # Click 're-send verification'

        worker.join()

        assert len(mail.outbox) == 1

    @pytest.mark.webtest
    def test_ui_view_verify_email_address(
        self, live_server, admin_browser, transactional_db, worker, broker
    ):
        broker.join(user_tasks.send_mail.queue_name)
        worker.join()
        mail.outbox.clear()

        user = UserFactory.create()

        email = EmailAddress.objects.get_primary(user)
        email.verified = False
        email.save()

        admin_browser.get(f"{live_server.url}/users/email/{user.uuid}/")

        admin_browser.find_element_by_xpath(
            f"//button[@name='action_send']"
        ).click()  # Click 're-send verification'

        worker.join()
        message = mail.outbox[0].body
        url_start = message.find("http://")
        verification_url = message[url_start : message.find("\n", url_start)]

        admin_browser.get(verification_url)
        admin_browser.find_element_by_xpath(
            f"//button[@type='submit']"
        ).click()  # Click 'confirm' button.

        assert EmailAddress.objects.get_primary(user).verified is True

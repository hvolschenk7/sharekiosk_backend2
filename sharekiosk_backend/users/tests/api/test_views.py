import json

import pytest
from allauth.account.forms import default_token_generator
from allauth.account.models import EmailAddress, EmailConfirmationHMAC
from allauth.account.utils import user_pk_to_url_str
from django.conf import settings
from django.contrib.auth import authenticate
from django.core import mail, signing
from rest_framework.authtoken.models import Token

from sharekiosk_backend.users.tests.factories import get_test_password
from sharekiosk_backend.users import tasks as user_tasks


class TestLoginAPIViewV2:
    def test_login(self, api_client, api_user):
        response = api_client.post(
            "/users/api/v2/login/",
            data={"username": api_user.username, "password": get_test_password()},
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is True

    def test_login_is_case_insensitive(self, api_client, api_user):
        response = api_client.post(
            "/users/api/v2/login/",
            data={
                "username": api_user.username.upper(),
                "password": get_test_password(),
            },
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is True

    def test_login_wrong_password_fails(self, api_client, api_user):
        response = api_client.post(
            "/users/api/v2/login/",
            data={"username": api_user.username, "password": "!123Test"},
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is False


class TestLoutAPIViewV2:
    def test_logout(self, api_client, api_user):
        response = api_client.post("/users/api/v2/logout/")

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is True

    def test_logout_deletes_token(self, api_client, api_user):
        assert Token.objects.filter(user=api_user).exists()  # Confirm start state
        api_client.credentials(HTTP_AUTHORIZATION="Token " + api_user.auth_token.key)

        response = api_client.post("/users/api/v2/logout/")

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is True
        assert not Token.objects.filter(user=api_user).exists()

    def test_logout_using_get_request_fails_if_ACCOUNT_LOGOUT_ON_GET_is_set(
        self, api_client, api_user
    ):
        response = api_client.get("/users/api/v2/logout/")

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is getattr(settings, "ACCOUNT_LOGOUT_ON_GET", False)


class TestChangePasswordAPIViewV2:
    def test_change_password(self, api_client, api_user):
        api_client.credentials(HTTP_AUTHORIZATION="Token " + api_user.auth_token.key)

        api_user.set_password("!OldPassword123")
        api_user.save()

        response = api_client.post(
            "/users/api/v2/change_password/",
            data={
                "oldpassword": "!OldPassword123",
                "password1": "!NewPassword123",
                "password2": "!NewPassword123",
            },
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is True

    def test_change_password_fails_if_invalid(self, api_client, api_user):
        api_client.credentials(HTTP_AUTHORIZATION="Token " + api_user.auth_token.key)

        response = api_client.post(
            "/users/api/v2/change_password/",
            data={
                "oldpassword": "wrongpassword",
                "password1": "!NewPassword123",
                "password2": "!123NewPassword",
            },
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is False


class TestResetPasswordAPIViewV2:
    def test_post_sends_password_reset_link(
        self, api_client, api_user, transactional_db, broker, worker
    ):
        broker.join(user_tasks.send_mail.queue_name)
        worker.join()
        mail.outbox.clear()

        response = api_client.post(
            "/users/api/v2/reset_password/", data={"email": api_user.email}
        )

        result = json.loads(response.content.decode("utf-8"))

        worker.join()

        assert result["success"] is True
        assert len(mail.outbox) == 1

    def test_post_fails_if_email_invalid(self, api_client, api_user):
        response = api_client.post(
            "/users/api/v2/reset_password/",
            data={"email": "some.email.that.does.not.exist@test.com"},
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is False
        assert (
            "The e-mail address is not assigned to any user account"
            in result["data"][0]["detail"]
        )


class TestResetPasswordFromKeyAPIViewV2:
    def test_post_resets_password(self, api_client, api_user):
        uidb36 = user_pk_to_url_str(api_user)
        key = default_token_generator.make_token(api_user)

        assert (
            authenticate(username=api_user.username, password="!NewPassword123") is None
        )  # Validate start state

        response = api_client.post(
            "/users/api/v2/reset_password_from_key/",
            data={
                "uidb36": uidb36,
                "key": key,
                "password1": "!NewPassword123",
                "password2": "!NewPassword123",
            },
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is True
        assert (
            authenticate(username=api_user.username, password="!NewPassword123")
            is not None
        )

    def test_post_resets_password_and_clears_force_reset_flag(
        self, api_client, api_user
    ):
        api_user.force_password_reset = True
        api_user.save()

        uidb36 = user_pk_to_url_str(api_user)
        key = default_token_generator.make_token(api_user)

        assert (
            authenticate(username=api_user.username, password="!NewPassword123") is None
        )  # Validate start state

        response = api_client.post(
            "/users/api/v2/reset_password_from_key/",
            data={
                "uidb36": uidb36,
                "key": key,
                "password1": "!NewPassword123",
                "password2": "!NewPassword123",
            },
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is True
        assert (
            authenticate(username=api_user.username, password="!NewPassword123")
            is not None
        )

        api_user.refresh_from_db()
        assert api_user.force_password_reset is False

    def test_post_fails_if_passwords_dont_match(self, api_client, api_user):
        uidb36 = user_pk_to_url_str(api_user)
        key = default_token_generator.make_token(api_user)

        response = api_client.post(
            "/users/api/v2/reset_password_from_key/",
            data={
                "uidb36": uidb36,
                "key": key,
                "password1": "!NewPassword123",
                "password2": "!TotallyDifferentPassword123",
            },
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is False
        assert (
            "You must type the same password each time" in result["data"][0]["detail"]
        )

    def test_post_force_login_returns_user_token(self, api_client, api_user):
        settings.ACCOUNT_LOGIN_ON_PASSWORD_RESET = True  # Activate force login

        uidb36 = user_pk_to_url_str(api_user)
        key = default_token_generator.make_token(api_user)

        response = api_client.post(
            "/users/api/v2/reset_password_from_key/",
            data={
                "uidb36": uidb36,
                "key": key,
                "password1": "!NewPassword123",
                "password2": "!NewPassword123",
            },
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is True
        assert result["data"][0]["key"] == str(api_user.auth_token)

    @pytest.mark.skip(
        "No longer possible to have a saved used without a primary email address"
    )
    def test_post_force_login_fails_if_email_not_primary_email(
        self, api_client, api_user
    ):
        settings.ACCOUNT_LOGIN_ON_PASSWORD_RESET = True  # Activate force login
        email = EmailAddress.objects.get(user=api_user)
        email.primary = False
        email.save()

        api_user.save()  # Save user again so that a valid token can be generated.

        uidb36 = user_pk_to_url_str(api_user)
        key = default_token_generator.make_token(api_user)

        response = api_client.post(
            "/users/api/v2/reset_password_from_key/",
            data={
                "uidb36": uidb36,
                "key": key,
                "password1": "!NewPassword123",
                "password2": "!NewPassword123",
            },
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is False
        assert (
            "No email address on record for this user" in result["data"][0]["message"]
        )

    def test_post_force_login_fails_if_email_not_verified(self, api_client, api_user):
        settings.ACCOUNT_LOGIN_ON_PASSWORD_RESET = True  # Activate force login
        email = EmailAddress.objects.get(user=api_user)
        email.verified = False
        email.save()

        api_user.save()  # Save user again so that a valid token can be generated.

        uidb36 = user_pk_to_url_str(api_user)
        key = default_token_generator.make_token(api_user)

        response = api_client.post(
            "/users/api/v2/reset_password_from_key/",
            data={
                "uidb36": uidb36,
                "key": key,
                "password1": "!NewPassword123",
                "password2": "!NewPassword123",
            },
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is False
        assert "has not been verified" in result["data"][0]["message"]


class TestVerifyEmailFromKeyAPIViewV2:
    def test_post_verifies_email_address(self, api_client, api_user):
        # Ensure email address has not been verified yet
        email_address = EmailAddress.objects.get_for_user(api_user, api_user.email)
        email_address.verified = False
        email_address.save()

        confirmation = EmailConfirmationHMAC(email_address)

        response = api_client.post(
            "/users/api/v2/verify_email_from_key/", data={"key": confirmation.key}
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is True

        email_address.refresh_from_db()
        assert email_address.verified is True

    def test_post_fails_if_no_key_provided(self, api_client, api_user):
        response = api_client.post("/users/api/v2/verify_email_from_key/")

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is False
        assert "Please provide the email confirmation key" in result["message"]

    def test_post_fails_if_invalid_key(self, api_client, api_user):
        response = api_client.post(
            "/users/api/v2/verify_email_from_key/",
            data={"key": signing.dumps("some_random_string_to_generate_invalid_key")},
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is False
        assert "Could not find email confirmation key" in result["message"]


class TestUserExistsAPIViewV2:
    def test_post_user_exists(self, api_client, api_user):
        response = api_client.post(
            "/users/api/v2/exists/", data={"username": api_user.username}
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is True

    def test_post_user_exists_is_case_insensitive(self, api_client, api_user):
        response = api_client.post(
            "/users/api/v2/exists/", data={"username": api_user.username.upper()}
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is True

    def test_post_user_does_not_exists(self, api_client, api_user):
        response = api_client.post(
            "/users/api/v2/exists/",
            data={"username": "somerandomtestuserthatdoesnotexist"},
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is False

    def test_post_fails_if_no_username_provided(self, api_client, api_user):
        response = api_client.post("/users/api/v2/exists/")

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is False

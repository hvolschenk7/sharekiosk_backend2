import json

from django.conf import settings
from rest_framework.authtoken.models import Token

from atrade_backend.users.tests.factories import get_test_password


class TestLoginAPIViewV1:
    def test_login(self, api_client, api_user):
        response = api_client.post(
            "/users/api/v1/login/",
            data={"username": api_user.username, "password": get_test_password()},
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is True

    def test_login_wrong_password_fails(self, api_client, api_user):
        response = api_client.post(
            "/users/api/v1/login/",
            data={"username": api_user.username, "password": "!123Test"},
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is False


class TestLoutAPIViewV1:
    def test_logout(self, api_client, api_user):
        response = api_client.post(
            "/users/api/v1/logout/",
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is True

    def test_logout_deletes_token(self, api_client, api_user):
        assert Token.objects.filter(user=api_user).exists()  # Confirm start state
        api_client.credentials(HTTP_AUTHORIZATION="Token " + api_user.auth_token.key)

        response = api_client.post(
            "/users/api/v1/logout/",
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is True
        assert not Token.objects.filter(user=api_user).exists()

    def test_logout_using_get_request_fails_if_ACCOUNT_LOGOUT_ON_GET_is_set(self, api_client, api_user):
        response = api_client.get(
            "/users/api/v1/logout/",
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is getattr(settings, "ACCOUNT_LOGOUT_ON_GET", False)


class TestChangePasswordAPIViewV1:
    def test_change_password(self, api_client, api_user):
        api_client.credentials(HTTP_AUTHORIZATION="Token " + api_user.auth_token.key)

        api_user.set_password("!OldPassword123")
        api_user.save()

        response = api_client.post(
            "/users/api/v1/change_password/",
            data={"oldpassword": "!OldPassword123", "password1": "!NewPassword123", "password2": "!NewPassword123"},
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is True

    def test_change_password_fails_if_invalid(self, api_client, api_user):
        api_client.credentials(HTTP_AUTHORIZATION="Token " + api_user.auth_token.key)

        response = api_client.post(
            "/users/api/v1/change_password/",
            data={"oldpassword": "wrongpassword", "password1": "!NewPassword123", "password2": "!123NewPassword"},
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is False

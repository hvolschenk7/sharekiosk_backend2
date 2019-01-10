import json

from atrade_backend.users.tests.factories import get_test_password


class TestLoginAPIViewV1:
    def test_login(self, api_client, api_user):
        response = api_client.post(
            "/users/api/v1/login/",
            data={
                "username": api_user.username,
                "password": get_test_password()
            }
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is True

    def test_login_wrong_password_fails(self, api_client, api_user):
        response = api_client.post(
            "/users/api/v1/login/",
            data={
                "username": api_user.username,
                "password": "!123Test"
            }
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is False


class TestChangePasswordAPIViewV1:
    def test_change_password(self, api_client, api_user):
        api_client.credentials(HTTP_AUTHORIZATION='Token ' + api_user.auth_token.key)

        response = api_client.post(
            "/users/api/v1/change_password/",
            data={
                "password1": "!NewPassword123",
                "password2": "!NewPassword123",
            }
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is True

    def test_change_password_fails_if_invalid(self, api_client, api_user):
        api_client.credentials(HTTP_AUTHORIZATION='Token ' + api_user.auth_token.key)

        response = api_client.post(
            "/users/api/v1/change_password/",
            data={
                "password1": "!NewPassword123",
                "password2": "!123NewPassword",
            }
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["success"] is False

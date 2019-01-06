import json

from atrade_backend.users.tests.factories import UserFactory
from ...api.views import UserExistsAPIViewV1


class TestUserExistsAPIViewV1:
    def test_get_user_exists_returns_true(self, api_rf):

        existing_user = UserFactory.create()

        request = api_rf.get("/api/v1/user/exists/")
        response = UserExistsAPIViewV1.as_view()(request, username=existing_user.username)

        result = json.loads(response.content.decode("utf-8"))
        assert result["success"] is True

    def test_get_user_does_not_exist_returns_false(self, api_rf):

        request = api_rf.get("/api/v1/user/exists/")
        response = UserExistsAPIViewV1.as_view()(request, username="some_non_existant_user")

        result = json.loads(response.content.decode("utf-8"))
        assert result["success"] is False

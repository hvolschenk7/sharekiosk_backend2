from rest_framework.test import force_authenticate

from atrade_backend.market.api.views import SecurityListAPIViewV1
from atrade_backend.market.tests.factories import SecurityFactory


class TestSecurityListAPIViewV1:
    def test_get_unauthorized(self, api_rf, api_user):
        request = api_rf.get("/api/v1/securities/")

        response = SecurityListAPIViewV1.as_view()(request)

        assert response.status_code == 401

    def test_get_authorized_view(self, api_rf, api_user, identifier_types):
        request = api_rf.get(f"/api/v1/securities/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = SecurityListAPIViewV1.as_view()(request)

        assert response.status_code == 200

    def test_get(self, api_rf, api_user, identifier_types):
        SecurityFactory.create_batch(3)
        request = api_rf.get(f"/api/v1/securities/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = SecurityListAPIViewV1.as_view()(request)

        assert len(response.data) == 3

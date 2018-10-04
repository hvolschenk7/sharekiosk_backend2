import json

from ...tests.factories import ConnectionStatusFactory
from ...api.views import ConnectionStatusAPIViewV1


class ConnectionStatusAPIViewV1Mock(ConnectionStatusAPIViewV1):
    host = "0.0.0.0"
    port = 123


class TestConnectionStatusAPIViewV1:

    def test_get_unauthorized(self, rf, logged_in_user):
        request = rf.get("connection_status/api/v1/")
        request.user = logged_in_user
        response = ConnectionStatusAPIViewV1Mock.as_view()(request)
        assert response.status_code == 403

    def test_get_authorized(self, rf, admin_user):
        ConnectionStatusFactory.create(
            host=ConnectionStatusAPIViewV1Mock.host,
            port=ConnectionStatusAPIViewV1Mock.port
        )
        request = rf.get("connection_status/api/v1/")
        request.user = admin_user
        response = ConnectionStatusAPIViewV1Mock.as_view()(request)
        assert response.status_code == 200

    def test_get_object_404(self, rf, admin_user):
        ConnectionStatusFactory.create(
            host="localhost",
            port=80
        )
        request = rf.get("connection_status/api/v1/")
        request.user = admin_user
        response = ConnectionStatusAPIViewV1Mock.as_view()(request)
        assert response.status_code == 404

    def test_get_object(self, rf, admin_user):
        ConnectionStatusFactory.create(
            host=ConnectionStatusAPIViewV1Mock.host,
            port=ConnectionStatusAPIViewV1Mock.port
        )
        request = rf.get("connection_status/api/v1/")
        request.user = admin_user
        response = ConnectionStatusAPIViewV1Mock.as_view()(request)
        result = json.loads(response.rendered_content.decode("utf-8"))
        assert result["host"] == ConnectionStatusAPIViewV1Mock.host
        assert result["port"] == ConnectionStatusAPIViewV1Mock.port
        assert result["status"] == "offline"

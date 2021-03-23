import json

from ...tests.factories import ConnectionStatusFactory
from ...api.views import ConnectionStatusAPIViewV2


class ConnectionStatusAPIViewV2Mock(ConnectionStatusAPIViewV2):
    host = "0.0.0.0"
    port = 123


class TestConnectionStatusAPIViewV2:
    def test_get_unauthorized_post_request_fails(self, rf):
        request = rf.post("api/v2/connection_status/")
        response = ConnectionStatusAPIViewV2Mock.as_view()(request)
        assert response.status_code == 403

    def test_get_unauthorized_get_request_succeeds(self, rf):
        ConnectionStatusFactory.create(
            host=ConnectionStatusAPIViewV2Mock.host,
            port=ConnectionStatusAPIViewV2Mock.port,
        )

        request = rf.get("api/v2/connection_status/")
        response = ConnectionStatusAPIViewV2Mock.as_view()(request)
        assert response.status_code == 200

    def test_get_authorized(self, rf, admin_user):
        ConnectionStatusFactory.create(
            host=ConnectionStatusAPIViewV2Mock.host,
            port=ConnectionStatusAPIViewV2Mock.port,
        )
        request = rf.get("api/v2/connection_status/")
        request.user = admin_user
        response = ConnectionStatusAPIViewV2Mock.as_view()(request)
        assert response.status_code == 200

    def test_get_object_404(self, rf, admin_user):
        ConnectionStatusFactory.create(host="localhost", port=80)
        request = rf.get("api/v2/connection_status/")
        request.user = admin_user
        response = ConnectionStatusAPIViewV2Mock.as_view()(request)
        assert response.status_code == 404

    def test_get_object(self, rf, admin_user):
        ConnectionStatusFactory.create(
            host=ConnectionStatusAPIViewV2Mock.host,
            port=ConnectionStatusAPIViewV2Mock.port,
        )
        request = rf.get("api/v2/connection_status/")
        request.user = admin_user
        response = ConnectionStatusAPIViewV2Mock.as_view()(request)
        result = json.loads(response.rendered_content.decode("utf-8"))
        assert result["host"] == ConnectionStatusAPIViewV2Mock.host
        assert result["port"] == ConnectionStatusAPIViewV2Mock.port
        assert result["status"] == "offline"

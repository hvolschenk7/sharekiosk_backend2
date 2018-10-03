import json

from ...tests.factories import ConnectionStatusFactory
from ...api.views import ConnectionStatusAPIView


class ConnectionStatusAPIViewMock(ConnectionStatusAPIView):
    host = "0.0.0.0"
    port = 123


class TestConnectionStatusAPIView:

    def test_get_unauthorized(self, rf, logged_in_user):
        request = rf.get("connection_status/")
        request.user = logged_in_user
        response = ConnectionStatusAPIViewMock.as_view()(request)
        assert response.status_code == 403

    def test_get_authorized(self, rf, admin_user):
        ConnectionStatusFactory.create(
            host=ConnectionStatusAPIViewMock.host,
            port=ConnectionStatusAPIViewMock.port
        )
        request = rf.get("connection_status/")
        request.user = admin_user
        response = ConnectionStatusAPIViewMock.as_view()(request)
        assert response.status_code == 200

    def test_get_object_404(self, rf, admin_user):
        ConnectionStatusFactory.create(
            host="localhost",
            port=80
        )
        request = rf.get("connection_status/")
        request.user = admin_user
        response = ConnectionStatusAPIViewMock.as_view()(request)
        assert response.status_code == 404

    def test_get_object(self, rf, admin_user):
        ConnectionStatusFactory.create(
            host=ConnectionStatusAPIViewMock.host,
            port=ConnectionStatusAPIViewMock.port
        )
        request = rf.get("connection_status/")
        request.user = admin_user
        response = ConnectionStatusAPIViewMock.as_view()(request)
        result = json.loads(response.rendered_content.decode("utf-8"))
        assert result["host"] == ConnectionStatusAPIViewMock.host
        assert result["port"] == ConnectionStatusAPIViewMock.port
        assert result["status"] == "offline"

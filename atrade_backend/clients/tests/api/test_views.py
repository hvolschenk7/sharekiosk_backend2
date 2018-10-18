import json

from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType

from ...models import Client
from ..factories import IndividualClientFactory
from ...api.views import RetrieveClientAPIViewV1, RetrieveClientAPIViewV2, RetrieveClientNameAPIViewV1


class TestRetrieveClientAPIViewV1:
    def test_get_unauthorized(self, rf, logged_in_user):
        request = rf.get("/api/v1/client/")
        request.user = logged_in_user
        response = RetrieveClientAPIViewV1.as_view()(
            request, uuid=IndividualClientFactory.create().uuid
        )
        assert response.status_code == 403

    def test_get_authorized_view(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Client)
        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        client = IndividualClientFactory.create()
        request = rf.get(f"/api/v1/client/")
        request.user = logged_in_user
        response = RetrieveClientAPIViewV1.as_view()(
            request, uuid=client.uuid
        )
        assert response.status_code == 200

    def test_get_404(self, rf, admin_user):
        request = rf.get(f"/api/v1/client/")
        request.user = admin_user
        response = RetrieveClientAPIViewV1.as_view()(request, uuid="1234")
        assert response.status_code == 404

    def test_get(self, rf, admin_user):
        client = IndividualClientFactory.create()
        request = rf.get(f"/api/v1/client/")
        request.user = admin_user
        response = RetrieveClientAPIViewV1.as_view()(
            request, uuid=client.uuid
        )

        assert response.data["identifier"] == client.juristic_person.identifier


class TestRetrieveClientAPIViewV2:
    def test_get_unauthorized(self, rf, logged_in_user):
        request = rf.get("/api/v2/client/")
        request.user = logged_in_user
        response = RetrieveClientAPIViewV2.as_view()(
            request, uuid=IndividualClientFactory.create().uuid
        )
        assert response.status_code == 403

    def test_get_authorized_view(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Client)
        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        client = IndividualClientFactory.create()
        request = rf.get(f"/api/v2/client/")
        request.user = logged_in_user
        response = RetrieveClientAPIViewV2.as_view()(
            request, uuid=client.uuid
        )
        assert response.status_code == 200

    def test_get_404(self, rf, admin_user):
        request = rf.get(f"/api/v2/client/")
        request.user = admin_user
        response = RetrieveClientAPIViewV2.as_view()(request, uuid="1234")
        assert response.status_code == 404

    def test_get(self, rf, admin_user):
        client = IndividualClientFactory.create()
        request = rf.get(f"/api/v2/client/")
        request.user = admin_user
        response = RetrieveClientAPIViewV2.as_view()(
            request, uuid=client.uuid
        )

        assert response.data["uuid"] == str(client.uuid)


class TestRetrieveClientNameAPIViewV1:
    def test_get_unauthorized(self, rf, logged_in_user):
        request = rf.get("/api/v1/client_name/")
        request.user = logged_in_user
        response = RetrieveClientNameAPIViewV1.as_view()(
            request, account_id=IndividualClientFactory.create().account_id
        )
        assert response.status_code == 403

    def test_get_authorized_view(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Client)
        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        client = IndividualClientFactory.create()
        request = rf.get(f"/api/v2/client_name/")
        request.user = logged_in_user
        response = RetrieveClientNameAPIViewV1.as_view()(
            request, account_id=client.account_id
        )
        assert response.status_code == 200

    def test_get_404(self, rf, admin_user):
        request = rf.get(f"/api/v2/client_name/")
        request.user = admin_user
        response = RetrieveClientNameAPIViewV1.as_view()(request, account_id="1234")
        assert response.status_code == 404

    def test_get(self, rf, admin_user):
        client = IndividualClientFactory.create()
        request = rf.get(f"/api/v2/client_name/")
        request.user = admin_user
        response = RetrieveClientNameAPIViewV1.as_view()(
            request, account_id=client.account_id
        )

        result = json.loads(response.content.decode("utf-8"))
        assert result["data"]["uuid"] == str(client.uuid)

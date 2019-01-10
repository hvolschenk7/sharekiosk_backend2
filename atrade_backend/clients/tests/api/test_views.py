import json

from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from rest_framework.test import force_authenticate

from ...models import Client
from ..factories import IndividualClientFactory
from ...api.views import (
    RetrieveClientAPIViewV1,
    RetrieveClientAPIViewV2,
    RetrieveClientNameAPIViewV1,
    RetrieveUserClientAPIViewV1)


class TestRetrieveClientAPIViewV1:
    def test_get_unauthorized(self, api_rf, api_user):
        request = api_rf.get("/api/v1/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientAPIViewV1.as_view()(
            request, uuid=IndividualClientFactory.create().uuid
        )

        assert response.status_code == 403

    def test_get_authorized_view(self, api_rf, api_user, identifier_types):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        client = IndividualClientFactory.create()
        request = api_rf.get("/api/v1/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientAPIViewV1.as_view()(request, uuid=client.uuid)

        assert response.status_code == 200

    def test_get_404(self, api_rf, api_user):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        request = api_rf.get("/api/v1/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientAPIViewV1.as_view()(request, uuid="1234")

        assert response.status_code == 404

    def test_get(self, api_rf, api_user, identifier_types):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        client = IndividualClientFactory.create()
        request = api_rf.get("/api/v1/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientAPIViewV1.as_view()(request, uuid=client.uuid)

        assert response.data["identifier"] == client.juristic_person.identifier


class TestRetrieveUserClientAPIViewV1:
    def test_get_unauthorized(self, api_rf, api_user):
        request = api_rf.get("/api/v1/user/")
        response = RetrieveUserClientAPIViewV1.as_view()(request)

        assert response.status_code == 401

    def test_get_authorized_view(self, api_rf, api_user):
        IndividualClientFactory.create(user=api_user)

        request = api_rf.get("/api/v1/user/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = RetrieveUserClientAPIViewV1.as_view()(request)

        assert response.status_code == 200

    def test_get_no_linked_client(self, api_rf, api_user):
        request = api_rf.get("/api/v1/user/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = RetrieveUserClientAPIViewV1.as_view()(request)

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "no_linked_client"

    def test_get(self, api_rf, api_user):
        client = IndividualClientFactory.create(user=api_user)

        request = api_rf.get("/api/v1/user/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = RetrieveUserClientAPIViewV1.as_view()(request)

        result = json.loads(response.content)
        assert result["success"] is True
        assert result["data"]["identifier"] == client.juristic_person.identifier


class TestRetrieveClientAPIViewV2:
    def test_get_unauthorized(self, api_rf, api_user):
        request = api_rf.get("/api/v2/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientAPIViewV2.as_view()(
            request, uuid=IndividualClientFactory.create().uuid
        )

        assert response.status_code == 403

    def test_get_authorized_view(self, api_rf, api_user):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        client = IndividualClientFactory.create()
        request = api_rf.get("/api/v2/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientAPIViewV2.as_view()(request, uuid=client.uuid)

        assert response.status_code == 200

    def test_get_404(self, api_rf, api_user):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        request = api_rf.get("/api/v2/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientAPIViewV2.as_view()(request, uuid="1234")

        assert response.status_code == 404

    def test_get(self, api_rf, api_user):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        client = IndividualClientFactory.create()
        request = api_rf.get("/api/v2/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientAPIViewV2.as_view()(request, uuid=client.uuid)

        assert response.data["uuid"] == str(client.uuid)


class TestRetrieveClientNameAPIViewV1:
    def test_get_unauthorized(self, api_rf, api_user):
        request = api_rf.get("/api/v1/client_name/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientNameAPIViewV1.as_view()(
            request, account_id=IndividualClientFactory.create().account_id
        )

        assert response.status_code == 403

    def test_get_authorized_view(self, api_rf, api_user):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        client = IndividualClientFactory.create()
        request = api_rf.get("/api/v2/client_name/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientNameAPIViewV1.as_view()(
            request, account_id=client.account_id
        )

        assert response.status_code == 200

    def test_get_404(self, api_rf, api_user):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        request = api_rf.get("/api/v2/client_name/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientNameAPIViewV1.as_view()(request, account_id="1234")

        assert response.status_code == 404

    def test_get(self, api_rf, api_user):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        client = IndividualClientFactory.create()
        request = api_rf.get("/api/v2/client_name/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientNameAPIViewV1.as_view()(
            request, account_id=client.account_id
        )

        result = json.loads(response.content.decode("utf-8"))

        assert result["data"]["uuid"] == str(client.uuid)

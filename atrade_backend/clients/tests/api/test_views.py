import json

import pytest
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from rest_framework.test import force_authenticate

from ...models import Client
from ..factories import (
    IndividualClientFactory,
    CompanyClientFactory,
    TrustClientFactory,
)
from ...api.views import (
    RetrieveClientAPIViewV1,
    RetrieveClientAPIViewV2,
    RetrieveClientNameAPIViewV1,
    RetrieveUpdateUserClientAPIViewV1,
    RetrieveUpdateUserClientAPIViewV2,
)


class TestRetrieveClientAPIViewV1:
    def test_get_unauthorized(self, api_rf, api_user):
        request = api_rf.get("/api/v1/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientAPIViewV1.as_view()(
            request, uuid=IndividualClientFactory.create().uuid
        )

        assert response.status_code == 403

    def test_get_authorized_view(self, api_rf, api_user):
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

    def test_get(self, api_rf, api_user):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        client = IndividualClientFactory.create()
        request = api_rf.get("/api/v1/client/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = RetrieveClientAPIViewV1.as_view()(request, uuid=client.uuid)

        assert response.data["identifier"] == client.juristic_person.identifier


@pytest.fixture(
    params=[
        ("v1", RetrieveUpdateUserClientAPIViewV1),
        ("v2", RetrieveUpdateUserClientAPIViewV2),
    ]
)
def retrieve_update_user_client_view_class(request):
    return request.param


class TestRetrieveUpdateUserClientAPIViews:
    def test_get_unauthorized_view(
        self, api_rf, retrieve_update_user_client_view_class
    ):
        request = api_rf.get(f"/api/{retrieve_update_user_client_view_class[0]}/user/")
        response = retrieve_update_user_client_view_class[1].as_view()(request)

        assert response.status_code == 401

    def test_put_unauthorized_view(
        self, api_rf, retrieve_update_user_client_view_class
    ):
        request = api_rf.put(
            f"/api/{retrieve_update_user_client_view_class[0]}/user/", data={}
        )
        response = retrieve_update_user_client_view_class[1].as_view()(request)

        assert response.status_code == 401

    def test_get_authorized_view(
        self, api_rf, api_user, retrieve_update_user_client_view_class
    ):
        IndividualClientFactory.create(user=api_user)

        request = api_rf.get(f"/api/{retrieve_update_user_client_view_class[0]}/user/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = retrieve_update_user_client_view_class[1].as_view()(request)

        assert response.status_code == 200

    @pytest.mark.parametrize(
        "client_factories",
        [
            IndividualClientFactory,
            CompanyClientFactory,
            TrustClientFactory,
        ],
    )
    def test_put_authorized_view_create(
        self, api_rf, api_user, retrieve_update_user_client_view_class, client_factories
    ):
        factory_params = {}
        if client_factories().is_individual:
            factory_params["juristic_person_individual__identifier"] = "7703175014085"

        client = client_factories.build(**factory_params)

        if client.is_individual:
            assert not Client.objects.filter(juristic_person_individual__identifier=client.juristic_person.identifier).exists()
        elif client.is_company:
            assert not Client.objects.filter(juristic_person_company__registration_number=client.juristic_person.identifier).exists()
        elif client.is_trust:
            assert not Client.objects.filter(juristic_person_trust__trust_number=client.juristic_person.identifier).exists()

        serializer = retrieve_update_user_client_view_class[1].serializer_class(client)
        request = api_rf.put(
            f"/api/{retrieve_update_user_client_view_class[0]}/user/",
            data=json.dumps(serializer.data),
            content_type="application/json",
        )

        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = retrieve_update_user_client_view_class[1].as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is True
        assert result["data"]["identifier"] == client.juristic_person.identifier

        if client.is_individual:
            assert Client.objects.filter(juristic_person_individual__identifier=client.juristic_person.identifier).exists()
        elif client.is_company:
            assert Client.objects.filter(juristic_person_company__registration_number=client.juristic_person.identifier).exists()
        elif client.is_trust:
            assert Client.objects.filter(juristic_person_trust__trust_number=client.juristic_person.identifier).exists()

    @pytest.mark.parametrize(
        "client_factories",
        [
            IndividualClientFactory,
            CompanyClientFactory,
            TrustClientFactory,
        ],
    )
    def test_put_authorized_view_update(
        self, api_rf, api_user, retrieve_update_user_client_view_class, client_factories
    ):
        factory_params = {"user": api_user}
        if client_factories().is_individual:
            factory_params["juristic_person_individual__identifier"] = "7703175014085"

        client = client_factories.create(**factory_params)

        serializer = retrieve_update_user_client_view_class[1].serializer_class(client)

        request = api_rf.put(
            f"/api/{retrieve_update_user_client_view_class[0]}/user/",
            data=json.dumps(serializer.data),
            content_type="application/json",
        )

        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = retrieve_update_user_client_view_class[1].as_view()(request)

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is True
        assert result["data"]["identifier"] == client.juristic_person.identifier

    def test_get_no_linked_client(
        self, api_rf, api_user, retrieve_update_user_client_view_class
    ):
        request = api_rf.get(f"/api/{retrieve_update_user_client_view_class[0]}/user/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = retrieve_update_user_client_view_class[1].as_view()(request)

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "no_linked_client"

    def test_get(self, api_rf, api_user, retrieve_update_user_client_view_class):
        client = IndividualClientFactory.create(user=api_user)

        request = api_rf.get(f"/api/{retrieve_update_user_client_view_class[0]}/user/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)
        response = retrieve_update_user_client_view_class[1].as_view()(request)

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

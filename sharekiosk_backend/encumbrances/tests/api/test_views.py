import pytest

from decimal import *
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType

from rest_framework.test import force_authenticate

from sharekiosk_backend.clients.models import Client
from ...views import EncumbranceViewset

from ..factories import (
    IndividualEncumbranceFactory,
)


class TestRetrieveEncumbranceAPIViews:
    @pytest.mark.parametrize(
        "encumbrance_factories",
        [IndividualEncumbranceFactory],
    )
    def test_get_unauthorized(self, api_rf, api_user, encumbrance_factories):

        encumbrance = encumbrance_factories.create()

        request = api_rf.get("/api/v2/encumbrance/")
        force_authenticate(request, token=api_user.auth_token)

        response = EncumbranceViewset.as_view({'get': 'list',
                                               })(request)

        assert response.status_code == 403

    @pytest.mark.parametrize(
        "encumbrance_factories",
        [IndividualEncumbranceFactory],
    )
    def test_get_authorized_view(self, api_rf, api_user, encumbrance_factories):

        encumbrance = encumbrance_factories.create()

        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        request = api_rf.get("/api/v2/encumbrance/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = EncumbranceViewset.as_view({'get': 'list',
                                               })(request)

        assert response.status_code == 200

    def test_get_404(self, api_rf, api_user):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        request = api_rf.get("/api/v2/encumbrance/3000/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = EncumbranceViewset.as_view({'get': 'retrieve',
                                               })(request, pk=3000)

        assert response.status_code == 404

    def test_get_all(self, api_rf, api_user):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        encumbrance = IndividualEncumbranceFactory.create()

        request = api_rf.get(f"/api/v2/encumbrance/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = EncumbranceViewset.as_view({'get': 'list',
                                               })(request, pk=encumbrance.id)
        assert response.status_code == 200

    def test_get_one(self, api_rf, api_user):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        encumbrance = IndividualEncumbranceFactory.create()

        request = api_rf.get(f"/api/v2/encumbrance/{encumbrance.id}/")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = EncumbranceViewset.as_view({'get': 'retrieve',
                                               })(request, pk=encumbrance.id)
        assert (
            response.data["account"]
            == str(encumbrance.account_id)
        )

    def test_delete_one(self, api_rf, api_user):
        content_type = ContentType.objects.get_for_model(Client)
        api_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        encumbrance = IndividualEncumbranceFactory.create()

        request = api_rf.patch(f"/api/v2/encumbrance/{encumbrance.id}/", data={"pk": encumbrance.id})
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = EncumbranceViewset.as_view({'patch': 'partial_update',
                                               })(request, pk=encumbrance.id)

        assert (
            Decimal(response.data["quantity"]) == Decimal(0.000000)
        )

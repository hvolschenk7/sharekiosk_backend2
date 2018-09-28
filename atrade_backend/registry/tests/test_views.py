from unittest import mock

import pytest
import uuid
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied

from ...clients.tests.factories import IndividualClientFactory
from ...clients.models import Client
from ...registry.views import AccountHoldingsView


class TestAccountHoldingsView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get("/registry/holdings/")
            request.user = logged_in_user
            AccountHoldingsView.as_view()(
                request, uuid=IndividualClientFactory.create().uuid
            )

    def test_get_authorized_view(self, rf, logged_in_user, get_holdings_sample):
        with mock.patch(
            "atrade_backend.registry.views.coreapi.Client.action",
            autospec=True,
            return_value=get_holdings_sample,
        ):
            content_type = ContentType.objects.get_for_model(Client)

            logged_in_user.user_permissions.add(
                Permission.objects.get(
                    codename="view_client", content_type=content_type
                )
            )

            request = rf.get("/registry/holdings/")
            request.user = logged_in_user
            response = AccountHoldingsView.as_view()(
                request, uuid=IndividualClientFactory.create().uuid
            )
            assert response.status_code == 200

    def test_get_404(self, rf, admin_user, get_holdings_sample):
        with mock.patch(
            "atrade_backend.registry.views.coreapi.Client.action",
            autospec=True,
            return_value=get_holdings_sample,
        ):
            request = rf.get(f"/registry/holdings/")
            request.user = admin_user
            response = AccountHoldingsView.as_view()(request, uuid=uuid.uuid4())
            assert response.status_code == 404

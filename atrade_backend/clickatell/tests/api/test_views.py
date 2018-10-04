from unittest import mock

from django.contrib.contenttypes.models import ContentType

from atrade_backend.clients.tests.factories import IndividualClientFactory
from atrade_backend.comments.models import WorkflowComment
from atrade_backend.clickatell.api.views import BalanceViewV1, OTPViewV1


class TestBalanceViewV1:
    def test_get_unauthorized(self, rf, logged_in_user):
        request = rf.get("/clickatell/balance/")
        request.user = logged_in_user
        response = BalanceViewV1.as_view()(request)
        assert response.status_code == 403

    def test_get_authorized_view(
        self, rf, authenticated_browser, logged_in_user, balance_sample
    ):
        with mock.patch(
            "atrade_backend.clickatell.views.coreapi.Client.action",
            autospec=True,
            return_value=balance_sample,
        ):
            ContentType.objects.get_for_model(WorkflowComment)

            logged_in_user.is_staff = True

            request = rf.get("/clickatell/balance/")
            request.user = logged_in_user
            response = BalanceViewV1.as_view()(request)
            assert response.status_code == 200

    def test_get(self, rf, admin_user, balance_sample):
        with mock.patch(
            "atrade_backend.clickatell.views.coreapi.Client.action",
            autospec=True,
            return_value=balance_sample,
        ):
            request = rf.get("/clickatell/balance/")
            request.user = admin_user
            response = BalanceViewV1.as_view()(request)
            assert (
                b"83.67873" in response.content
            )  # Confirm account balance forms part of reponse.


class TestOTPViewV1:
    def test_get_unauthorized(self, rf, logged_in_user):
        test_client = IndividualClientFactory.create()
        request = rf.get("/clickatell/otp/")
        request.user = logged_in_user
        response = OTPViewV1.as_view()(request, uuid=test_client.uuid)
        assert response.status_code == 403

    def test_get_authorized_view(
        self, rf, authenticated_browser, logged_in_user, messages_sample
    ):
        with mock.patch(
            "atrade_backend.clickatell.views.coreapi.Client.action",
            autospec=True,
            return_value=messages_sample,
        ):
            ContentType.objects.get_for_model(WorkflowComment)

            logged_in_user.is_staff = True

            test_client = IndividualClientFactory.create()
            request = rf.get("/clickatell/otp/")
            request.user = logged_in_user
            response = OTPViewV1.as_view()(request, uuid=test_client.uuid)
            assert response.status_code == 200

    def test_get(self, rf, admin_user, messages_sample):
        with mock.patch(
            "atrade_backend.clickatell.views.coreapi.Client.action",
            autospec=True,
            return_value=messages_sample,
        ):
            test_client = IndividualClientFactory.create()
            request = rf.get("/clickatell/otp/")
            request.user = admin_user
            response = OTPViewV1.as_view()(request, uuid=test_client.uuid)
            assert (
                b"Sent OTP" in response.content
            )  # Confirm one-time-pin forms part of response.

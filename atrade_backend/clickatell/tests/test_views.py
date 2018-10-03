from unittest import mock

from django.contrib.contenttypes.models import ContentType

from ...clients.tests.factories import IndividualClientFactory
from ...comments.models import WorkflowComment
from ...clickatell.views import BalanceView, OTPView


class TestBalanceView:
    def test_get_unauthorized(self, rf, logged_in_user):
        request = rf.get("/clickatell/balance/")
        request.user = logged_in_user
        response = BalanceView.as_view()(request)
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
            response = BalanceView.as_view()(request)
            assert response.status_code == 200

    def test_get(self, rf, admin_user, balance_sample):
        with mock.patch(
            "atrade_backend.clickatell.views.coreapi.Client.action",
            autospec=True,
            return_value=balance_sample,
        ):
            request = rf.get("/clickatell/balance/")
            request.user = admin_user
            response = BalanceView.as_view()(request)
            assert (
                b"83.67873" in response.content
            )  # Confirm account balance forms part of reponse.


class TestOTPView:
    def test_get_unauthorized(self, rf, logged_in_user):
        test_client = IndividualClientFactory.create()
        request = rf.get("/clickatell/otp/")
        request.user = logged_in_user
        response = OTPView.as_view()(request, uuid=test_client.uuid)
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
            response = OTPView.as_view()(request, uuid=test_client.uuid)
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
            response = OTPView.as_view()(request, uuid=test_client.uuid)
            assert (
                b"Sent OTP" in response.content
            )  # Confirm one-time-pin forms part of response.

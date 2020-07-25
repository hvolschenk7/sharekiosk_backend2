from unittest import mock

import uuid

from ....clients.tests.factories import IndividualClientFactory
from ...api.views import BalanceAPIViewV1, OTPAPIViewV1


class TestBalanceAPIViewV1:
    def test_get_unauthorized(self, rf, logged_in_user):
        request = rf.get("/clickatell/balance/")
        request.user = logged_in_user
        response = BalanceAPIViewV1.as_view()(request)

        assert response.status_code == 403

    def test_get_authorized_view(self, rf, admin_user, balance_sample):
        with mock.patch(
            "sharekiosk_backend.clickatell.api.transports.ClickatellHTTPTransport.send",
            autospec=True,
            return_value=balance_sample,
        ):
            request = rf.get("/clickatell/balance/")
            request.user = admin_user
            response = BalanceAPIViewV1.as_view()(request)

            assert response.status_code == 200

    def test_get(self, rf, logged_in_user, balance_sample):
        with mock.patch(
            "sharekiosk_backend.clickatell.api.transports.ClickatellHTTPTransport.send",
            autospec=True,
            return_value=balance_sample,
        ):
            logged_in_user.is_staff = True
            request = rf.get("/clickatell/balance/")
            request.user = logged_in_user
            response = BalanceAPIViewV1.as_view()(request)
            assert (
                b"83.67873" in response.content
            )  # Confirm account balance forms part of response.


class TestOTPAPIViewV1:
    def test_get_unauthorized(self, rf, logged_in_user):
        request = rf.get("/clickatell/otp/")
        request.user = logged_in_user
        response = OTPAPIViewV1.as_view()(request, uuid=uuid.uuid4())

        assert response.status_code == 403

    def test_get_authorized_view(self, rf, logged_in_user, messages_sample):
        with mock.patch(
            "sharekiosk_backend.clickatell.api.transports.ClickatellHTTPTransport.send",
            autospec=True,
            return_value=messages_sample,
        ):
            logged_in_user.is_staff = True
            test_client = IndividualClientFactory.create()

            request = rf.get("/clickatell/otp/")
            request.user = logged_in_user
            response = OTPAPIViewV1.as_view()(request, uuid=test_client.uuid)
            assert response.status_code == 200

    def test_get_404(self, rf, admin_user, messages_sample):
        with mock.patch(
            "sharekiosk_backend.clickatell.api.transports.ClickatellHTTPTransport.send",
            return_value=messages_sample,
        ):
            request = rf.get(f"/clickatell/api/v1/otp/")
            request.user = admin_user
            response = OTPAPIViewV1.as_view()(request, uuid=uuid.uuid4())

            assert response.status_code == 404

    def test_get(self, rf, admin_user, messages_sample):
        with mock.patch(
            "sharekiosk_backend.clickatell.api.transports.ClickatellHTTPTransport.send",
            autospec=True,
            return_value=messages_sample,
        ):
            test_client = IndividualClientFactory.create()
            request = rf.get("/clickatell/otp/")
            request.user = admin_user
            response = OTPAPIViewV1.as_view()(request, uuid=test_client.uuid)

            assert (
                b"Sent OTP" in response.content
            )  # Confirm one-time-pin forms part of response.

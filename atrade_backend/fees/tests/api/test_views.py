import json

from rest_framework.test import force_authenticate

from atrade_backend.clients.tests.factories import IndividualFactory, IndividualClientFactory
from atrade_backend.fees.api.views import GetFeeEstimateAPIViewV1
from atrade_backend.clients.models import MarketOrder


class TestGetFeeEstimateAPIViewV1:
    def test_get_unauthorized(self, api_rf, api_user):
        request = api_rf.get(f"/api/v1/estimate/")
        response = GetFeeEstimateAPIViewV1.as_view()(request)

        assert response.status_code == 401

    def test_get_no_client_assigned_to_user_results_in_failure(self, api_rf, api_user):
        request = api_rf.get(f"/api/v1/estimate/1/2.5/{MarketOrder.SIDE_CHOICES.buy}")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = GetFeeEstimateAPIViewV1.as_view()(
            request,
            quantity=1,
            price=2.5,
            side=MarketOrder.SIDE_CHOICES.buy
        )

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "no_clients_assigned_to_user"

    def test_get_wrong_params_results_in_error(self, api_rf, api_user):
        individual = IndividualFactory.create()
        client = IndividualClientFactory.create(
            user=api_user,
            juristic_person_individual_id=individual.id
        )

        request = api_rf.get(f"/api/v1/estimate/abc/2.5/{MarketOrder.SIDE_CHOICES.buy}")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = GetFeeEstimateAPIViewV1.as_view()(
            request,
            quantity="abc",
            price=2.5,
            side=MarketOrder.SIDE_CHOICES.buy
        )

        assert response.status_code == 200

        result = response.data
        assert result["success"] is False
        assert result["data"]["detail"].startswith("InvalidOperation")

    def test_get_wrong_order_side_results_in_error(self, api_rf, api_user):
        individual = IndividualFactory.create()
        client = IndividualClientFactory.create(
            user=api_user,
            juristic_person_individual_id=individual.id
        )

        request = api_rf.get(f"/api/v1/estimate/1/2.5/3")
        force_authenticate(request, user=api_user, token=api_user.auth_token)

        response = GetFeeEstimateAPIViewV1.as_view()(
            request,
            quantity="abc",
            price=2.5,
            side=3  # Unknown side
        )

        assert response.status_code == 200

        result = json.loads(response.content)
        assert result["success"] is False
        assert result["data"][0]["code"] == "unknown_side"

    def test_get_calculates_todays_change(self, api_rf):
        security = SecurityFactory.create()
        prev_close = MarketDataEntryFactory.create(
            security=security, entry_type="l", price=Decimal(8.15)
        )
        trade = MarketDataEntryFactory.create(
            security=security, entry_type="2", price=Decimal(7.50)
        )

        request = api_rf.get(f"/api/v1/overview/{security.id}/")

        response = SecurityOverviewAPIViewV1.as_view()(request, security_id=security.id)

        assert response.status_code == 200

        content = json.loads(response.content)
        assert content["success"] is True
        assert content["data"]["today_change"][0] == "-0.65"
        assert content["data"]["today_change_perc"][0] == "-7.98"

    def test_get_calculates_todays_change_no_trades(self, api_rf):
        security = SecurityFactory.create()
        prev_close = MarketDataEntryFactory.create(security=security, entry_type="l")

        request = api_rf.get(f"/api/v1/overview/{security.id}/")

        response = SecurityOverviewAPIViewV1.as_view()(request, security_id=security.id)

        assert response.status_code == 200

        content = json.loads(response.content)
        assert content["success"] is True
        assert (
            content["data"]["today_change"][0]
            == content["data"]["today_change_perc"][0]
            == "0.00"
        )


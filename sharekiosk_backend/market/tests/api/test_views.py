import json
from decimal import Decimal

from faker import Faker

from sharekiosk_backend.market.api.views import (
    SecurityListAPIViewV1,
    MarketDataListAPIViewV1,
    SecurityOverviewAPIViewV1,
)
from sharekiosk_backend.market.models import Security
from sharekiosk_backend.market.tests.factories import (
    SecurityFactory,
    MarketDataEntryFactory,
)


class TestSecurityListAPIViewV1:
    def test_get_404(self, api_rf):
        # Ensure that there are no securities left over from previous tests
        Security.objects.all().delete()
        request = api_rf.get(f"/api/v1/securities/")

        response = SecurityListAPIViewV1.as_view()(request)

        assert response.status_code == 404
        assert response.data["success"] is False
        assert response.data["data"]["detail"] == "No Security matches the given query."

    def test_get_retrieves_list_of_securities(self, api_rf):
        # Ensure that there are no securities left over from previous tests
        Security.objects.all().delete()

        SecurityFactory.create_batch(3)
        request = api_rf.get(f"/api/v1/securities/")

        response = SecurityListAPIViewV1.as_view()(request)

        assert response.status_code == 200

        content = json.loads(response.content)
        assert content["success"] is True
        assert len(content["data"]) == 3


class TestMarketDataListAPIViewV1:
    def test_get_404_security_not_found(self, api_rf):
        security_id = Faker().pystr(max_chars=20)
        request = api_rf.get(f"/api/v1/market_data/{security_id}/")

        response = MarketDataListAPIViewV1.as_view()(request, security_id=security_id)

        assert response.status_code == 404
        assert response.data["success"] is False
        assert response.data["data"]["detail"] == "No Security matches the given query."

    def test_get_404_no_market_data(self, api_rf):
        security = SecurityFactory.create()

        request = api_rf.get(f"/api/v1/market_data/", security_id=security.id)

        response = MarketDataListAPIViewV1.as_view()(request, security_id=security.id)

        assert response.status_code == 404
        assert response.data["success"] is False
        assert (
            response.data["data"]["detail"]
            == "Failed to find any market data for this security."
        )


class TestSecurityOverviewAPIViewV1:
    def test_get_404(self, api_rf):
        security_id = Faker().pystr(max_chars=20)
        request = api_rf.get(f"/api/v1/overview/{security_id}/")

        response = SecurityOverviewAPIViewV1.as_view()(request, security_id=security_id)

        assert response.status_code == 404
        assert response.data["success"] is False
        assert response.data["data"]["detail"] == "No Security matches the given query."

    def test_get_calculates_todays_change(self, api_rf):
        security = SecurityFactory.create()
        MarketDataEntryFactory.create(  # Previous close
            security=security, entry_type="l", price=Decimal(8.15)
        )
        MarketDataEntryFactory.create(  # Trade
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
        MarketDataEntryFactory.create(
            security=security, entry_type="l"
        )  # Previous close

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

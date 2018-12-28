import datetime

from wtfix.protocol.common import Tag

from atrade_backend.market.models import Security, MarketData


class TestSecurity:
    def test_from_message(self, security_definition_message):
        model = Security.from_message(security_definition_message)

        assert model.id == security_definition_message[Tag.SecurityID]
        assert model.closed_period is True
        assert model.listing_date == datetime.date(2016, 7, 12)
        assert model.name == "TEST Desc"


class TestMarketData:
    def test_from_message(self, security_definition_message, market_data_snapshot_message):
        security = Security.from_message(security_definition_message)
        security.save()

        for data in MarketData.from_message(market_data_snapshot_message):
            print(data)

        pass

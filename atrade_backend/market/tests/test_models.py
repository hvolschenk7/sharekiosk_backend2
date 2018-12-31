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

        for mds_entry in MarketData.from_message(market_data_snapshot_message):
            mds_entry.save()

        assert MarketData.objects.count() == 2
        entries = iter(MarketData.objects.all())
        entry_1 = next(entries)

        assert entry_1.security.id == "1000000001"
        assert entry_1.low_price == 12
        assert entry_1.date == datetime.date(2018, 12, 1)

        entry_2 = next(entries)
        assert entry_2.security.id == "1000000001"
        assert entry_2.high_price == 16
        assert entry_2.date == datetime.date(2018, 12, 2)

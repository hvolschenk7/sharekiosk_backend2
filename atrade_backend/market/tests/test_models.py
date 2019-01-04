import datetime

from wtfix.protocol.common import Tag

from atrade_backend.market.models import Security, MarketData


class TestSecurity:
    def test_get_values_from_message(self, d_msg):
        fields = Security.get_field_values_from_message(d_msg)

        assert fields["id"] == d_msg[Tag.SecurityID]
        assert fields["closed_period"] is True
        assert fields["listing_date"] == datetime.date(2016, 7, 12)
        assert fields["name"] == "TEST Desc"


class TestMarketData:
    def test_get_values_from_message(self, d_msg, w_historical_msg):
        security = Security(**Security.get_field_values_from_message(d_msg))
        security.save()

        for fields in MarketData.get_field_values_from_message(w_historical_msg):
            MarketData(**fields).save()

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

import pytest

from sharekiosk_backend.market.models import Security, MarketData, MarketDataEntry
from sharekiosk_backend.market.tests.factories import SecurityFactory


class TestSecurity:
    def test_get_field_defaults_from_fieldmap(self, d_msg):
        fields = Security.get_field_defaults_from_fieldmap(d_msg)

        assert fields["id"] == d_msg.SecurityID
        assert fields["closed_period"] is True
        assert fields["listing_date"] == "20160712"
        assert fields["name"] == "TEST Desc"


class TestMarketData:
    @pytest.mark.django_db
    def test_get_field_defaults_from_fieldmap(self, d_msg, w_historical_msg):
        SecurityFactory.create(**Security.get_field_defaults_from_fieldmap(d_msg))

        fields = list(MarketData.get_field_defaults_from_fieldmap(w_historical_msg))

        assert len(fields) == 2

        assert fields[0]["security"].id == "1000000001"
        assert fields[0]["low_price"] == "12"
        assert fields[0]["date"] == "20181201"

        assert fields[1]["security"].id == "1000000001"
        assert fields[1]["closing_price"] == "11"
        assert fields[1]["high_price"] == "16"
        assert fields[1]["date"] == "20181202"


class TestMarketDataEntry:
    @pytest.mark.django_db
    def test_get_field_defaults_from_fieldmap(self, d_msg, w_snapshot_msg):
        security = SecurityFactory.create(
            **Security.get_field_defaults_from_fieldmap(d_msg)
        )

        fields = list(MarketDataEntry.get_field_defaults_from_fieldmap(w_snapshot_msg))

        assert len(list(fields)) == 10

        # Top bid
        assert fields[0]["security"].id == security.id
        assert fields[0]["entry_type"] == "0"
        assert fields[0]["price"] == "10"
        assert fields[0]["size"] == "10"
        assert fields[0]["num_orders"] == "2"
        assert fields[0]["position_no"] == "0"

        # Empty bid
        assert fields[4]["price"] is None
        assert fields[4]["position_no"] == "4"

        # Top offer
        assert fields[5]["security"].id == security.id
        assert fields[5]["entry_type"] == "1"
        assert fields[5]["price"] == "11"
        assert fields[5]["size"] == "1000"
        assert fields[5]["num_orders"] == "25"
        assert fields[5]["position_no"] == "0"

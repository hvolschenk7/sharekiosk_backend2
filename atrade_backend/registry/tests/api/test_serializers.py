from datetime import datetime

from django.utils.timezone import make_aware

from ...api import serializers


def test_get_date_from_registry_date_string():
    date = serializers._get_date_from_registry_date_string("\/Date(1537961150000)\/")
    assert date == make_aware(datetime.fromtimestamp(1537961150))


class TestHoldingsSerializerV1:
    def test_validate_LastUpdateTime(self):
        serializer = serializers.HoldingsSerializerV1()
        last_update_time = "\/Date(1537961150000)\/"
        date = serializer.validate_LastUpdateTime(last_update_time)
        assert date == make_aware(datetime.fromtimestamp(1537961150))


class TestTransactionSerializerV1:
    def test_validate_LastUpdateTime(self):
        serializer = serializers.TransactionSerializerV1()
        last_update_time = "\/Date(1537961150000)\/"
        date = serializer.validate_LastUpdateTime(last_update_time)
        assert date == make_aware(datetime.fromtimestamp(1537961150))

    def test_validate_TransactionDate(self):
        serializer = serializers.TransactionSerializerV1()
        date_string = "\/Date(1537961150000)\/"
        date = serializer.validate_TransactionDate(date_string)
        assert date == make_aware(datetime.fromtimestamp(1537961150))

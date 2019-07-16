from datetime import datetime

from django.utils.timezone import utc

from sharekiosk_backend.registry.tests.factories import (
    HoldingsFactory,
    TransactionFactory,
)
from ...api import serializers


class TestHoldingsSerializerV1:
    def test_to_internal_value_pre_converts_last_update_time_to_date(self):
        data = serializers.HoldingsSerializerV1(HoldingsFactory.build()).data
        data["LastUpdateTime"] = r"\/Date(1537961150000)\/"  # noqa

        serializer = serializers.HoldingsSerializerV1()
        ret = serializer._to_internal_value_pre(data)
        assert ret["last_update_time"] == datetime.fromtimestamp(1537961150, tz=utc)


class TestTransactionSerializerV1:
    def test_to_internal_value_pre_converts_dates(self):
        data = serializers.TransactionSerializerV1(TransactionFactory.build()).data
        data["LastUpdateTime"] = r"\/Date(1537961150000)\/"  # noqa
        data["TransactionDate"] = r"\/Date(1537961150000)\/"  # noqa

        serializer = serializers.TransactionSerializerV1()
        ret = serializer._to_internal_value_pre(data)

        assert ret["last_update_time"] == datetime.fromtimestamp(1537961150, tz=utc)
        assert ret["date"] == datetime.fromtimestamp(1537961150, tz=utc)

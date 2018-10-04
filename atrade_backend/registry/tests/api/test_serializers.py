from datetime import datetime

from django.utils.timezone import make_aware

from ...api.serializers import HoldingsSerializerV1


class TestHoldingsSerializerV1:
    def test_validate_LastUpdateTime(self):
        serializer = HoldingsSerializerV1()
        last_update_time = "/Date(1537961150000)/"
        date = serializer.validate_LastUpdateTime(last_update_time)
        assert date == make_aware(datetime.fromtimestamp(1537961150))

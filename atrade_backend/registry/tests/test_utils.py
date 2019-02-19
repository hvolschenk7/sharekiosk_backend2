from datetime import datetime

from django.utils import timezone

from .. import utils


def test_get_datetime_from_registry_date_string():
    time = utils.get_datetime_from_registry_date_string("/Date(1537961150000)/")
    assert time == datetime.fromtimestamp(1_537_961_150, tz=timezone.utc)


def test_get_registry_date_string_from_datetime():
    time = datetime.fromtimestamp(
        (int(timezone.now().timestamp())), tz=timezone.utc
    )  # Get integer timestamp for comparison
    assert (
        utils.get_registry_date_string_from_datetime(time)
        == f"/Date({int(time.timestamp() * 1000)})/"
    )


def test_conversion_is_commutative():
    time = datetime.fromtimestamp(
        (int(timezone.now().timestamp())), tz=timezone.utc
    )  # Get integer timestamp for comparison
    assert time == utils.get_datetime_from_registry_date_string(
        utils.get_registry_date_string_from_datetime(time)
    )

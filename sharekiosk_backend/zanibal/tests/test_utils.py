from datetime import date, datetime

from django.utils import timezone

from .. import utils


def test_get_date_from_zanibal_timestamp():
    current_datetime = timezone.now().timestamp()
    zanibal_date = int(current_datetime) * 1000

    assert utils.get_date_from_zanibal_timestamp(zanibal_date).strftime(
        "%Y-%m-%d"
    ) == datetime.fromtimestamp(current_datetime).strftime("%Y-%m-%d")


def test_get_zanibal_timestamp_from_date():
    today = date.today()
    timestamp = utils.get_zanibal_timestamp_from_date(today)

    assert datetime.fromtimestamp(timestamp / 1000).strftime(
        "%Y-%m-%d"
    ) == today.strftime("%Y-%m-%d")


def test_conversion_to_and_from_zanibal_format_is_identical():
    today = date.today()
    to_zanibal = utils.get_zanibal_timestamp_from_date(today)
    from_zanibal = utils.get_date_from_zanibal_timestamp(to_zanibal)

    assert from_zanibal.strftime("%Y-%m-%d") == today.strftime("%Y-%m-%d")


def test_idempotency_of_date_conversions():
    zanibal_timestamp = 1528412400000

    from_zanibal = utils.get_date_from_zanibal_timestamp(zanibal_timestamp)
    to_zanibal = utils.get_zanibal_timestamp_from_date(from_zanibal)

    assert to_zanibal == zanibal_timestamp

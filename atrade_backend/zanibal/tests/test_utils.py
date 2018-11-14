from datetime import date, datetime

from django.utils import timezone

from .. import utils


def test_get_date_string_from_zanibal_timestamp():
    current_dattime = timezone.now().timestamp()
    zanibal_date = int(current_dattime) * 1000

    assert utils.get_date_string_from_zanibal_timestamp(
        zanibal_date
    ) == datetime.fromtimestamp(current_dattime).strftime("%Y-%m-%d")


def test_set_zanibal_timestamp_from_date():
    today = date.today()
    timestamp = utils.set_zanibal_timestamp_from_date(today)

    assert datetime.fromtimestamp(timestamp / 1000).strftime(
        "%Y-%m-%d"
    ) == today.strftime("%Y-%m-%d")


def test_conversion_to_and_from_zanibal_format_is_identical():
    today = date.today()
    to_zanibal = utils.set_zanibal_timestamp_from_date(today)
    from_zanibal = utils.get_date_string_from_zanibal_timestamp(to_zanibal)

    assert from_zanibal == today.strftime("%Y-%m-%d")

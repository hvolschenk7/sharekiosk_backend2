from datetime import datetime, date

from .. import utils


def test_get_time_from_registry_date_string():
    time = utils.get_time_from_registry_date_string("\/Date(1537961150000)\/")
    assert time == datetime.fromtimestamp(1537961150)


def test_get_registry_date_string_from_datetime():
    time = datetime.fromtimestamp((int(datetime.now().timestamp())))  # Get integer timestamp for comparison
    assert utils.get_registry_date_string_from_datetime(time) == f"\/Date({int(time.timestamp() * 1000)})\/"


def test_conversion_is_commutative():
    time = datetime.fromtimestamp((int(datetime.now().timestamp())))  # Get integer timestamp for comparison
    assert time == utils.get_time_from_registry_date_string(utils.get_registry_date_string_from_datetime(time))

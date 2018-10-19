from datetime import datetime, date

from .. import utils


def test_get_time_from_registry_date_string():
    time = utils.get_time_from_registry_date_string("\/Date(1537961150000)\/")
    assert time == datetime.fromtimestamp(1537961150)


def test_get_registry_date_string_from_datetime():
    time = datetime.now()
    assert utils.get_registry_date_string_from_datetime(time) == f"\/Date({time.timestamp() * 1000})\/"


def test_conversion_is_commutative():
    time = datetime.now()
    assert time == utils.get_time_from_registry_date_string(utils.get_registry_date_string_from_datetime(time))

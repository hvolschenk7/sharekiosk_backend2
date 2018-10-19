from datetime import datetime

from django.utils.timezone import make_aware

from .. import utils


def test_get_date_from_registry_date_string():
    date = utils.get_date_from_registry_date_string("\/Date(1537961150000)\/")
    assert date == make_aware(datetime.fromtimestamp(1537961150))


def test_get_registry_date_string_from_date():
    date = datetime.now()
    assert utils.get_registry_date_string_from_date(date) == f"\/Date({date.timestamp() * 1000})\/"


def test_conversion_is_commutative():
    date = datetime.now()
    assert make_aware(date) == utils.get_date_from_registry_date_string(utils.get_registry_date_string_from_date(date))

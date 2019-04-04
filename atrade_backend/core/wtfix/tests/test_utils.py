import datetime
import operator

from django.utils import timezone

from atrade_backend.core.wtfix import utils


def test_date_from_fix_value():
    date = datetime.datetime.now()
    parsed_date = utils.date_from_fix_value(date.strftime("%Y%m%d"))

    f = operator.attrgetter("year", "month", "day")
    assert f(date) == f(parsed_date)


def test_datetime_from_fix_value():
    datetime = timezone.now()
    fix_datetime = datetime.strftime("%Y%m%d-%H:%M:%S.%f")[:-3]

    parsed_datetime = utils.datetime_from_fix_value(fix_datetime)

    f = operator.attrgetter("year", "month", "day", "second")
    assert f(datetime) == f(parsed_datetime)
    assert int(datetime.microsecond / 1000) == int(parsed_datetime.microsecond / 1000)

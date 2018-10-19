import calendar

from django.utils.datetime_safe import datetime
from django.utils.timezone import make_aware


def get_date_from_registry_date_string(date_string):
    """
    Registry seems to serialize dates to a bespoke string representation. This function converts the string to
    a Python date.datetime.

    :param date_string: Date string using format '\/Date(time_in_millis_times_1000)\/'
    :return: The timezone-aware datetime.datetime object for the date.
    """
    date_string = (
        date_string.replace("\/Date(", "")
        .replace(")\/", "")
        .replace("/Date(", "")
        .replace(")/", "")
    )
    milliseconds = float(date_string) / 1000
    date = make_aware(datetime.fromtimestamp(milliseconds))
    return date


def get_registry_date_string_from_date(date: datetime.date):
    time = datetime.combine(date, datetime.min.time())

    return f"\/Date({int(calendar.timegm(time.utctimetuple())) * 1000})\/"

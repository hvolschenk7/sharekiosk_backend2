from django.utils.datetime_safe import datetime
from django.utils import timezone


def get_datetime_from_registry_date_string(date_string: str):
    """
    Registry serialize dates to .NET JSON string representation. This function converts the string to
    a Python date.datetime.

    :param date_string: Date string that is either in format '/Date(time_in_millis_times_1000)/' or
                        '\\/Date(time_in_millis_times_1000)\\/ (with the '\' escape character).  # noqa
    :return: The timezone-aware datetime.datetime object for the date.
    """
    offset = 0
    if date_string.startswith("\\"):
        offset = 1

    milliseconds = float(date_string[6 + offset : -(2 + offset)]) / 1000
    return datetime.fromtimestamp(int(milliseconds), tz=timezone.utc)


def get_registry_date_string_from_datetime(date: datetime):
    return f"/Date({int(date.timestamp() * 1000)})/"

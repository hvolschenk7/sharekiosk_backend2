from django.utils.datetime_safe import datetime


def get_time_from_registry_date_string(date_string):
    """
    Registry serialize dates to .NET JSON string representation. This function converts the string to
    a Python date.datetime.

    :param date_string: Date string using format '\/Date(time_in_millis_times_1000)\/'
    :return: The timezone-aware datetime.datetime object for the date.
    """
    date_string = (
        date_string.replace("\/Date(", "")
        .replace(")\/", "")
    )
    milliseconds = float(date_string) / 1000
    return datetime.fromtimestamp(milliseconds)


def get_registry_date_string_from_datetime(date: datetime):
    return f"\\/Date({int(date.timestamp() * 1000)}+0200)\\/"

import calendar
from datetime import datetime


def get_date_string_from_zanibal_timestamp(value):
    # It looks like Zanibal pads the date field with 3 extra zeros in the database?
    return datetime.fromtimestamp(int(str(value)[:-3])).strftime("%Y-%m-%d")


def get_zanibal_timestamp_from_date(value):
    time = datetime.combine(value, datetime.min.time())
    # Zanibal stores dates in the local time zone (!?), so we specify the timezone before converting to unix time.
    # See: https://stackoverflow.com/questions/1077285/how-to-specify-time-zone-utc-when-converting-to-unix-time-python
    return int(calendar.timegm(time.utctimetuple())) * 1000

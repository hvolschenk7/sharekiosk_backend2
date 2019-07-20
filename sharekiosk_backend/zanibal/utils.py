import time
from datetime import datetime
import pytz


def get_date_from_zanibal_timestamp(value):
    # It looks like Zanibal pads the date field with 3 extra zeros in the database?
    return datetime.fromtimestamp(
        int(str(value)[:-3]), tz=pytz.timezone("Africa/Lagos")
    ).date()


def get_zanibal_timestamp_from_date(value):
    # Zanibal stores dates in the local time zone (!?), so we specify the timezone before converting to unix time.
    # See: https://stackoverflow.com/questions/1077285/how-to-specify-time-zone-utc-when-converting-to-unix-time-python
    dt = datetime.combine(
        value, datetime.min.time(), pytz.timezone("UTC")
    )  # Get date as UTC
    dt = pytz.timezone("Africa/Lagos").normalize(dt)  # Convert to Nigeria time

    return int(time.mktime(dt.timetuple()) * 1000)  # Add Zanibal zero-padding

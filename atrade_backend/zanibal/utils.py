from datetime import datetime


def get_date_string_from_zanibal_timestamp(value):
    # It looks like Zanibal pads the date field with 3 extra zeros in the database?
    return datetime.fromtimestamp(int(str(value)[:-3])).strftime("%Y-%m-%d")

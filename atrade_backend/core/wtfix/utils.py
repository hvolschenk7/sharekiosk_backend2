from datetime import datetime


def date_from_fix_value(value):
    # 4AX stores dates in YYYYMMDD format
    return datetime.strptime(value, "%Y%m%d")


def datetime_from_fix_value(value):
    # 4AX stores datetime in YYYYMMDD-HH:MM:SS.uuu format
    time_components = value.rsplit(".")  # Get micro seconds
    micro = time_components[-1].ljust(6, "0")  # Right fill with up to 6 zeros

    return datetime.strptime(f"{time_components[0]}.{micro} +0000", "%Y%m%d-%H:%M:%S.%f %z")

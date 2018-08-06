from datetime import datetime

from .. import utils


def test_get_date_string_from_zanibal_timestamp():
    date = datetime.now().timestamp()
    zanibal_date = int(date) * 1000

    assert utils.get_date_string_from_zanibal_timestamp(
        zanibal_date
    ) == datetime.fromtimestamp(date).strftime("%Y-%m-%d")

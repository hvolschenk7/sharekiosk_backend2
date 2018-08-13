import logging

import pytest
from django.core.exceptions import ValidationError

from ...templatetags import logging_extras


def test_validate_color():
    with pytest.raises(ValidationError):
        logging_extras.validate_color("purple")


def test_get_bootstrap_color():
    record = logging.makeLogRecord({"color": logging_extras.PRIMARY})
    assert logging_extras.get_bootstrap_color(record) == logging_extras.PRIMARY


def test_get_bootstrap_color_from_level():
    record = logging.makeLogRecord({"levelname": logging._levelToName[logging.INFO]})
    assert logging_extras.get_bootstrap_color(record) == logging_extras.INFO


def test_get_bootstrap_color_override_error():
    record = logging.makeLogRecord({"levelname": logging._levelToName[logging.ERROR]})
    assert logging_extras.get_bootstrap_color(record) == logging_extras.DANGER

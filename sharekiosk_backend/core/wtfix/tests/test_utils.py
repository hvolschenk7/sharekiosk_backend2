import datetime
import operator

import pytest
from django.utils import timezone
from wtfix.core.exceptions import ParsingError

from sharekiosk_backend.core.wtfix import utils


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


def test_parse_header_wrong_length_raises_exception():
    with pytest.raises(ParsingError):
        utils.OrderHistory("999")


def test_parse_unknown_type_raises_exception():
    with pytest.raises(ParsingError):
        utils.OrderHistory("4;x")


def test_wrong_length_raises_exception():
    snapshot = "4;S;6;3;1;1323899370;0;19238|"

    utils.OrderHistory(snapshot)


def test_parse_order_history_snapshot():
    snapshot = (
        "4;S;10;1;0;1323899370;1;20000000;;0;1;0;5372|6;3;1;1323899370;0;19238;27380|"
    )

    history = utils.OrderHistory(snapshot)
    assert history.version == 4
    assert history.type == history.SNAPSHOT
    assert len(list(history.entries)) == 2


def test_parse_order_history_incremental():
    incremental = "5;I;6;5;10;1323755218;0;210218213;210221557|"

    history = utils.OrderHistory(incremental)
    assert history.version == 5
    assert history.type == history.INCREMENTAL

    entries = list(history.entries)
    assert len(entries) == 1

    assert isinstance(entries[0], utils.OrderHistory.Other)


def test_iter():
    snapshot = (
        "4;S;10;1;0;1323899370;1;20000000;;0;1;0;5372|6;3;1;1323899370;0;19238;27380|"
    )

    history = utils.OrderHistory(snapshot)

    iter_ = iter(history)
    assert next(iter_).order_state == "0"
    assert next(iter_).order_state == "1"

    try:
        next(iter_)
        assert False  # Should not reach here
    except StopIteration:
        # Expected
        pass


def test_next():
    snapshot = (
        "4;S;10;1;0;1323899370;1;20000000;;0;1;0;5372|6;3;1;1323899370;0;19238;27380|"
    )

    history = utils.OrderHistory(snapshot)

    assert next(history).order_state == "0"
    assert next(history).order_state == "1"

    try:
        next(history)
        assert False  # Should not reach here
    except StopIteration:
        # Expected
        pass

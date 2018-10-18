from _socket import timeout
from unittest import mock

from .. import utils


def test_can_connect():
    with mock.patch(
        "atrade_backend.core.utils.socket.socket.connect", return_value=None
    ):
        assert utils.can_connect("localhost", 80) == (True, None)


def test_can_connect_fail():
    with mock.patch(
        "atrade_backend.core.utils.socket.socket.connect",
        side_effect=ConnectionRefusedError("some reason"),
    ):
        result, exception = utils.can_connect("localhost", 80)
        assert result is False
        assert type(exception) is ConnectionRefusedError


def test_can_connect_timeout():
    with mock.patch(
        "atrade_backend.core.utils.socket.socket.connect",
        side_effect=timeout("timedout"),
    ):
        result, exception = utils.can_connect("localhost", 80)
        assert result is False
        assert type(exception) is timeout


def test_render_value_number():
    assert utils.render_value(1000) == "1,000"
    assert utils.render_value(10000) == "10,000"
    assert utils.render_value(10000.000000) == "10,000"


def test_render_value_amount():
    assert utils.render_value(1000, is_cash_value=True) == "1,000.00"
    assert utils.render_value(10000, is_cash_value=True) == "10,000.00"
    assert utils.render_value(10000.125000, is_cash_value=True) == "10,000.12"

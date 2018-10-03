from _socket import timeout
from unittest import mock

from ...common.utils import can_connect


def test_can_connect():
    with mock.patch(
        "atrade_backend.common.utils.socket.socket.connect",
        return_value=None,
    ):
        assert can_connect("localhost", 80) == (True, None)


def test_can_connect_fail():
    with mock.patch(
        "atrade_backend.common.utils.socket.socket.connect",
        side_effect=ConnectionRefusedError("some reason"),
    ):
        result, exception =  can_connect("localhost", 80)
        assert result is False
        assert type(exception) is ConnectionRefusedError


def test_can_connect_timeout():
    with mock.patch(
        "atrade_backend.common.utils.socket.socket.connect",
        side_effect=timeout("timedout"),
    ):
        result, exception = can_connect("localhost", 80)
        assert result is False
        assert type(exception) is timeout

# def test_get_or_create()

import functools
import logging
import socket
from contextlib import closing
from socket import AF_INET, SOCK_STREAM

from tenacity import retry, wait_exponential, stop_after_attempt

logger = logging.getLogger(__name__)


def rgetattr(obj, attr, *args):
    def _getattr(obj, attr):
        return getattr(obj, attr, *args)

    return functools.reduce(_getattr, [obj] + attr.split("."))


def log_before_sleep(retry_state):
    if retry_state.attempt_number < 1:
        log_level = logging.INFO
    else:
        log_level = logging.WARNING
    logger.log(
        log_level,
        f"Retrying {retry_state.fn}: attempt %{retry_state.attempt_number} ended "
        f"with: {retry_state.outcome}.",
    )


@retry(
    wait=wait_exponential(multiplier=1, min=2, max=5),
    stop=stop_after_attempt(5),
    before_sleep=log_before_sleep,
    reraise=True
)
def tenacious_get(api_client, url, format_="json", force_codec=False):
    return api_client.get(url, format=format_, force_codec=force_codec)


@retry(
    wait=wait_exponential(multiplier=1, min=2, max=5),
    stop=stop_after_attempt(5),
    before_sleep=log_before_sleep,
    reraise=True
)
def tenacious_action(
    api_client,
    document,
    keys,
    params=None,
    validate=True,
    overrides=None,
    action=None,
    encoding=None,
    transform=None,
):
    return api_client.action(
        document,
        keys,
        params=params,
        validate=validate,
        overrides=overrides,
        action=action,
        encoding=encoding,
        transform=transform,
    )


@retry(
    wait=wait_exponential(multiplier=1, min=2, max=5),
    stop=stop_after_attempt(3),
    before_sleep=log_before_sleep,
    reraise=True
)
def _tenacious_check_connection(host, port):
    client_socket = socket.socket(AF_INET, SOCK_STREAM)
    client_socket.settimeout(2)
    with closing(client_socket) as closing_socket:
        closing_socket.connect((host, port))


def can_connect(host, port):
    try:
        _tenacious_check_connection(host, port)
        return True, None
    except (ConnectionRefusedError, socket.timeout) as e:
        return False, e

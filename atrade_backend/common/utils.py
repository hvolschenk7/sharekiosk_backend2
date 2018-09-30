import functools
import logging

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
    wait=wait_exponential(multiplier=1, min=2, max=10),
    stop=stop_after_attempt(5),
    before_sleep=log_before_sleep,
)
def tenacious_get(api_client, url, format_="json", force_codec=False):
    return api_client.get(url, format=format_, force_codec=force_codec)


@retry(
    wait=wait_exponential(multiplier=1, min=2, max=10),
    stop=stop_after_attempt(5),
    before_sleep=log_before_sleep,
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

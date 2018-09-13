import functools
import logging

from tenacity import retry, wait_exponential, stop_after_attempt

logger = logging.getLogger(__name__)


def rgetattr(obj, attr, *args):
    def _getattr(obj, attr):
        return getattr(obj, attr, *args)

    return functools.reduce(_getattr, [obj] + attr.split("."))


@retry(
    wait=wait_exponential(multiplier=1, min=2, max=10),
    stop=stop_after_attempt(5),
    before=logger.warning(f"REST API get failed, retrying..."),
)
def tenacious_get(api_client, url, format_="json", force_codec=False):
    return api_client.get(url, format=format_, force_codec=force_codec)


@retry(
    wait=wait_exponential(multiplier=1, min=2, max=10),
    stop=stop_after_attempt(5),
    before=logger.warning(f"REST API action failed, retrying..."),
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

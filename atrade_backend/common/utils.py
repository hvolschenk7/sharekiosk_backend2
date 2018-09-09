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
    before=logger.warning(f"REST API call failed, retrying..."),
)
def tenacious_get(api_client, endpoint):
    return api_client.get(endpoint, format="json")

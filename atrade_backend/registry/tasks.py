import logging

import coreapi
import dramatiq
from django.conf import settings
from django.db import transaction

from ..registry.api.serializers import HoldingsSerializerV1
from ..clients.models import Client
from ..registry.api import transports
from ..registry.api.documents import RegistryDocument
from ..core.models import ConnectionStatus

logger = logging.getLogger(__name__)


def never_retry(retries_so_far, exception):
    # tenacity will take care of retries, so always abandon the task if an exception is raised.
    return False


@dramatiq.actor(retry_when=never_retry, time_limit=900000)
def check_registry_connection():
    """
    Check the status of the connection to the 4AX registry.
    :return: None
    """

    ConnectionStatus.get_or_create(
        settings.REGISTRY_API_HOST, int(settings.REGISTRY_API_PORT)
    )


@dramatiq.actor(retry_when=never_retry, time_limit=900000)
@transaction.non_atomic_requests
def pull_holdings():
    """
    Pull holdings for every client that has a registry-assigned account number.
    :return: None
    """
    api_client = coreapi.Client(transports=[transports.RegistryHTTPTransport()])
    ids = Client.objects.values_list("account_id", flat=True)
    document = RegistryDocument()
    logger.info(f"Pulling holdings for {len(ids)} clients...")

    for id in ids:
        for holdings in api_client.action(document, ["GetHoldings"], params={"Account": id}):
            serializer = HoldingsSerializerV1(data=holdings)
            serializer.is_valid(raise_exception=True)
            serializer.save()

    logger.info(f"All holdings pulled successfully!")


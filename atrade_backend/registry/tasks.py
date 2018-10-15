import logging

import coreapi
import dramatiq
from django.conf import settings
from django.db import transaction

from ..registry.api.serializers import HoldingsSerializerV1, TransactionSerializerV1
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

    Will update the relevant ConnectionStatus database entry.
    :return: The newly created or updated ConnectionStatus object for the registry system.
    """

    return ConnectionStatus.update_or_create(
        settings.REGISTRY_API_HOST, int(settings.REGISTRY_API_PORT)
    )


def _save_holdings(holdings):
    unique_clients = set()
    for holdings_entry in holdings:
        serializer = HoldingsSerializerV1(data=holdings_entry)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        unique_clients.add(serializer.validated_data["account_id"])

    return len(unique_clients)


def _save_transactions(transactions):
    unique_clients = set()
    for transaction_entry in transactions:
        serializer = TransactionSerializerV1(data=transaction_entry)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        unique_clients.add(serializer.validated_data["account_id"])

    return len(unique_clients)


@dramatiq.actor(retry_when=never_retry, time_limit=900000)
@transaction.non_atomic_requests
def pull_holdings(broker_id=None, account_ids=None):
    """
    Pull holdings from the 4AX registry using either the broker_id or specific list of client ids. If neither of these
    input parameters are provided then holdings will be pulled for all existing Client objects in the database.

    This function will create or update the relevant Holdings database entries.

    :param broker_id: The registry-assigned broker ID to retrieve holdings for.
    :param account_ids: A list of Client.account_ids to pull holdings for.
    :return: None.
    """
    if broker_id is None and (account_ids is None or len(account_ids) == 0):
        logger.warning(
            f"No broker ID or client IDs specified. Pulling holdings for all existing clients."
        )
        account_ids = Client.objects.values_list("account_id", flat=True)

    api_client = coreapi.Client(transports=[transports.RegistryHTTPTransport()])
    document = RegistryDocument()

    count = 0
    if account_ids is None or len(account_ids) == 0:
        logger.info(f"Pulling holdings for all '{broker_id}' clients...")
        holdings = api_client.action(
            document, ["GetHoldings"], params={"BrokerID": broker_id}
        )
        count = _save_holdings(holdings)
    else:
        logger.info(f"Pulling holdings for {len(account_ids)} clients...")
        for account_id in account_ids:
            holdings = api_client.action(
                document, ["GetHoldings"], params={"Account": account_id}
            )
            count += _save_holdings(holdings)

    logger.info(f"Successfully pulled holdings for {count} clients!")
    return count


@dramatiq.actor(retry_when=never_retry, time_limit=900000)
@transaction.non_atomic_requests
def get_transactions(broker_id=None, account_ids=None):
    """
    Get transaction information from the 4AX registry using either the broker_id or specific list of client ids. If
    neither of these input parameters are provided then transactions will be retrieved for all existing Client objects
    in the database.

    This function will create or update the relevant Transaction database entries.

    :param broker_id: The registry-assigned broker ID to get transactions for.
    :param account_ids: A list of Client.account_ids to get transactions for.
    :return: None.
    """
    if broker_id is None and (account_ids is None or len(account_ids) == 0):
        logger.warning(
            f"No broker ID or client IDs specified. Getting transactions for all existing clients."
        )
        account_ids = Client.objects.values_list("account_id", flat=True)

    api_client = coreapi.Client(transports=[transports.RegistryHTTPTransport()])
    document = RegistryDocument()

    count = 0
    if account_ids is None or len(account_ids) == 0:
        logger.info(f"Getting transactions for all '{broker_id}' clients...")
        transactions = api_client.action(
            document, ["GetTransactions"], params={"BrokerID": broker_id}
        )
        count = _save_transactions(transactions)
    else:
        logger.info(f"Getting transactions for {len(account_ids)} clients...")
        for account_id in account_ids:
            transactions = api_client.action(
                document, ["GetTransactions"], params={"Account": account_id}
            )
            count += _save_transactions(transactions)

    logger.info(f"Successfully retrieved transactions for {count} clients!")
    return count

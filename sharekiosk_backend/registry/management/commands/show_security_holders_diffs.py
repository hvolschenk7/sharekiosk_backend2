import logging

import requests

from sharekiosk_backend.clients.models import Client
from .base import RegistryTaskCommand
from ...api.client import RegistryClient

logger = logging.getLogger(__name__)


def show_security_holders_diffs(*args):
    """
    Shows differences between local Clients and security holders in the 4AX registry.
    """
    with requests.Session() as session:
        api_client = RegistryClient(session=session)

        logger.info(f"Getting list of security holders...")
        results = api_client.request("GET", "security_holders")

    if results["success"] is not True:
        logger.error(
            f"Error getting security holders: "
            f"{results['status']} - {results['message']}."
        )

    logger.info(f"Data received for {len(results['data'])} records.")

    sec_holders = {entry["id"]: entry for entry in results["data"]}
    sec_holder_ids = set(sec_holders.keys())

    existing_client_ids = set(Client.objects.values_list("client_id", flat=True))

    missing_local_ids = list(sec_holder_ids - existing_client_ids)
    missing_registry_ids = list(existing_client_ids - sec_holder_ids)

    logger.info(
        "The following Clients exist in ShareKiosk, but not in the 4AX registry:"
    )
    for client in Client.objects.filter(client_id__in=missing_registry_ids):
        logger.info(client)

    logger.info(
        "The following Clients exist in the 4AX registry, but not in ShareKiosk:"
    )
    for id_ in missing_local_ids:
        entry = sec_holders[id_]
        logger.info(
            f"{entry['id'].strip()} {entry['first_name'].strip()} {entry['surname'].strip()}"
        )


class Command(RegistryTaskCommand):
    """
    Management command for comparing the list of security holders from the 4AX registry with ShareKiosk.
    """

    help = "Compare list of security holders from the 4AX registry."
    task = show_security_holders_diffs

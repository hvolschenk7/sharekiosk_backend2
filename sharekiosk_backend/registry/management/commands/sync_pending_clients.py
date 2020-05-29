import logging

from .base import RegistryTaskCommand
from ...tasks import sync_pending_clients

logger = logging.getLogger(__name__)


class Command(RegistryTaskCommand):
    """
    Management command for syncing pending client records with the 4AX Registry.
    """

    help = "Get accounts from the 4AX registry."
    task = sync_pending_clients

import logging

from .base import RegistryTaskCommand
from ...tasks import get_accounts

logger = logging.getLogger(__name__)


class Command(RegistryTaskCommand):
    """
    Management command for getting accounts from the 4AX Registry.
    """

    help = "Get accounts from the 4AX registry."
    task = get_accounts

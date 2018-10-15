import logging

from .base import RegistryTaskCommand
from ...tasks import pull_holdings

logger = logging.getLogger(__name__)


class Command(RegistryTaskCommand):
    """
    Management command for pulling holdings from the 4AX Registry.
    """

    help = "Pull holdings for the specified broker or account ID from the 4AX registry."
    task = pull_holdings

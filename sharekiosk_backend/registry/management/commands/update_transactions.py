import logging

from .base import RegistryTaskCommand
from ...tasks import update_transactions

logger = logging.getLogger(__name__)


class Command(RegistryTaskCommand):
    """
    Management command for updating transaction records from the 4AX Registry.
    """

    help = (
        "Update transactions from the 4AX registry based on modification."
    )
    task = update_transactions

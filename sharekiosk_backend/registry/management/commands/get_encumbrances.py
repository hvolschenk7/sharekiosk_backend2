import logging

from .base import RegistryTaskCommand
from ...tasks import get_encumbrances

logger = logging.getLogger(__name__)


class Command(RegistryTaskCommand):
    """
    Management command for getting encumbrances from the 4AX Registry.
    """

    help = "Get positions for the specified broker or account ID from the 4AX registry."
    task = get_encumbrances

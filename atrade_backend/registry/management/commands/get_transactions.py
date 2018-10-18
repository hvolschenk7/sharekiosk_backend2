import logging

from .base import RegistryTaskCommand
from ...tasks import get_transactions

logger = logging.getLogger(__name__)


class Command(RegistryTaskCommand):
    """
    Management command for getting transaction records from the 4AX Registry.
    """

    help = (
        "Get transactions for the specified broker or account ID from the 4AX registry."
    )
    task = get_transactions

    def _get_params(self, **options):
        params = super()._get_params(**options)
        if self.broker is not None:
            params["exchange_id"] = self.broker.exchange_id

        return params

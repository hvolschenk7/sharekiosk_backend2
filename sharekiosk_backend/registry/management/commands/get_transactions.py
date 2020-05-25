import logging

from .base import RegistryTaskCommand
from ...tasks import get_transactions
from sharekiosk_backend.brokers.models import Broker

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

    def handle(self, *args, **options):
        params = self._get_params(**options)

        broker_ids = []
        
        if 'broker_id' not in params:
            broker_ids = Broker.objects.values_list("registry_id", flat=True)
        else:
            broker_ids = list(params['broker_id'])

        for broker_id in broker_ids:
            params['broker_id'] = broker_id
            # Commented out for local testing purposes
            # get_transactions.send_with_options(
            #     args=params
            # )
            get_transactions(**params)

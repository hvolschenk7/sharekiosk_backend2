import logging

from .base import RegistryTaskCommand
from ...tasks import get_positions
from sharekiosk_backend.brokers.models import Broker

logger = logging.getLogger(__name__)


class Command(RegistryTaskCommand):
    """
    Management command for getting positions from the 4AX Registry.
    """

    help = "Get positions for the specified broker or account ID from the 4AX registry."
    task = get_positions

    def _get_params(self, **options):
        params = super()._get_params(**options)
        if self.broker is not None:
            params["exchange_id"] = self.broker.exchange_id

        return params

    def handle(self, *args, **options):
        params = self._get_params(**options)

        broker_ids = []

        try:
            broker_ids = list(params['broker_id'])
        except KeyError:
            # No Broker ID provided - use all
            broker_ids = Broker.objects.values_list("registry_id", flat=True)
        
        for broker_id in broker_ids:
            params['broker_id'] = broker_id
            self.task.send_with_options(
                args=params
            )
            
            # Uncomment when testing locally
            self.task(**params)

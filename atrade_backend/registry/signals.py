import logging

from atrade_backend.core import utils
from . import tasks

logger = logging.getLogger(__name__)


def update_registry_client_record(sender, instance, created, **kwargs):
    """
    Update the registry whenever a model is saved.
    """
    tasks.update_registry_client_record.send_with_options(
        args=(instance.id,), delay=utils.delay_to_market_hours(), options={"log_failures": True}
    )

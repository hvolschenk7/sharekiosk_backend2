import logging

from django.db import connection
from django.db.models.signals import post_save
from django.dispatch import receiver

from atrade_backend.brokers.models import Broker
from atrade_backend.clients.models import Client
from atrade_backend.core import utils
from . import tasks

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Client)
def update_registry_client_record(sender, instance: Client, created, **kwargs):
    """
    Update the registry whenever a model is saved.
    """
    broker_registry_id = Broker.objects.values_list("registry_id", flat=True).get(
        schema_name=connection.schema_name
    )
    tasks.update_registry_client_record.send_with_options(
        args=(instance.id, broker_registry_id),
        delay=utils.delay_to_market_hours(),
        log_failures=True,
    )

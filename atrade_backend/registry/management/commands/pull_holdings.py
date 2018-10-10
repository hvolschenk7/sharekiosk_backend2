import logging

from django.core.management.base import BaseCommand, CommandError

from atrade_backend.brokers.models import Broker
from ...tasks import pull_holdings

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    """
    Management command for pulling holdings for the specified broker.
    """
    help = "Pull holdings for the specified broker from the 4AX registry."

    def add_arguments(self, parser):
        parser.add_argument(
            "registry_id",
            nargs=1,
            help="The registry-assigned ID for the broker to pull holdings for.",
        )

    def handle(self, *args, **options):
        try:
            registry_id = options["registry_id"][0]
            broker = Broker.objects.get(registry_id=registry_id)
            pull_holdings(broker_id=broker.registry_id)
        except Broker.DoesNotExist:
            raise CommandError(f"Broker '{registry_id}' does not exist.")

        self.stdout.write(
            self.style.SUCCESS(f"Successfully pulled holdings for '{broker}'.")
        )

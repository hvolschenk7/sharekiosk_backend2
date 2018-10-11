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
            "--account_id",
            metavar="ID",
            nargs="+",
            help="A list of account ID's to pull holdings for."
        )
        parser.add_argument(
            "--broker",
            dest="broker_id",
            help="The registry-assigned ID for the broker to pull holdings for.",
        )

    def handle(self, *args, **options):
        params = {}
        broker_id = options["broker_id"]
        if broker_id is not None:
            try:
                broker = Broker.objects.get(registry_id=broker_id)
                params["broker_id"] = broker.registry_id
            except Broker.DoesNotExist:
                raise CommandError(f"Broker '{broker_id}' does not exist!")

        account_ids = options["account_id"]
        if account_ids is not None and len(account_ids) > 0:
            params["account_ids"] = account_ids

        count = pull_holdings(**params)

        if count == 0:
            self.stdout.write(
                self.style.ERROR("No holdings found for the inputs provided!")
            )
        else:
            self.stdout.write(
                self.style.SUCCESS("Holdings updated!")
            )

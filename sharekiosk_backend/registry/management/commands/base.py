import logging

from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError

from sharekiosk_backend.brokers.models import Broker
from sharekiosk_backend.clients.models import Client

logger = logging.getLogger(__name__)


class RegistryTaskCommand(BaseCommand):
    """
    Base class for management commands that run tasks that interact with the 4AX Registry.

    To implement, do the following in the sub class:
    1. Set the help text.
    2. Specify the task callable that should be executed when this command is run.
    """

    help = None
    task = None
    broker = None

    def __init__(self, stdout=None, stderr=None, no_color=False):
        if self.help is None:
            raise ImproperlyConfigured(
                "No help text provided for this registry command."
            )

        if self.task is None:
            raise ImproperlyConfigured("No task specified for this registry command.")

        super().__init__(stdout=stdout, stderr=stderr, no_color=no_color)

    def add_arguments(self, parser):
        parser.add_argument(
            "--account_id",
            metavar="ID",
            nargs="+",
            help="A list of account ID's to run the task for.",
        )
        parser.add_argument(
            "--broker_id",
            nargs="+",
            help="The registry-assigned ID for the broker to run the task for.",
        )

        parser.add_argument(
            "--max_days",
            dest="max_days",
            type=int,
            help="The maximum number of days' worth of history to retrieve. "
            "Records older than this will not be synced.",
        )

    def _get_params(self, **options):
        params = {}
        broker_ids = options["broker_id"]
        account_ids = options["account_id"]

        if broker_ids:
            for broker_id in broker_ids:
                if not Broker.objects.filter(registry_id=broker_id).exists():
                    raise CommandError(f"Broker '{broker_id}' does not exist!")

            params["broker_ids"] = broker_ids

        if account_ids:
            for account_id in account_ids:
                if not Client.objects.filter(account_id=account_id).exists():
                    raise CommandError(f"Account '{account_id}' does not exist!")

            params["account_ids"] = account_ids

        max_days = options["max_days"]
        if max_days is not None:
            params["max_days"] = max_days

        return params

    def handle(self, *args, **options):
        params = self._get_params(**options)
        count = self.task(**params)

        if count == 0:
            self.stdout.write(
                self.style.ERROR("No records found for the inputs provided!")
            )
        else:
            self.stdout.write(
                self.style.SUCCESS("Registry task completed successfully!")
            )

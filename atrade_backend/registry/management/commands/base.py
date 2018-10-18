import logging

from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError

from atrade_backend.brokers.models import Broker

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
            "--broker",
            dest="broker_id",
            help="The registry-assigned ID for the broker to run the task for.",
        )

    def _get_params(self, **options):
        params = {}
        broker_id = options.get("broker_id", None)
        if broker_id is not None:
            try:
                self.broker = Broker.objects.get(registry_id=broker_id)
                params["broker_id"] = self.broker.registry_id
            except Broker.DoesNotExist:
                raise CommandError(f"Broker '{broker_id}' does not exist!")

        account_ids = options["account_id"]
        if account_ids is not None and len(account_ids) > 0:
            params["account_ids"] = account_ids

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

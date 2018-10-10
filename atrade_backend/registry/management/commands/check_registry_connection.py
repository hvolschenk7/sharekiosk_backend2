import logging

from django.core.management.base import BaseCommand

from atrade_backend.core.models import ConnectionStatus
from ...tasks import check_registry_connection

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    """
    Management command for checking the connection to the 4AX registry.
    """
    help = "Check connection to 4AX registry."

    def handle(self, *args, **options):
        connection = check_registry_connection()

        if connection.status == ConnectionStatus.STATUS_CHOICES.online:
            self.stdout.write(
                self.style.SUCCESS(f"Connection is up: {connection}.")
            )
        else:
            self.stdout.write(
                self.style.ERROR(f"Connection is down: {connection}.")
            )
